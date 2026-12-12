# M105 通用接入接口增补：响应中枢 M100 有条件通过审核

**范围：不改变现有 M100 v1 线协议/304 B 黄金样本；不替换 M90/M99 的任何游戏 DLL 或正式版。** 此文是对 [中央审核 PR #66](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/66#issuecomment-7660399680) 的接口交接。代码是 Host 本地、可链接的 M105 边界适配器，真实旧 PSCS 源码挂接以及官方 DXVK 实际像素由后续 M105/S1–S3 工作承担。

**M105 接口源锁（已实际编译验证）**：[M105-INTEGRATION-INTERFACE-LOCK.json](../experiments/ipc-3.0/direct-span/M105-INTEGRATION-INTERFACE-LOCK.json)：`m105_integration_seam.h` SHA256 `1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0`，`m105_win32_shared_state.h` SHA256 `f42d9054a846ec07e3281dd1afc9d255528a0147796792831cd9165b01e4e05f`。所有副节点应在 S1/S2/S3 的真实接口模块中声明这两个 Host-local 接口来源，不能以单独改字段方式修改 M100 v1 wire。首 64-bit 源指纹 `0x1126135a2ab931b0` 仅为快速兼容判别；真正来源完整性须校验上述完整 SHA256。

## 唯一底层 ABI 不变

`m100_contract.h` 的 canonical SHA256 **1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff**，golden 304B SHA256 **fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a**。线内 header 80B、6 条记录头96B、负载128B。官方 DXVK 2.6.1，实验 lane6，仅双方能力认证后可进入。

新增文件：
- `experiments/ipc-3.0/direct-span/m105_integration_seam.h`：共同设备键、协商、原 PSCS 租约、队头授权、资源注册/只读 Pin/Release、DXVK 借用区消费、唯一完成回报、障碍类型；
- `.../m105_win32_shared_state.h`：真实 Windows shared-state InterlockedCompareExchange acquire/CAS，无 `std::atomic` 共享映射 ABI；
- `.../m105_seam_fixture.cpp`：同一 M100 原始黄金向量的 Host 本地接入负例与资源/UID 回调计数；
- `.../m105_interprocess_win.cpp`：Windows 真正两个进程共享 FileMapping（固定旧顺序、真实 Interlocked），一次发布/一次交付/一次 ACK，第二进程重复消费必须失败。这个测试**没有真实 DXVK 绘制**，不能认作 M105 生产功能已打通。

## 原有设备的唯一关联与 Reset

每个 Host 原生设备注册时创建不可复用的 `hostDeviceId`（Host 进程内部整数标识，不是传输的 COM 指针）。令键为 `DeviceKey{sessionNonce,streamId,deviceEpoch,hostDeviceId}`；在同一 session 下，**一个 streamId 只能服务一个设备**，即使两个设备都处于 epoch2 也不可共用 stream。Client 与 Host 通过已存在的设备/有序流映射协商; 不能凭原始 wire 中不存在的“设备指针”推断身份。

Reset/设备丢失/销毁前，旧设备停止新块发布，按原队列封块并等待旧在途块与相关同步回复完成；随后旧资源 token 全部失效、epoch 增加、原队列为同 stream 重新授权序号与租约。epoch 溢出时需新 session 而非静默回到旧值。新设备以新 streamId 重新注册。设备 Reset 不表示 GPU 在途资源可提前回收。

## 原分配器 lease 与区间借用

Client 的原 PSCS writer 获得原分配器 Credit/Slot/Span 后创建 `OriginalPscsGrant`，SlotDescriptor 位于**原映射区**（不是新池）。原授权必须包含 slotIndex、leaseGeneration、offset、capacity、leaseId、blockSequence、firstSequence、recordCount、committedBytes。原有队列 `OriginalQueueHead` 才有权判定 nextSequence、nextBlockSequence、pending control、reset 等待状态。M105 不维护平行的序号表、不新建 ACK 管道、不增加无序队列。

客户端只在获得租约并直接写满最终记录后 Release 发布 Published；Host 在原 FIFO 消费器处理队首时，对 Published 执行 Win32 Acquire，核对 `slot.leaseGeneration == grant.leaseGeneration`、边界、块头 session/stream/epoch/lease/序号与原 allocator 授权一致，只有**原授权**通过，才调用已测试的 M100 `deliver`：

```text
Original PSCS writer: reserve/credit -> direct fill -> publish Published (ONCE)
Original ordered reader: Acquire queue head -> verify grant (NO opcode scan)
Host local handoff: CAS Published -> Borrowed -> one receiver consume
x64 receiver: one structural decode / original UID evidence / Pin resources
    -> complete preflight -> apply once -> release CPU pins
Host: CAS Borrowed -> Completed or Poisoned, call original PSCS completion (ONCE)
Original PSCS allocator: retire lease/credit only after terminal callback
```

未经授权的 stale/bad generation 不能“修复”或 ACK 另一个仍在途的槽位。Receiver 成功与消费完成只表示 DXVK 对该借用区间**不再读取**；若 GPU 异步处理仍需要绑定对象，由定制 DXVK 持有真实后端引用，S3 不能误将 CPU lease release 当成 GPU 已完成。部分执行或返回状态不明一律禁止标量补放。

**UID**：Host 的合格块不扫描具体记录 UID；生产接收端在唯一 decode 后、产生副作用之前，通过 `ResourceApi::verifyOriginalUid(context,DeviceKey,firstSequence+i,uid)` 与原队列已有的 UID 顺序证明核对。不得新造平行 UID。若真实 Host 无法提供这一关系，试验路径不启用，继续原兼容路径。

## 三端共同接口签名（Host-local）

```cpp
struct DeviceKey {
  uint64_t sessionNonce;
  uint32_t streamId,deviceEpoch;
  uint64_t hostDeviceId;
};
using RegisterFn = bool(*)(void*, const DeviceKey&, const ResourceToken&, void*);
using RetireFn = bool(*)(void*, const DeviceKey&, const ResourceToken&);
using ResolvePinFn = bool(*)(void*, const DeviceKey&, const ResourceToken&, PinnedResource*);
using ReleasePinFn = void(*)(void*, const DeviceKey&, PinnedResource*);
using VerifyOriginalUidFn = bool(*)(void*, const DeviceKey&, uint64_t originalOrdinal, uint32_t uid);
using ConsumeBorrowedFn = Delivery(*)(void*, const DeviceKey&, const uint8_t*,
                                     uint32_t, const BlockHeader&, const ResourceApi&);
using CompleteOriginalFn = void(*)(void*, const OriginalPscsGrant&, Delivery);
```

**S3**实现原创建/替换/销毁事件的 Register/Retire，真实设备/类型/代次匹配的 ResolveAndPin，以及同步消费后释放本次 CPU 引用。**S1**接收原 shared span 并一次完整解码，验证原 UID/资源 token 及逻辑状态后再绘制，DXVK 保留独立 GPU 引用。**S2**只向原 writer 接入原 allocator 授权和 Acquire/Release 可见性，若没有唯一线性化队列则不能启新路。**M**独占 Host 队首调用、生命周期仲裁、能力握手与实际机器构建、最终 ACK；S4 独立审计三端成本。

这些签名属于 M105 **集成草案**，并不是已冻结的 DXVK 私有 ABI：S1/S3 若发现真实类型差异，必须向 M 提交同一批版本化更正，而不是在同一 v1 wire 下各自改变线字段。

## 能力协商与同步兼容

无需改变线协议，第一批 **仅允许三端精确支持完整 capabilities=7**（resource1 | float2 | indexed4）、ABI=1、session source fingerprint 完全一致和全部 READY。只有新块**发布之前**才能在能力不一致时走旧兼容路径。v1 fast block 要求头 `requiredCaps=7`、`replyCount=0`、`FlagAsyncNoReply=1`。Host 通过原授权和头检查，不按 opcode 核对各项能力；接收端在一次 decode 中做每条操作对应的检查。

Query/Get/回读、StateBlock、Lock/Unlock、Present、Reset、资源创建/销毁及未知或需要同步 HRESULT 的调用必须先 flush 先前块，然后使用**同一原队列**的原兼容/回复路径；完成 Barrier 与回复之后，新 fast block 才能通过。未授权/旧格式无法在发布后无条件转为标量重放；部分执行失败立刻 Poison 并唤醒原 waiter，严禁执行第二次。

## 可复核实测边界

- `m100_fixture.cpp`：原 304B 真 x86/x64 编译样本；同一字节 SHA 不变。
- `m105_seam_fixture.cpp`：编译的真实 Host-local 模板已包括设备同代次隔离、租约 generation、BlockSeq、LogicalSeq、能力拒绝、同步 Barrier、正确尾损坏 no replay、单次完成回调与资源 Pin/Release 计数。
- `m105_interprocess_win.cpp`：Windows 真实两个进程 + 原地共享 FileMapping + 实际 Interlocked CAS，两次独立客户端尝试，唯一一次成功执行/ACK。附加 CI 将已验证 PE Machine 的**真实 x86 程序作为 Producer，x64 程序作为 Consumer**（反向亦测试）；但这种独立映射是测试夹具，仍**不是旧游戏 PSCS writer/正式 x64 Host 的源内插装，也未运行 DXVK 像素**。
- 计划工作量固定输入：Client 直接写头+payload（304B）与 FNV 检查224B，接收侧一次解码时融合 FNV；**读取224B 哈希输入不等于复制224B**。Host 对字节体零扫描、资源身份 lookup 零次；DXVK 保存 <=64 描述符、每次资源 Pin 后 apply，必须分列描述符、FNV、查找、GPU 引用及线程 CPU。禁止将 Host 局部省时直接预测 FPS。

## 当前准入状态

M100 契约通过条件审核，M105 共同签名、原授权/队首/设备边界已做成 Host-local 可链接模板和真实 Win32 进程同步测试。**S1 真 DXVK、S2 真现有 writer、S3 真资源表、M105 真 x86→x64 official261 完整运行尚未交付**，更不能宣称 FPS/P99 结果。冻结原包、默认 OFF。若当前项目实际 PSCS 分配器/队列无法提供上面的授权凭据，立即 fail closed 并设计旧队列桥接方式，不默认新开路径。

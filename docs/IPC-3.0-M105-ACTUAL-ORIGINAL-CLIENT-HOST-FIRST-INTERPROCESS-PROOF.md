# M105 原 Bridge Client32 → Host64 同队列真 UID 实测交付

本文件与 [M105 Draft PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72) 同源。代码只存在 research 分支、**实验宏默认关闭**。不要误读为游戏已安装 M105 或性能提升。

## 这次真正打通了什么

| 端 | 原始源程序及实际验证 |
| --- | --- |
| 原 x86 Client | **实际提取的** Native+C53 `Bridge<BridgeId::Device>`，和现有 `submitNativeScalar` 共用 **s_pWriterChannel->m_mutex / s_cmdUID / s_cmdCounter**，增加宏保护的 `m105SubmitOriginalDirect`，不创建第二计数器 |
| 原 M101 写入 | 编入真 Client 方法的 `m101_direct_writer.h`，在原 `MessageQueue::M105OriginalSpan` 的**最终 UploadPool 页面**写 `BlockHeader + N*RecordHeader + payload`，同时连续计算 FNV，没有第二份 M100 命令包 |
| 原 PSCS 通道 | 一个原 `UploadPool` slot/generation 派生租约 ID；同一份 lease 的 **64B provenance + 每条4B UID + 原 M100 块**，由原 `StreamWriter` 队首发布为一个 `Upload` marker。Writer lock 下先 flush 较早的 Native/兼容工作 |
| 原 x64 Host | **实际提取的** `Bridge<BridgeId::Device>` `waitForCommand()` → 宏保护 `m105ReadOriginalDirect`：独占原 read ownership，从原 `MessageQueue` 和 `UploadPool` 读取 queue sequence/leaseId，按可信外部 session/stream/epoch 验证 receipt，提供同步回调，最后通过原 `finishRead()` 回信用 |
| 交错验证 | 先原 Native `SetRenderState` UID0，再一块含6个 M100 opcode、实际原 `s_cmdUID` 1–6 的 M101 记录；Host 按原队列顺序依次消费，验证原 ordinal/UID、哈希、结构和信用 |
| 真实 OS 证据 | 使用机械提取的相同 Bridge 核心在**两个独立 Windows PE 进程**中 MSVC x86 Client→MSVC x64 Host，非独立新建模拟 IPC 队列；实际 API 均调用准备后的源中类成员 |

## 实际文件

- `experiments/ipc-3.0/direct-span/m105_original_bridge_client_methods.inl`：M 的 Client32/Host64 **原 `DeviceBridge` 内联入口**，分别接原锁分配 UID + M101 writer、原队首 Read/Finish；只有 `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1` 才编入。
- `scripts/prepare_pscs_m105_original_upload_transport.py`：必须先执行原 Native+C53 来源收据验证，再向临时准备的源树严格 SHA 锁定注入 `util_bridgecommand.h`、`ipc_full/message_queue.h`、`upload_pool.h` 与所需原 M100/M101 头；**不改主仓库的游戏补丁、发行 DLL 或正式版**。
- `tests/ipc-3.0/m105_original_bridge_x86_x64_queue.h`：来自旧 Bridge 的实际 x86/Host64 双进程操作，包含一条原 Native 前置屏障 + 6 条 M100 borrowed span（VB/IB/Texture/VS/PS/Indexed Draw），只验证原传输、UID 与解码，不创建游戏 D3D9 对象。
- `scripts/prepare_m105_original_pscs_process_fixture.py`：机械提取原生产源，验证提取清单 SHA 后构建同源 PE 夹具。
- `scripts/run_m105_original_pscs_process_fixture.py`：只允许两个 PE 角色、唯一 GUID、单次实际发布和原 credit 回收，输出带 source/PE SHA 的 JSON 证据。
- `.github/workflows/ipc-3-m105-original-pscs-transport.yml`：Windows x86/x64 与 Linux UID 测试、真原 Bridge 双进程测试，以及真实 Native+C53 Bridge 实验 x86/x64 全量源码编译；未上传玩家安装包。

## 已证实的边界

[CI #49041987340](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041987340) 在本文件写入时，**“ACTUAL x86 DeviceBridge UID -> original shared UploadPool/FIFO -> x64 DeviceBridge reader” 步骤已标记 SUCCESS**，并且三平台原 UID receipt 测试 SUCCESS；原 Bridge 全工程编译最后结果另以 CI 终态为准。

本次比旧版高一级：真正运行原 `s_cmdUID` 授权和原完整队列 credit，未通过“另造一个消息队列”绕开 Bridge 层；此结论仅针对**独立进程夹具**，不针对真实游戏运行。

## 不可混称：游戏调用点仍未连接

1. 现有 D3D9 `SetStreamSource/SetIndices/SetTexture/Set*Constant/DrawIndexedPrimitive` 尚未统一转成 **身份可信的 M100 resource token**，正常游戏代码仍走旧路径。新增 `m105SubmitOriginalDirect` 是实验入口，并非自动替换这些调用。原资源生命周期与 S3 `Registry` 创建/注册/Reset 绑定要先完成。
2. 原游戏 Host 的 `server/main.cpp` **还没有**从原 Host 队首自动将特殊 Upload marker 送入 M105 `HostDxvkV2` / S3 生命周期并完成真实 COM setters/DXVK 路由；当前消费者是从同源 Host 原 reader 类调用的独立测试函数。
3. SessionNonce、streamId、epoch 和三端 M100 capability/fingerprint 在真实游戏生产进程内的握手尚未由运行时正式签发；夹具使用经过固定测试协议的身份，**不等于游戏信任链**。
4. 首个原队列 publication 序号为0，而原 M101 v1 要求 `blockSequence>0`；当前夹具先发布一个原 Native 命令，再发布序号1的 M100。**生产首次启动/Reset/重附着必须显式约束或修正这一边界**，不能在首次 Draw 静默绕过。
5. 原 Query/StateBlock/Lock/Present/Reset/退出等控制顺序与收到回复后的 ACK 唤醒在真实游戏尚未验证；游戏内 displayed P99、独占三端 CPU、FPB/DM 混合负载、高压批次分布仍 UNKNOWN。

**正式禁令**：不可据此制作 M106 玩家包，也不能声称 FPS 有任何提升。冻结 M90/M99 和 v1.3.8，正常桥行为不改变。S1 private official DXVK 内部执行继续独立优化，M105 public receiver 保留 correctness 对照。

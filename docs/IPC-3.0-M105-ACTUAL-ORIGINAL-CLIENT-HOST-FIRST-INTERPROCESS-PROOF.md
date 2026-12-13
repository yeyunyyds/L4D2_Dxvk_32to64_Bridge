# M105 原 Bridge Client32 → Host64 同队列真 UID 实测交付

本文件与 [M105 Draft PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72) 同源。代码只存在 research 分支、**实验宏默认关闭**。不要误读为游戏已安装 M105 或性能提升。

## 这次真正打通了什么

| 端 | 原始源程序及实际验证 |
| --- | --- |
| 原 x86 Client | **实际提取的** Native+C53 `Bridge<BridgeId::Device>`，和现有 `submitNativeScalar` 共用 **s_pWriterChannel->m_mutex / s_cmdUID / s_cmdCounter**，增加宏保护的 `m105SubmitOriginalDirect`，不创建第二计数器 |
| 原 M101 写入 | 编入真 Client 方法的 `m101_direct_writer.h`，在原 `MessageQueue::M105OriginalSpan` 的**最终 UploadPool 页面**写 `BlockHeader + N*RecordHeader + payload`，同时连续计算 FNV，没有第二份 M100 命令包 |
| 原 PSCS 通道 | 一个原 `UploadPool` slot/generation 派生租约 ID；同一份 lease 的 **64B provenance + 每条4B UID + 原 M100 块**，由原 `StreamWriter` 队首发布为一个 `Upload` marker。Writer lock 下先 flush 较早的 Native/兼容工作 |
| 原 x64 Host | **实际提取的** `Bridge<BridgeId::Device>` `waitForCommand()` → 宏保护 `m105ReadOriginalDirect`：独占原 read ownership，从原 `MessageQueue` 和 `UploadPool` 读取 queue sequence/leaseId，按可信外部 session/stream/epoch 验证 receipt，提供同步回调，最后通过原 `finishRead()` 回信用 |
| 原队列两组真实验证 | (A) 原 Native `SetRenderState` UID0 → 6个 M100 UID1–6 / blockSequence1；(B) **无需预热，首个发布就是 M100，原 UID0–5 / blockSequence0**。Host 两组都在原 FIFO 消费、检查原 ordinal/UID、FNV、lease 与信用归还。 |
| 真实 OS 证据 | 使用机械提取的相同 Bridge 核心在**两个独立 Windows PE 进程**中 MSVC x86 Client→MSVC x64 Host，非独立新建模拟 IPC 队列；实际 API 均调用准备后的源中类成员 |

## 实际文件

- `experiments/ipc-3.0/direct-span/m105_original_bridge_client_methods.inl`：M 的 Client32/Host64 **原 `DeviceBridge` 内联入口**，分别接原锁分配 UID + M101 writer、原队首 Read/Finish；只有 `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1` 才编入。
- `scripts/prepare_pscs_m105_original_upload_transport.py`：必须先执行原 Native+C53 来源收据验证，再向临时准备的源树严格 SHA 锁定注入 `util_bridgecommand.h`、`ipc_full/message_queue.h`、`upload_pool.h` 与所需原 M100/M101 头；**不改主仓库的游戏补丁、发行 DLL 或正式版**。
- `tests/ipc-3.0/m105_original_bridge_x86_x64_queue.h`：来自旧 Bridge 的实际 x86/Host64 双进程两组操作（原 Native 前置屏障与**首块直接 M100 seq0/UID0**）及6条 M100 borrowed span（VB/IB/Texture/VS/PS/Indexed Draw），只验证原传输、UID 与解码，不创建游戏 D3D9 对象。
- `scripts/prepare_m105_original_pscs_process_fixture.py`：机械提取原生产源，验证提取清单 SHA 后构建同源 PE 夹具。
- `scripts/run_m105_original_pscs_process_fixture.py`：只允许两个 PE 角色、唯一 GUID、单次实际发布和原 credit 回收，输出带 source/PE SHA 的 JSON 证据。
- `.github/workflows/ipc-3-m105-original-pscs-transport.yml`：Windows x86/x64 与 Linux UID 测试、真原 Bridge 双进程测试，以及真实 Native+C53 Bridge 实验 x86/x64 全量源码编译；未上传玩家安装包。

## 已证实的边界

[**原版 CI #49041987340 4/4 SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041987340) 以及 [**首块问题最终 CI #49043554106 4/4 SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043554106)，确认 Linux GCC、MSVC x86、MSVC x64 原 UID receipt 和准备后的实际 Native+C53 Bridge **x86/x64 全工程编译**通过。Windows job `150855394012` 实测两个真实 x86 Client ↔ x64 Host 独立 PE 通道：`M105_REAL_ORIGINAL_FIRST_BLOCK_SEQ0_UID0_NO_PRIMER_PASS`、`M105_REAL_ORIGINAL_PSCS_X86_SOURCE_UID_TO_X64_POOL_FIFO_PASS`、`M105_REAL_PREPARED_QUEUE_X86_X64_OPT_IN_SOURCE_COMPILE_PASS`，原序号和实际 CPU credit 都归原 PSCS 所有。

本次比旧版高一级：真正运行原 `s_cmdUID` 授权和原完整队列 credit，未通过“另造一个消息队列”绕开 Bridge 层；此结论仅针对**独立进程夹具**，不针对真实游戏运行。

## 不可混称：游戏调用点仍未连接

1. 现有 D3D9 `SetStreamSource/SetIndices/SetTexture/Set*Constant/DrawIndexedPrimitive` 尚未统一转成 **身份可信的 M100 resource token**，正常游戏代码仍走旧路径。新增 `m105SubmitOriginalDirect` 是实验入口，并非自动替换这些调用。原资源生命周期与 S3 `Registry` 创建/注册/Reset 绑定要先完成。
2. 原游戏 Host 的 `server/main.cpp` **还没有**从原 Host 队首自动将特殊 Upload marker 送入 M105 `HostDxvkV2` / S3 生命周期并完成真实 COM setters/DXVK 路由；当前消费者是从同源 Host 原 reader 类调用的独立测试函数。
3. SessionNonce、streamId、epoch 和三端 M100 capability/fingerprint 在真实游戏生产进程内的握手尚未由运行时正式签发；夹具使用经过固定测试协议的身份，**不等于游戏信任链**。
4. 首个原队列 publication 序号0已经通过**宏保护、Source SHA 锁定的临时实验构建**证明：保留原 S2 M101 Git blob 不变，只在临时 Native+C53 中放宽此不适用于原 FIFO 的先验限制；首个块合法 UID0，**不要求预热命令**。但真实游戏 Reset/设备重建后的 epoch、原资源注册、多个流之间的首块仍须分别测试，不能用首次进程测试替代。
5. 原 Query/StateBlock/Lock/Present/Reset/退出等控制顺序与收到回复后的 ACK 唤醒在真实游戏尚未验证；游戏内 displayed P99、独占三端 CPU、FPB/DM 混合负载、高压批次分布仍 UNKNOWN。

**正式禁令**：不可据此制作 M106 玩家包，也不能声称 FPS 有任何提升。冻结 M90/M99 和 v1.3.8，正常桥行为不改变。S1 private official DXVK 内部执行继续独立优化，M105 public receiver 保留 correctness 对照。

## 新增 Host 原物理借用 → 新版 S3 verified → 官方 DXVK V2（独立正确性门禁）

M 另新增 `m105_host_original_queue_dxvk_dispatch.h`：接受**已由原 Host DeviceBridge 有序队首借出的**原 UploadPool `Borrowed`，不再创建一份 M100 slot/CAS，不复制正文或重建资源快照；从同一 lease 的 UID receipt 构造调用 DXVK V2 的唯一原 UID oracle。S3 原封导入的新 `m102_verified_device.h`、`m102_d3d9_attestation.h`、`m102_m105_verified_adapter.h` 在 x64 Host 负责 canonical COM 身份与 typed S3 scoped Pin。实际 Win64 MSVC Host 源码接口及原跨位数进程 CI [#49043166713 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043166713)。

[官方 DXVK2.6.1 实际渲染 CI #49043132522](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043132522) 原生日志**已经打印** `M105_REAL_VERIFIED_S3_DXVK261_UID_V2_FULL_PIXELS_PASS` 和 `M105_REAL_ORIGINAL_UPLOADPOOL_UID_CHECKED_S3_DXVK261_PIXELS_PASS`，含 5882 colored / real COM GetDevice/canonical identity / 原 UID receipt 伪造零 Pin / 1 indexed Draw 实像素对照。**该工作流整体第一次仍为 FAILURE**：旧测试尾部以 `rejectedUids==1` 假设只跑一条伪造 UID 路径，新增 S3 checked 负例后实际旧回调拒绝两次。已修正为 `==2`， [重新运行官方261 CI #49043877834](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043877834) 完整终态另行验收；不能因为单项 PASS 就伪称整项绿，也不能继承以前旧 unverified S3 的完整绿。

**仍缺真实游戏 `server/main.cpp` 的 Host 全自动分派、Create/Destroy/Reset 的 S3 注册、Client 真资源 generation 的可信映射、同步/回复障碍和游戏时序。** 本节源内像素夹具的原 Pool prefix 由测试装配，虽然格式与已独立跨位数通过的原 Pool 物理收据相同，**二者尚未在同一游戏进程链路连为单次 GPU Draw**；不得提供玩家 M106 或性能宣称。

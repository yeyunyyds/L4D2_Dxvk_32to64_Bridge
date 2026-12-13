# S2 M105 · CreateDevice 原 UID 回复前沿与跨代保护（独立交接）

本分支只给 M 的 **CreateDevice 会话入口之前**增加可复用的 Source 侧状态门禁及负例，不改原游戏入口，不自动启用，MUP1/M100 字节、原 PSCS FIFO、DXVK261、稳定 v1.3.8 全部不变。配合 [S2 PR #81](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/81)：**#81 检查 HostConfirmedBarrier 以后真正 arm 的 Client Create/Destroy Reply；本补丁专测 CreateDevice Offer 已发布、Host ACK 尚未取得、拒绝/丢失/重放与独立 NEXT UID/ordinal 前沿**。两个模块没有共享可变全局状态，M 选定最终集成点前勿把它们视为已经接入原游戏。

## 原 Source 真实调用点与协议身份

| 同步步骤 | 原游戏原位入口 | 必须由 M 提供的唯一权威 | Source 必须拒绝 |
|---|---|---|---|
| CreateDevice 成功 | `bridge/src/client/d3d9_device_base.cpp` 的创建成功和原 `Bridge_Response` HRESULT | 刚刚写入的真实 `DeviceBridge::Command` 的 `get_uid()` 和 `get_counter()`；LDB 在析构时推进 counter | 伪造 UID、无原 Writer 锁、原 FIFO 尚有未完成旧控制 |
| Host 接受/拒绝 | 原 Host `server/main.cpp` 已持有同一原 FIFO 队首 + 真 D3D9 COM + 官方 DXVK261 V2 模块 | **同一原 UID 的** `Bridge_Response`；`OriginalAccept` 回显 challenge，epoch，stream，原设备句柄，Host opaque DeviceKey | 未回复、超时、错误 UID、S_OK 但无 80B Accept、旧 Challenge/epoch/Host 身份 |
| 源端可启用点 | `DeviceBridge` 原 Writer mutex 下，处理完 ACK 之后 | source independently-read NEXT UID **和** NEXT ordinal，必须与已认证的 Host NEXT 前沿严格相等 | 快路径在 ACK 之前执行、UID 相等而 ordinal 不等、缺 Host 原 FIFO 屏障 |
| 资源 Create/Destroy | `d3d9_device.cpp` 三种 Create，`d3d9_texture/vertexbuffer/indexbuffer.cpp` Destroy | 原资源命令的 UID/ordinal + 已确认的 64B S3 `Wire`，在原 writer 锁下更新 `Receipts` | 只有旧 HRESULT 却凭空生成 token，Retire 发送之前未栅栏，迟到的旧 epoch Wire |
| Reset/丢失/断开 | 原设备旧 epoch 完成后的恢复/销毁门禁 | 已停止 Source 写入 + 原 UploadPool loan 归还 + Host S3 pending COM Release/Pin 与 Ledger 排空 + 原 Reply loan 归还 + epoch 递增 | 未排空直接清空 fault、同 epoch 再 arm、延迟旧回复修改新代 token |

**关键事实：** UID 可以因夹杂 Native 命令出现间隙；ordinal 由原 LDB `Present()` 调用 `reset_counter()` 按帧归零，不能通过 UID 推算。旧 CreateDevice Offer+ACK **不能证明**后续原 Writer next ordinal。Host 必须在原有控制顺序屏障独立确认其前沿；当前 `OriginalAccept` 结构没有明确携带 Host-next UID/ordinal，`OriginalAckGate::commitOriginalSourceFrontier` 特意要求 M 从一个独立、确实已认证的来源传入该对值，**不能从 `offerUid+1` / `ordinal+1` 猜测替代**。

## 与 PR #81 互补的负例

[`m105_client_original_ack_barrier.h`](../experiments/ipc-3.0/direct-span/m105_client_original_ack_barrier.h) 的 `Phase`：
`Unarmed→WaitingOriginalReply→ReplyVerified→ReadyToArm`。可信 `S_FALSE` 独立转 `HostDeclined`，任何回复丢失、错 UID、错 Challenge、错 epoch、游标不一致等进入 `Poisoned`。**在 `WaitingOriginalReply` / `ReplyVerified` 绝不执行 MUP1，也不可走旧 Native 重放。**

[`test_m105_client_original_ack_barrier.cpp`](../tests/test_m105_client_original_ack_barrier.cpp) 使用实际的 M105 `OriginalOffer`/`OriginalAccept`、M100 `TrustedIdentity`、S2 现存 `Receipts` 和 64B `Wire`，验证：未确认、延迟回复、合法 S_FALSE、错误原 UID、UID 间隙、原 ordinal 重置、错误 Host NEXT 前沿、原 Writer 锁丢失、错误 epoch、真实 source token 首次可见性与 Retire fencing、旧回复不能激活新 epoch。这里的 `originalReplyAuthenticated=true` 是**单元测试提供的已验证输入**，不是已从游戏进程实际取得的证据。

完整跨进程原 FIFO 及 CreateDevice 原码负例要单列：M PR #76 的原 x86 Client32/Host64 双进程测试已有 0xfffd 旧控制原 UID S_FALSE 断言；真实游戏会话正确性必须由 M 统一接线、一次性源码构建及实机像素/异常日志来证明。**不单独申请玩家测试，不宣称 M106 或 FPS/高压收益。**

## 接入要求

M 可以从此补丁摘取单独状态门禁，或者将这些断言映射到已有 Client runtime；不应在已有 #81 的 `ClientActivationGate` 与此门禁上各安装一个独立真实 arm，防止双重状态源。保持 **一个 Source `arm`、一个 Host VerifiedRegistry、一个老 PSCS 队列**。PR #81 继续接管 arm 后的资源处理及撤销。任何异常必须保留真 UID 证据，不靠重放或复刻数据包来继续运行。

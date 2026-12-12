# M105 原 PSCS 有序 UID 授权接入门槛（V2；实验默认关闭）

此文明确**真实游戏 Host 尚缺的运行时来源**，防止把 fixture 的预置 UID 数列误当成游戏生产数据。联合代码见 [Draft PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72)；官方 DXVK 2.6.1 锁定 `2b1a284f8453baa2bd193709b67e5183074c74ba`。

## 已经过的真实证据与未解决的来源

- M101 x86 原地 Writer → 真 Windows FileMapping/Interlocked → M105 Host 授权/lease → M102 x64 Registry Pin/Release，跨进程原生 CI #49033550616 两任务通过；此处旧 PSCS allocator 和 UID oracle 仍为夹具提供。
- 真实 official261 DXVK M103 + M102 Registry 全像素 CI #49033624205 成功，且 x86 M101 原生样本字节 SHA 正确；此处 M100 golden 来自原始 M101 x86，但不是游戏实时旧队列。
- M105 特有的 `LdbDxvkM105QueryDirectSpanReceiverV2` 只在 **x64 同进程**导出，要求原始 source callback `verifyOriginalUid(ctx,firstOrdinal+i,decodedUid)`，检查在 DXVK 一次 decode 之后、任何 COM Pin 和渲染 Setter 之前执行。原 M103 `V1` 导出仍供老测试，**M105 Host 不许退回 V1**。
- **未完成**：旧游戏实际 PSCS Writer/Host ordered reader 并没有已证明的跨进程 `ordinal -> UID` 授权数据接口；M105 当前夹具对 1000..1005 与 500..505 的 oracle 是测试数据，不是真实运行时证明。不能从 V2 raster 通过推断此缺口已完成。

## 1. 来源必须来自同一现有 Writer 锁，而不能重建第二份计数器

本仓库 `scripts/prepare_pscs_native_hotpath.py` 精确插装表明：已有 `DeviceBridge::submitNativeScalar` 在原 Writer mutex 下读取原 `s_cmdUID`，然后经既有 `MessageQueue::submitNative`/原有有序 StreamWriter 发布；Host 的 `drainNativeScalar` 消费现有 `pscs_core::Header.uid`。M105 新格式会把多条原调用收束成一个 M100 block；仅凭 `firstSequence`（原 logical ordinal）不能推出每条原 UID，因为原路径存在 UID gaps。也不能接受“UID 单调递增”代替来源证明。

**生产接入优先方案**：让旧 Writer 在同一把原锁内、按原 UID 授权顺序产生一份**与该租约绑定的、有界 UID receipt**，并随原有 ordered queue control/lease 元数据发布，不另开队列、不追加第二份完整命令体。receipt 至少绑定 `sessionNonce/streamId/deviceEpoch/leaseId/blockSequence/firstSequence/recordCount` 和恰好 `recordCount` 个原始 UID 值。它的大小、身份来源、发布/回收时点和队列版本必须显式 source-lock。

该建议**尚非已经验证的生产共享内存布局**：旧队列若无法承载这些授权数据，必须保持 M105 OFF；需另行设计同源元数据及版本协商，禁止把 x86 指针或动态回调传给 x64 Host。

## 2. 一次 publish、一次 consume，与原回复/Reset 交错

生产 Writer 在原锁内建立原授权 `OriginalPscsGrant`：先获取旧信用和 slot generation，写完成最终 80B Header+body，同时封存本次原 UID receipt，再通过 Win32 Release CAS 一次发布 `Published`。只在发行前失败时用原兼容路径，**发布后禁止试图补走标量重放**。普通/不支持命令由原 Writer 锁内 flush 已有 M100 块后，再写同一个有序队列。

原 Host 有序消费者必须先获得原队头 `OriginalQueueHead`，检查相同 device、epoch、块序号、租约及没有前置同步控制等待；只调用 `m105::deliverHead` 一次，最后由原 completion/wake/credit 链路 ACK。Host 对合格块不访问 opcode record body，不重建资源快照，不执行任何逐记录 COM Setter。独立 receipt 仅由 V2 接收器在一次权威 decode 后通过 Host-local oracle 查询，不是由 Host 重扫 body。

原 `Query/Get/StateBlock/Lock/Unlock/Present/Reset/Resource lifetime` 需 flush 和完整原回复/完成屏障后才允许下一个 fast block，发生设备 epoch 变化时 UID receipt/旧 S3 token/未完成租约全部失效。超时、退出、slot ABA、序号回绕时 fail closed 并唤醒原 waiter。

## 3. 性能和安全边界

独立 UID receipt 带来的额外 metadata bytes、计算/写入 CPU、共享内存占用、Client 原锁等待、Host 获取/校验 CPU、DXVK callback CPU 必须各自记账，不得只报告“Host 零扫描”而隐去代价。若将每条 UID 重复放回新的完整消息体，就失去“Client 不生成第二份完整命令包”的本意。

M100 线上 header ABI SHA256 `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`、304B golden SHA256 `fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a` **不允许暗改**。任何扩展旧共享元数据布局都需独立 build/fingerprint/version 及完整 A/v5 回退验证。M90/M99 和 stable 保持冻结。

**下一验收**：M 在真实 PSCS Client 旧 Writer 与 Host 旧 queue head 上出具 UID receipt 源锁/线性化/混合控制命令与超时实证，接通真正 runtime 的 M105 `HostDxvkV2`。S4 用真实批量分布和每千 Draw 分端独占 CPU/队龄 + displayed P99 判断是否值得 M106 探索实机。直到此验收成功，任何基于独立黄金夹具的“已完成游戏三端集成”说法均不准确。

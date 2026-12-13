# M105 P0 原游戏 Reset：同一原 FIFO 安全退役协议（实现中）

## 根因与目标

真实 L4D2 主菜单 `M105OriginalGameSession=True; OriginalDrawMode=0` 仍冻结。原 Client 在 23:49:09.213 记录 `M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0`；此前 Client SwapChain 两次提交跨度约 9.7s，之后 Host 至少 600 次 Present 返回 `S_OK`，屏幕依旧静止。Reset 拒绝是**已证实缺陷**，并不能独立解释首次显示停止前的全部状态。**停止重复 Mode0 实机测试。**

不能仅将 `if(mode==0)` 放行：Host 已认证设备 UID/epoch，S3 持有真实 COM 注册资源，Client 亦有收到 Host 回执的 token 缓存。单侧放行将导致旧资源在新一代设备下重用。

## 本轮已实现（源码／离线），尚未进入真实游戏 Reset handler

- `m105_source_resource_receipts.h`: `Receipts::quiescent()` 同时拒绝仍有效的 token 和仍未收到 Host ACK 的 Retire tombstone；未 arm 的表**不能**当作 quiescent。
- `m105_original_client_resource_callsites.h`: `disarmAfterQuiescence()` 不再在资源未清空时直接丢弃旧客户端凭据。
- `m105_original_host_session_bundle.h`: `canDetachAfterOriginalQueueDrained()` 验证全原 Host endpoint/UID witness、ledger、ingress 仍与同一活跃对象匹配。
- `m105_original_s3_device_binding.h`: 先执行 Host 只读 preflight，再调用可能**不可逆**的 S3 `proveOldEpochDrained()`，避免明显的半退役顺序问题。
- `m105_original_reset_drain_protocol.h`: 保留原 `DeviceBridge` FIFO 的控制命令 `0xfffc`，固定 **72B Offer + 72B Accept**。UID 和独立帧内 ordinal、source device ID、Host opaque ID、session nonce、old epoch、**exact next epoch=old+1**、M100 指纹、一次性 challenge 都要匹配。验证 Client 真实原 UID 响应，不接受外部复制的旧 ACK、猜测的设备指针、跳过 epoch。
- `m105_original_reset_source_barrier.h`、`m105_original_client_receipt_bridge_methods.inl`：现在有同一原 `DeviceBridge` Writer mutex 下的 `seal→single 0xfffc offer→authenticated ACK+disarm→open` 状态机。接入了真正原 `Command` 构造器的发布许可判断；封闭后的非 Reset 命令会让原 Bridge 终止发送，不可无声重试。
- `prepare_m105_original_client_resource_callsites.py`：在临时准备的原 `util_bridgecommand.cpp` 注入构造器入口检查，并在原 `m105SubmitOriginalDirect` 插入相同屏障。新版 typed M101 PSCS publisher 也在相同 writer mutex 内检查；防止仅阻断传统命令、却遗漏直通 UploadPool/UID 发布。
- 原始 Client 生命周期回执 `m105ApplyOriginalLifecycleReply` 和 `m105FenceOriginalRetire` 同样在封闭后拒绝更新凭据/墓碑，防止同步后的资源表重新被迟到回执污染。
- `m105_original_client_resource_callsites.h`：现保留原 `CreateDevice` 认证回执的 **opaque Host Device ID**，供精确 old-epoch Reset Offer 使用；不尝试传送/解引用 x64 COM 指针。
- `m105_original_create_device_client.h`：已准备好 `requestResetDrainOnOriginalQueue`，从原 Writer 捕获 UID 和 frame-local ordinal，发送真实 `0xfffc`，读 UID 相关的原 `Bridge_Response`，对 72B ACK/Challenge/Epoch/Host ID 做严格验证，成功后在同一 writer mutex 内先 disarm，再解封。**仍未连接实际 Reset/ResetEx callsite**；Host 无真实 Loan 证明时仍固定拒绝。
- `m105_original_create_device_host.h`: `OriginalHostCreateDeviceOwner::receiveOriginalResetDrain()` 在确认本轮原 FIFO head 归属、Client 出版停机证据、原 UploadPool loan 退回及真实 S3/ledger 退役之后，**才**生成 Host 同 UID Reset ACK。该方法现在由原 Host `0xfffc` switch **REFUSE-ONLY** 接入，同一个 `OriginalHostCreateDeviceOwner` 同时负责 `0xfffd` CreateDevice 和 `0xfffc` Reset；在原 Client Writer stop、Host UploadPool loan drain 的真实证明未接入前固定传 `false,false`，因此不会发出 Reset S_OK。所有布尔证明必须来自实际原队列状态，不能信任客户端载荷。


- `m105_original_create_device_host.h` + 原 Host `prepare_m105_original_create_device_runtime.py`：Create/Reset 使用同一个真实 Host S3 Owner，原 DeviceBridge `0xfffc` switch 已存在，**尚未接入有效 writer-stop/loan-drain 证明**，所以始终拒绝 Reset 且不会向客户端谎报成功。

## 最新原始跨进程构建与 Host UploadPool 证据

C53 的原 `DeviceBridge::Command` 构造器是经过重构的 timed-lock + `Command::abort()`，不再是上游 NVIDIA 的裸 `m_mutex.lock(); #endif` 边界。M 原客户端埋点已改为在**真正取得 C53 Writer 锁以后、`begin()` 与 UID 发布以前**注入发布屏障，拒绝非法旧命令时通过该类自有 `abort()` 清理；没有全局 `gbBridgeRunning=false` 的误杀。早期 CI 发现原跨进程夹具提取了 `util_bridgecommand.h` 类体却漏掉其新顶层 Reset barrier include；`prepare_m105_original_reply_process_fixture.py` 现逐字节确认复制自已锁定的原 `ipc_full/m105_original_reset_source_barrier.h`，并恢复同一头文件，真实 Client32/Host64 编译门禁 #49088594562 SUCCESS。

Host 原始 UploadPool **不再全靠外部 bool**：`prepare_pscs_m105_original_upload_transport.py` 现在增加 `m105NoOutstandingOriginalLoans()`，在真实共享 `Lease` 数组读原子状态；状态 `1=producer` 或 `2=published/borrowed` 均视为未归还，`0=free` 与 `3=reader-released` 才允许“贷款快照无在途”。`MessageQueue::m105AllOriginalLoansReturnedAtResetHead()` 限定 Host 正在消费自己的 **0xfffc 当前原 FIFO 头**（且不存在当前 external borrow）；游戏 Host case 使用真实队列实例读取并记录 `loans_returned=0/1`。

**这仍是快照而非安全 Reset 授权。** 原 Client Writer 必须被真实 fence 阻止后续所有原 Native/Direct/Typed 出版，才可将 Host `authenticatedClientPublicationStopped` 置为真；目前 Host case 仍明确传入 `false` 并 **始终返回原同 UID `S_FALSE`**。不得将一次 SharedPool 读数或客户端自报停止当成 Host 的 epoch 权限，不得偷换为成功的 `Reset`。新的原 x86/x64/MSVC 与 DXVK261 同源 CI 编译完成前，不标注该快照为实际 Host 运行通过。

## 已通过的否定门禁

`test_m105_reset_receipt_quiescence.cpp`: live VB/IB token、pending Retire、跨 epoch 回执均不得清空 Client 源表。新的 `test_m105_reset_drain_protocol.cpp`: 无原 writer fence、资源未清、无原队列 head、Host 未证明 S3 退役、错 UID/nonce/challenge、旧 ACK 重播、超大或跳跃 epoch 均拒绝。

此外原 Win x64 Host 会话编译测试拒绝仅凭三个伪造的 `true` 布尔值将未安装 S3 视为已退役。原 Host S3 链路 native test 拒绝未安装 Owner 的 Reset ACK。

以上测试通过仅代表**离线边界正确性**，不是游戏 Reset 成功，也不是画面正常或 FPS 提升。

## 下一步必须完成的真实游戏接线

1. **S2 / M Client Writer**：上述 Source Seal、Command 构造器、Direct/Typed PSCS、迟到回执拦截均已注入实验源码，并准备了同 UID Reset ACK 客户端函数；仍需严格验证真实 x86 编译与并发时的原队列封闭，且**尚未从真实 Reset/ResetEx 调用函数**。原 Source Stop 证明不能由客户端负载中的布尔字段伪造。
2. **M / S2 Host ordered reader**：`0xfffc` 已接到原 Host switch，且与 `0xfffd` CreateDevice 共用 `originalGameOwner<DeviceBridge>()`。当前 `0xfffc` **固定拒绝未被真实证明的排空请求**（原 Client Writer stop 和 Host UploadPool loan drain 两个参数为 `false`，返回同 UID `S_FALSE`）；下一步必须以实际队列和 source-stop 证明替换，且原 Client 对 `S_FALSE` 必须终止，不得落到旧 Reset。
3. **S3 / Host epoch**：证明真实 Host ledger 无已登记 live resource、VerifiedRegistry 无未完结 COM Pin/Release callback，严格完成 old epoch retirement；任何 BUSY 均拒绝，而非把 D3DERR_DEVICELOST 改写成 S_OK。
4. **M / Client Reset**：原队列请求/ACK 及同锁先 disarm 后开闸的源级函数已准备，待 Host 真实 Loan/S3 gate 成立后再注入 Reset/ResetEx callsite。只有真实 UID 相关的 `Bridge_Response` + 精确 72B ACK 才可继续旧 D3D9 Reset；初期先返回传统渲染，不自动重启 MUP1。
5. **S1 / S4 实际画面**：在菜单连续帧变化和后续一次 Reset 成功被确认为真实的动态画面之前，不重新开启 Mode1/2，不开展 FPS/P99/M106。

## 验收与发布限制

- 稳定 `v1.3.8`、`M100` 公共 ABI、旧队列和 `Client.m105OriginalGameSession=False` 默认行为不变。
- 源/Host/official DXVK261 真实编译与图形单测必须同源全绿；当前新 Reset wire **没有**接入游戏运行态，因此不应交付玩家做新 Reset 实机。
- 任何失败路径在未发布 Reset ACK 前都要封闭，不能默认转成传统 Reset；已经发行 Reset ACK 后，也不能再凭 Timeout 重试同一个 UID 和 COM Reset。

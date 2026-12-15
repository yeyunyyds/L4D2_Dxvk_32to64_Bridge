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
- `m105_original_reset_source_barrier.h`、`m105_original_client_receipt_bridge_methods.inl`：现在有同一原 `DeviceBridge` Writer mutex 下的 `seal→single 0xfffc offer→authenticated ACK+disarm→open` 状态机。接入了真正原 `Command` 构造器的发布许可判断；封闭后的非 Reset 命令会调用 C53 原 `Command::abort()` 拒绝发布，不会伪造新 UID/重放；不会粗暴修改全局 `gbBridgeRunning`。
- `prepare_m105_original_client_resource_callsites.py`：在临时准备的原 `util_bridgecommand.cpp` 注入构造器入口检查，并在原 `m105SubmitOriginalDirect` 插入相同屏障。新版 typed M101 PSCS publisher 也在相同 writer mutex 内检查；防止仅阻断传统命令、却遗漏直通 UploadPool/UID 发布。
- 原始 Client 生命周期回执 `m105ApplyOriginalLifecycleReply` 和 `m105FenceOriginalRetire` 同样在封闭后拒绝更新凭据/墓碑，防止同步后的资源表重新被迟到回执污染。
- `m105_original_client_resource_callsites.h`：现保留原 `CreateDevice` 认证回执的 **opaque Host Device ID**，供精确 old-epoch Reset Offer 使用；不尝试传送/解引用 x64 COM 指针。
- `m105_original_create_device_client.h`：已准备好 `requestResetDrainOnOriginalQueue`，从原 Writer 捕获 UID 和 frame-local ordinal，发送真实 `0xfffc`，读 UID 相关的原 `Bridge_Response`，对 72B ACK/Challenge/Epoch/Host ID 做严格验证，成功后在同一 writer mutex 内先 disarm，再解封。**现由后续 CreateDevice source overlay 接到真实 Reset/ResetEx 两个 Client32 调用点**；只有 72B 同 UID ACK 严格通过后才能继续原后端 Reset。Host 无真实 Source Stop 证明仍固定拒绝，不能宣称游戏恢复。
- `m105_original_create_device_host.h`: `OriginalHostCreateDeviceOwner::receiveOriginalResetDrain()` 在确认本轮原 FIFO head 归属、Client 出版停机证据、原 UploadPool loan 退回及真实 S3/ledger 退役之后，**才**生成 Host 同 UID Reset ACK。该方法现在由原 Host `0xfffc` switch **REFUSE-ONLY** 接入，同一个 `OriginalHostCreateDeviceOwner` 同时负责 `0xfffd` CreateDevice 和 `0xfffc` Reset；在原 Client Writer stop、Host UploadPool loan drain 的真实证明未接入前固定传 `false,false`，因此不会发出 Reset S_OK。所有布尔证明必须来自实际原队列状态，不能信任客户端载荷。


- `m105_original_create_device_host.h` + 原 Host `prepare_m105_original_create_device_runtime.py`：Create/Reset 使用同一个真实 Host S3 Owner，原 DeviceBridge `0xfffc` switch 已存在，**尚未接入有效 writer-stop/loan-drain 证明**，所以始终拒绝 Reset 且不会向客户端谎报成功。

## 最新原始跨进程构建与 Host UploadPool 证据

C53 的原 `DeviceBridge::Command` 构造器是经过重构的 timed-lock + `Command::abort()`，不再是上游 NVIDIA 的裸 `m_mutex.lock(); #endif` 边界。M 原客户端埋点已改为在**真正取得 C53 Writer 锁以后、`begin()` 与 UID 发布以前**注入发布屏障，拒绝非法旧命令时通过该类自有 `abort()` 清理；没有全局 `gbBridgeRunning=false` 的误杀。早期 CI 发现原跨进程夹具提取了 `util_bridgecommand.h` 类体却漏掉其新顶层 Reset barrier include；`prepare_m105_original_reply_process_fixture.py` 现逐字节确认复制自已锁定的原 `ipc_full/m105_original_reset_source_barrier.h`，并恢复同一头文件，真实 Client32/Host64 编译门禁 #49088594562 SUCCESS。

Host 原始 UploadPool **不再全靠外部 bool**：`prepare_pscs_m105_original_upload_transport.py` 现在增加 `m105NoOutstandingOriginalLoans()`，在真实共享 `Lease` 数组读原子状态；状态 `1=producer` 或 `2=published/borrowed` 均视为未归还，`0=free` 与 `3=reader-released` 才允许“贷款快照无在途”。`MessageQueue::m105AllOriginalLoansReturnedAtResetHead()` 限定 Host 正在消费自己的 **0xfffc 当前原 FIFO 头**（且不存在当前 external borrow）；游戏 Host case 使用真实队列实例读取并记录 `loans_returned=0/1`。

**这仍是快照而非安全 Reset 授权。** 原 Client Writer 必须被真实 fence 阻止后续所有原 Native/Direct/Typed 出版，才可将 Host `authenticatedClientPublicationStopped` 置为真；目前 Host case 仍明确传入 `false` 并 **始终返回原同 UID `S_FALSE`**。不得将一次 SharedPool 读数或客户端自报停止当成 Host 的 epoch 权限，不得偷换为成功的 `Reset`。新的原 x86/x64/MSVC 与 DXVK261 同源 CI 编译完成前，不标注该快照为实际 Host 运行通过。

## 已落地的原 FIFO 正向头归属与 S3 HostLoanFence 整合（2026-12-13）

[原 x86 Client32 → x64 Host64 真实 C53 FIFO CI #49090005489 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49090005489) 在初始零队列 / Native→M100 两种原共享流均通过 `0xfffc`：
- x86 取得原 Writer mutex，对原本可入队的 Client Writer Seal，只允许一次 72B Reset Offer 的原 UID + 帧内 ordinal。
- x64 在**同一原 FIFO 最后实际拥有的 `0xfffc` 控制头**，确认旧原 UploadPool Lease(共享 1/2 不允许)、reader-local `m_refs`、`m_pins`、读缓冲消费完成、最后发布的 FIFO frontier 一致。测试使用真实 Channel 和原池，未替换成测试队列。此前 S3 对 `0xfffc` 仅负向覆盖；M 本轮补齐正向。
- 由于该跨进程测试**没有安装实际 S3 COM 会话**，x64 必须以同 UID `S_FALSE` 应答，Client 不解除已封闭 Writer；绝不声称这是成功 Reset。

审计再次找到 C53 **第四条**绕开 `Command` 的直接发布入口 `submitNativeScalar`：它绕开普通 Constructor、M101 Typed、M105 Direct，持有同一个原 Writer mutex 后直接递增原 UID/发行原 Native；现 `prepare_m105_original_client_resource_callsites.py` 也在该调用的原 mutex 获取之后、原 `pbCmdInProgress` 和 UID 发放之前拒绝已封闭状态。原实 x86/Host fixture 新增负面证据：Reset 收到 Host `S_FALSE` 后 Native shortcut 发包失败，原 UID 未推进（未把被拒命令变成新的合法 Native）。**此第四路径最新原始 x86/x64/MSVC CI 正在进行，不在完成前称为终态绿色。**

原 S3 [PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67) 已通过测试的 `HostLoanFence` 被实质性导入 M：
- 每个真实 Host `OriginalHostCreateDeviceOwner` 随 S3 会话保活一个基于准确 `DeviceKey` 的原子 LoanFence；`0xfffe` Host 实际读取必须先赢取 Ticket **再**访问 `session_->ready()`／S3 对象及 `active()`／Endpoint，防止与 Reset detach 竞争。真正原 Host 只保留一个 Reader 所有者；此 Ticket 不能让未受保护的外部线程合法访问 raw Endpoint。
- 只有原 `m105ReadOriginalDirect` 成功走完 `m105FinishOriginal→finishRead` 返回原池信用，Ticket 才算归还，MUP1 `Accepted` 不算 GPU 完成或真正 Credit。
- 在严格 Host 原 Head + Client Stop + Pool 全量旧贷款证明齐备后，原 Owner 的一次性最终退役先 `closeToNewBorrows`，再用 `tryOneFinalDrain` 验证无旧 Ticket、并调用真实 S3/ledger 退役。COM 忙、异常旧信用或模糊借用不会重新开放队列或二次退役。
- 源码门禁也要求真正 Host V2 队列 `0xfffe` 分派使用带 Ticket 的 **同一个 Owner**，而不是只拷贝/独测 HostLoanFence 头文件。来源：S3 原交付 `m102_m105_original_host_loan_fence.h`；M 当前编译与源接线工作已提交，正在原始 x86/x64 + 官方261 完整 CI 核查。
- M 的独立原 C++ LoanFence 并发/Busy/Poison/单次退役门禁 [#49090653112 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49090653112)。

**未突破的授权边界：** 以上仍未在游戏中对旧 Source STOP 给出 Host 可独立核验的最终真实 session/UID 认证，也未运行真实 Reset/ResetEx 调用，Host 原 `0xfffc` switch 保持 `authenticatedClientPublicationStopped=false`，即使 Host 原池归还也只能拒绝 Reset。还有需独立调查的 Reset 之前 Client Swapchain Present 约 9.7 秒断层和用户实际显示静止。Host Present S_OK 与 S1 本地 Native 的动态 backbuffer 均不等于游戏真正画面恢复。

## 已通过的否定门禁

`test_m105_reset_receipt_quiescence.cpp`: live VB/IB token、pending Retire、跨 epoch 回执均不得清空 Client 源表。新的 `test_m105_reset_drain_protocol.cpp`: 无原 writer fence、资源未清、无原队列 head、Host 未证明 S3 退役、错 UID/nonce/challenge、旧 ACK 重播、超大或跳跃 epoch 均拒绝。

此外原 Win x64 Host 会话编译测试拒绝仅凭三个伪造的 `true` 布尔值将未安装 S3 视为已退役。原 Host S3 链路 native test 拒绝未安装 Owner 的 Reset ACK。

以上测试通过仅代表**离线边界正确性**，不是游戏 Reset 成功，也不是画面正常或 FPS 提升。

## 下一步必须完成的真实游戏接线

1. **S2 / M Client Writer**：Source Seal、Command 构造器、Direct/Typed/Native PSCS、迟到回执拦截和同 UID Reset ACK 客户端函数均已注入实验源码；实际 Reset/ResetEx 两个调用点现已接入请求。新源码仍须通过同源 x86 编译验证。原 Source Stop 证明不能由客户端负载中的布尔字段伪造。
2. **M / S2 Host ordered reader**：`0xfffc` 已接到原 Host switch，且与 `0xfffd` CreateDevice 共用 `originalGameOwner<DeviceBridge>()`。当前 `0xfffc` **固定拒绝未被真实证明的排空请求**（原 Client Writer stop 和 Host UploadPool loan drain 两个参数为 `false`，返回同 UID `S_FALSE`）；下一步必须以实际队列和 source-stop 证明替换，且原 Client 对 `S_FALSE` 必须终止，不得落到旧 Reset。
3. **S3 / Host epoch**：证明真实 Host ledger 无已登记 live resource、VerifiedRegistry 无未完结 COM Pin/Release callback，严格完成 old epoch retirement；任何 BUSY 均拒绝，而非把 D3DERR_DEVICELOST 改写成 S_OK。
4. **M / Client Reset**：原队列请求/ACK 及同锁先 disarm 后开闸已接到实验版 Reset/ResetEx 调用点；Host 真实 Loan/S3 gate 未放行，因而仍失败并保持封闭。只有真实 UID 相关的 `Bridge_Response` + 精确 72B ACK 才可继续旧 D3D9 Reset；初期先返回传统渲染，不自动重启 MUP1。
5. **S1 / S4 实际画面**：在菜单连续帧变化和后续一次 Reset 成功被确认为真实的动态画面之前，不重新开启 Mode1/2，不开展 FPS/P99/M106。

## 验收与发布限制

- 稳定 `v1.3.8`、`M100` 公共 ABI、旧队列和 `Client.m105OriginalGameSession=False` 默认行为不变。
- 源/Host/official DXVK261 真实编译与图形单测必须同源全绿；当前新 Reset wire **没有**接入游戏运行态，因此不应交付玩家做新 Reset 实机。
- 任何失败路径在未发布 Reset ACK 前都要封闭，不能默认转成传统 Reset；已经发行 Reset ACK 后，也不能再凭 Timeout 重试同一个 UID 和 COM Reset。

## S4 ACK → 后端 Reset 的 Writer 竞态修复（M 增量）

S4 #25 已源锁证明：之前原 `completeAfterVerifiedAck` 会在后台 Reset 执行前解封 Writer。M 引入 `BackendResetOnly` 和 `BackendResetPublished`：旧 0xfffc ACK 只允许同原设备、下一个精确 UID 的一次真正 Reset/ResetEx；Typed、Direct、Native 快速发布仍被封闭。强制原 UID 相关的后端 Reset 返回 S_OK、Writer 同锁认证真实 next UID 后才开放传统路径；失败、错设备、重发立即永久封闭。Client 调用点移到真实 LDB `releaseInternalObjects()` / `(false)` 之后，紧贴原 Reset 后端发送，避免入口前旧资源未排空。当前 Host 仍拒绝未证实 Source Stop，不能声称已修复游戏冻屏，性能测量暂停。

## S3 Host 严格退役 finalizer 分类导入（M 增量）

复用 S3 #67 已独立验证的 `HostLoanFence::tryOneFinalDrainClassified`。原布尔 `detachAfterRealDrain=false` 不能区分无副作用 Busy 与 S3 已改变 epoch、Host 尚未 detach 的部分不可逆错误。M 的同一个原 Host Owner 现在在副作用前检查真实 `canDetachAfterOriginalQueueDrained`，该门禁失败才返回 `BusyBeforeMutation`；进入实际 S3+Host 退役后如果失败，则标为 `UnknownOrPartiallyCommitted`，原队列保持关闭并 Poison，不再重试可能被部分执行的 Reset；成功才返回 Completed。复用 S3 Win/Linux COM 并发验证，不自称已在游戏中完成 Reset。

同时按上一轮失败 [CI #49096018958](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096018958) 更新旧源码断言 `m105AdmitOriginalCommandUnderWriterLock(command)` → `(command,m_handle)`；原实际 Hook 早已使用 `m_handle`，该失败属于验收字符串陈旧，而非编译器错误。

## 下一主线 P0：原 FIFO Source STOP witness 与存活资源问题（2026-12-13）

此项区分两个**独立必要条件**，不能因为其中一个 native gate 绿色而跳过另一个，也不能仅把 0xfffc 包里的自报字段当作 Host 授权：

1. **停发与原 FIFO 排空**：真正的原 x86 Writer 在同一 mutex 下先停止所有出版（Command ctor、M101 Typed、M105 Direct、C53 submitNativeScalar），再发行唯一 0xfffc 最终控制头。Host 只能在同一已有 original FIFO reader 真实拥有该头时，结合匹配源设备/session/Host opaque ID、UID、source ordinal、真实 producer published / reader head frontier、整池 Lease.state / reader m_refs / m_pins 与信用归还，判断它是同一设备和同一流的最后旧代操作。单独的 m105LoansReturned 快照和客户端提供的 writerSealed bool 都不够；没有新跨进程授权事实之前，保持 authenticatedClientPublicationStopped=false。**需要额外验证：Open 状态下非授权的 0xfffc/快速 Native 不能伪造合法 Stop，Host 不能只凭一个可由任意调用构造的 Opcode 推导内部 seal 状态。** 禁止改全局稳定 ABI 或新增队列。
2. **有生命期的资源归属**：原 Receipts::quiescent() 要求所有 active/retiring token 为 0；Host OriginalHostSession::canDetachAfterOriginalQueueDrained 要求 Ledger 空；S3 resetAfterRetirement 要求 liveSlots==0。这意味着**即使已经证明 Source STOP，只要 Reset 时还有任何已登记的 VB/IB/Texture，就会被这三层正确拒绝**。Mode0 仍进行 Create + 原 64B token 注册，不能因为 Typed Draw 为零就认为资源表为空。现有私人实机日志没有可靠的 live token 数量，故不是已经证明菜单存在特定存活资源。先收集 bounded/source-locked 的资源计数，必要时由 S2/S3 研究有序迁移回 legacy 的注册引用降级；必须保留游戏真正 D3D9 COM 对象的合法生命周期（特别区分 D3DPOOL_MANAGED 与 DEFAULT），不得仅通过客户端清表或 Host 跳过 Ledger/COM Pin 安全门禁。

**最小设计终验：** 同一真实 original FIFO 正向 SourceSeal→唯一 0xfffc→Host 自有读头→Pool/COM/Resource Authority 可证明一致→受控 72B UID ACK→BackendResetOnly→唯一同源 Reset/ResetEx→真实后端 UID/S_OK→旧路恢复。分列资源表本就为空的简单路径、仍存活但合法跨 Reset 的资源路径、普通失败/COM Busy/部分不可逆退役及所有重放/伪造负例。没有这两道独立门禁全绿，不生成新的玩家实机包，不请求 Mode0 重复测试；Display 的 9.7 秒 pre-Reset 间隔另案独立。

**CI 复用：** 上一版 [#49091762586](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49091762586) 已完整成功；本轮 source-only [#49096196982](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096196982) 成功。官方261/真实 Win x86/x64 的本轮 [#49096197003](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096197003) 和独立 Host [#49096196988](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096196988) 最终状态以 Actions 为准。S4 的 ACK→backend Reset 回归和 S3 的 classified Host retire 已由 M 导入，其他新路径必须只验证新增差分，不重复独立成功成果。

## 0xfffc 唯一发行者门禁（M 增量）

此前真实 Writer 的普通 Open 状态允许任意 opcode，包括保留 0xfffc；已 Sealed 状态下检查原 UID，却尚未验证 Constructor 的真实原设备 Handle。当前严格规则为：Open 收到裸 0xfffc 直接 Poison；只有 Sealed、已取得同原 Writer 锁、Command 实际 device handle 与 sourceDevice_ 完全一致、实际原 next UID 与 seal 保存值相同，才允许发布唯一控制头；错误设备/UID/重复命令直接拒绝。还在 Seal 阶段拒绝 nextUID 达到 UINT32_MAX-1，以便保留后续原后端 Reset 的一个合法 UID。原 Client Writer constructor 已真实传入 m_handle，本轮未新增队列/命令序列。真正 Host 仍须独立认证原生产端停发、Pool 与 COM/ledger 排空；本门禁只是**必要但不充分**的 Source 可信控制前提，不解锁 Host 0xfffc 的 false 认证开关。

## M 实验版原 Producer cacheline 停发见证（read-only，暂不解锁 Reset）

利用原 IPC v2 Shared::ProducerState 64 字节缓存行中原有未使用 padding，在 **仅 M105 EXPERIMENTAL_QUEUE_HOOK** 生效的 Native+C53 源 staging 中加入原生产者物理见证字段；不新增 Mapping / FIFO / UID / 上传池，不改 Shared 总大小 384B、ProducerState 64B 及既有公开 M100 Wire。x86 Client 只在真正的 `0xfffc` Command 持有相同的 DeviceBridge Writer mutex、Source state OfferPublished、源设备/UID/ordinal 完全一致时写入 UID、设备、挑战、session、epoch 和预期结束块 frontier；通过 Release 最后置位，随后原 Command 析构按同 FIFO 发布。x64 Host 必须拥有当前最后的原 `0xfffc` 读头、验证原 published frontier，并以 Acquire 读取跨进程见证，逐字段比对实际 Offer。错误 source/challenge/UID/frontier 或无见证拒绝。

**安全状态仍然 fail closed：** Host 当前仍有显式 `m105ResetPositiveGateEnabled=false`，只记录 read-only `stop_observed` 与原 Pool credit 证据，暂时不会向原 Host Owner 交正向 SourceStop true；没有完整实际 cross-process 控制验证 + 仍生存 VB/IB/Tex 的安全资源迁移前，不发送真实 S_OK ResetDrain ACK，不提供游戏测试包。原本 #49096197003 的完整 Client/Host/DXVK261 已终态成功，本次新变更需看本 SHA 新 CI。见证字段来自被验证的 Source 代码和共享缓存行，不是从客户端不可信 Offer 布尔值复用。

## S2 + S3 存活资源 Reset 方案：实际原源码 API 导入，默认关闭（M）

导入已各自完成原生 CI 的 S2 Source `Receipts` 冻结接口 (`freezeForHostEpochRevocation`, `acknowledgeHostEpochRevocation`, `finishAfterBackendReset`) 和 S3 Host 真实 `Ledger::revokeLiveForAuthenticatedReset`，保持原版本源码字节锁。前者可保存 live VB/IB/Tex 原 token 但禁止进一步 Lookup/Create/Retire；后者只经真实 VerifiedRegistry `onRetire` 撤销额外 Host COM 强引用、不释放游戏自己的引用，也不伪造每个资源的 Destroy UID。任意迟到回复、pending retire、COM pin 或部分撤销均 fail closed。两组新 API **此提交仅被复制到真实 Native+C53 Client/Host build，不被 Reset/ResetEx 或 Host 0xfffc 正向调用**：旧 `source.receipts.quiescent`、Host Ledger quiescent 和 `m105ResetPositiveGateEnabled=false` 仍按原逻辑拒绝。针对新版来源只新增源文件存在/未误接线门禁；S2 原 CI #49097743337 和 S3 #49098111324 已终态成功，不重复跑其相同 native fixtures。接下来 M 接入全套同代顺序：真实四 Writer Stop→read-only Head/Loan/COM→Source Freeze→Host ordered revoke→原 UID 72B ACK→BackendResetOnly→真正后端 Reset/ResetEx S_OK→Source 关闭旧 token 并 legacy fallback。不得提前启用游戏玩家包。

## M：原 Host 存活注册引用一次性撤销接入（保持默认 OFF）

在原 Native+C53 `OriginalHostSession` 中加入 `canRevokeHostRegistrationsAtOriginalReset` 和 `revokeOriginalHostRegistrations`，真实指向 S3 已通过 Windows/Linux CI 的 `Ledger::revokeLiveForAuthenticatedReset`，只退掉 x64 VerifiedRegistry 在注册时额外取得的 COM AddRef，不触碰游戏原持有的 COM 引用，不发虚构 Destroy UID。`OriginalD3D9S3Device::canBeginOriginalHostEpochRevocation` 先检查真实 Host device、S3 Binding 与 outstandingPins==0。M Host Owner 一次性 `HostLoanFence::tryOneFinalDrainClassified` 在原头、会话、原 UploadPool 都合法后，先做 **只读 preflight**；再调用 S3 live revoke；只要撤销已开始而随后 S3 `resetAfterRetirement`/ingress detach 失败，返回 `UnknownOrPartiallyCommitted`，旧代保持 Poision、绝不重试。没有生存资源时保持 `NoLiveResources` 旧路径。游戏 `0xfffc` switch 的正向总门禁仍被显式 `m105ResetPositiveGateEnabled=false` 禁用，不会给玩家发 S_OK/Backend Reset，也不解锁 M106。源码 SHA 全部受 pinned preparer 检查。另增加原 Host uninstalled、实际 S3 无设备和有 Pin 的负例，复用 S3 自己已通过的 live 资源测试而不重跑重复独立 fixture。

## M Client Source Freeze→HostEpochRevoked→BackendResetOnly 真实接线（默认拒绝）

原真实 x86 DeviceBridge Writer 互斥锁在 M `m105SealOriginalWriterForReset` 中首先完成旧 FIFO pending flush；对仍存活但无 Retire tombstone 的 S2 VB/IB/Tex 资源，立即在**同一锁内**调用 `freezeForHostEpochRevocation`，并在释放锁前封闭全部原四 Writer 入口。只有成功 frozen 或空资源的原 Session 可以发唯一物理 0xfffc，固定的 72B Wire 不变。原 Host 正向总门禁继续 **false**：新代码仅确保未来 Host 完成 S3 撤销后，真正同 UID S_OK 的 Client ACK 会调用 `originalResetHostEpochRevokedAfterAck`，保持 live Token `HostRevoked` 隔离；Writer 进入 `BackendResetOnly`，任何 Native/Typed/Direct 的额外旧命令非法。实际后端 Reset/ResetEx 的同原 UID S_OK 首先执行只读 `canCompleteAfterVerifiedBackendReset`，然后**同 Writer mutex** 调用 `originalBackendResetFinishSource` 销毁旧代 Token 表，清除原共享 Producer STOP，最后才把 Writer 状态恢复 Open。任一失败 Poison 且禁止后端重复 Reset。原资源为空分支仍按原逻辑在 Host ACK 后 disarm。集成这些 API 不能替代 Host 实际 POSITIVE source-stop 与资源退役认证；保持 M105 trial default OFF、禁止 M106/游戏测试。

## 2026-12-13 M 导入 S2 Frozen-empty guard + 双次原队列见证

复用 S2 #96 新 source blob `0fbd65f81b7e232296d50e72c8cba4e3dc41f52d`，其中 `Receipts::quiescent()` 除了检查 active/retiring，必须要求 `ResetPhase::Normal`。M 原导入版 `f4d06b...` 没有检查 frozen phase，可能将 zero-active 已冻结源错误地当可在 Host ACK 阶段直接 disarm。补 M 新跨阶段联合回归：空源 Normal→Frozen→HostRevoked 时 quiescent 必须 false，只有真实 backend Reset S_OK 后重新打开新 epoch。

原 Native+C53 `MessageQueue` 增加 `m105OriginalResetStopAndLoansStable`：同一个 Host reader、同一个实际 0xfffc head，读取真实映射的原 Producer 缓存行 STOP 与最后 published frontier，扫描真实 UploadPool 的 reader ref/lease/active pin 及最终 block，再重读同 source UID / device / ordinal / session / epoch / challenge 与 producer frontier。新测试在真正 Client32→Host64 原 FIFO 两种顺序执行此双检查和错 UID 负例；不复用 mock STOP 作为授权，不新增第二个 peek、队列、UID、M100 wire，也不修改 stable。Host 正向 0xfffc gate 依旧 false；此检查不是实际游戏 Reset 权限或屏幕动态像素证明。

## M 源码级接受 S1 Host Presenter / SwapChain 归属审查（2026-12-13）

本次严格按 S1 [PR #100](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/100) 已实现完整 Windows Client32+Host64 source build [#49102408819 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49102408819) 的**精确已验证提交 `ea265d3ded5745378c6f50e5a304ed811009dd1a`**导入 4 个纯附加文件（2 Host headers + 1 staging script + 1 test）。当前 S1 分支可能继续增加 tag/日志，M 不自动采入未经当前 CI 验证的变更。与 M Owner / Reset / S3 的所有现有跟踪文件完全不冲突，不更改稳定版、原 FIFO、M100 数据或默认编译参数，也不新建游戏玩家包。

独立 Win/Linux 轻量 CI 只断言 S1 的 post-M source staging 在**当前 M Owner** 的源码中唯一可定位，且拒绝 M 原 Owner/Host Present source drift、重复/missing backend Present、非 Host 设备来源；诊断默认编译开关 `LDB_M105_P0_OWNER_PRESENT_AUDIT=0`，不会改变旧 M 正向 Reset=false。**本提交仅导入 S1 文件并确认它们可以在源码准备后阶段应用，不声称已将附加 Stage 运行到当前 M 游戏编译，也不宣称有任何用户游戏 Present/动态像素。** 等当前 M 真正物理 STOP/Pool/Host CI 完成后，下一阶段在 `prepare_m105_original_create_device_runtime.py` 之后执行此 Staging，与最新 M 客户端/宿主完整构建统一验证，避免重复跑独立 S1 fixture。

## M105 真原 C53 双进程同一轮闭环负例（新独立实验）

之前 M 的原 x86 Client32→x64 Host 物理 STOP、72B Reset/S_FALSE、S2 活资源冻结和 Host pool 各自独立验证，但尚未在**同一次**带真实三类活 Token 的 C53 原 Writer/FIFO 会话中合并验证。本轮新增专用、不触发 DXVK261 重建的 `m105_original_reply_reset_fenced_x86_x64_queue.h`、复用原提取机的 fixture preparer、以及 2 模式 Windows native source CI。Client 在真 Writer mutex 持有时冻结 VB/IB/Tex 三类 Token，同原 UID 0xfffc 带真实 Producer 缓存行 STOP release/acquire；Host 真读头按 72B 身份、完整原 Pool、读前后 STOP/producer frontier，拒绝错 UID；没有 DXVK261/S3 真实已安装会话，因此**必须**返回同 UID `S_FALSE`，Client 不清旧 Token、不重新开放 Native/Typed/Direct。这**不是** Host/Backend Reset 正向成功，更不是可见屏幕动态像素；它只补齐原真实跨进程链上的一个此前独立证据未覆盖的组合负例。由于改动只在新增实验文件，不触发已有已绿的 M 游戏/Host 官方 DXVK261 workflow。

## M S3 真实 Host COM pre-drop 预检查（2026-12-13）

S3 [PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67) [最新真实 M Host64 独立 CI #49167963753 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49167963753) 新增只读 `Registry::preflightHostEpochRevocation` / `VerifiedDeviceRegistry::preflightOriginalHostRevocation`，读取 private `pendingDrops`、active operations、旧 epoch 和 Reset 状态。M 实现以前只检查 `binding_.quiescent()` / `counters.outstandingPins==0`，有 COM Release 回调已计数消失而尚未返回的潜在窗口。此轮导入 S3 三个**实际 Registry** 头/CPP 的指定 blob `29bf2853...`, `b28e6c04...`, `2f6fd0c...`，将真 `OriginalD3D9S3Device::canBeginOriginalHostEpochRevocation` 直接连到新的 private preflight。之前合法 DeviceLost 状态下仍可 Reset-recover，真实晚到 callback 必须拒绝直至完成；S3 最终 `resetAfterRetirement` 仍重复强校验。真实 Host 的一次性 `HostLoanFence`/S3 revoke 只在所有只读 preflight OK 后调用，不变 M100、v1.3.8、原队列或默认 false 的 game 正向 0xfffc Reset gate。

M 的 `prepare_m105_original_s3_verified_host.py` 和 `scripts/s1_m105_host261_source_lock.py` 跟踪本次 S3 source SHA，`tests/test_m105_original_host_real_s3_link.cpp` 增加可链接的原 Win64 D3D9 COM 与 S3 registry preflight 断言。S3 的专门 pending-release 多线程回归已经独立 Win/Linux 通过，M 不复制其夹具：当前任务是确保真正的 M Host/DXVK261 源仍能完整构建。

## M Host64 正向子系统测试（real DXVK261 + S3 live VB COM）

在已经存在的 official261 S1 native Vulkan Raster Fixture 中追加一次 **real OriginalHostCreateDeviceOwner + original Host S3 VerifiedRegistry + official DXVK261 Device9** 的内部 Host 退役测试。不额外启动另一个 renderer。使用真实 VB9 COM 对象、原 Create 56B Offer、S3 原 32B Resource Hint、64B 回执发布回调与 72B Reset ACK 验证，在 Test-supplied Source STOP / old UploadPool 已回收的输入条件下，真实 HostLoanFence 一次性调用 Ledger 活资源 COM AddRef 退役、VerifiedRegistry strict Reset、原 Endpoint detach，验证旧 VB9 的游戏持有 COM 引用仍可 GetDesc，以及错 UID / 未证明 STOP / Pool 未清空必定提前拒绝。

**关键范围界限**：这一用例 Host 的 sourceStop/Pool 两布尔由本地测试传入，绝非实际物理 Client32 STOP/Pool 的原队列证明；也没有真正执行原 Host/DXVK `IDirect3DDevice9::Reset` 或看到动态用户屏幕。因此不得据此打开原游戏 `m105ResetPositiveGateEnabled=false`，不得宣称正向 E2E 已完成。前一实物双进程负例测试仍只证明同 UID S_FALSE。此新的单实例 official261 fixture 是验证 Host 正向 S3 COM 子系统本身，而非提供新的玩家包。

## S1 Presenter 同会话/窗口/SwapChain 比较标记同步

由之前静态源锁 `ea265d3` 升级至已通过 S1 [CI #49168514566 Win64 actual original C53 Host](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49168514566) 的精确 `ea2fd355b1ccaf86366c085c210e519380883fe2`。仅更新 S1 四个附加文件，不改 M 原 Host Owner / Reset / Client / S3 源。原 Host Presenter 记录 source-locked 同后端处理位置的 `session_tag`, `stream`, `epoch`, `swapchain_tag`, `window_tag` 与 `phase=BEFORE_PRESENT_ON_BACKEND`，其中 opaque comparison tag 不是原始指针、只可同一会话/同一宿主进程内比较，全部来源不可信时 fail closed 记 0。可用于 S4 对比 Device 与 Swapchain Host Present 是否指向同一真实 session/window/chain，但不代表显示器像素变动，也不解决约 9.7s 原 Client Present 间隔。只运行匹配 M 原真实 Host64 的 S1 可选诊断 CI，仍不默认安装/启用玩家游戏。

## 导入 S4 同包 Reset/可见画面证据准入器

M 主线从独立 S4 PR #25 固定来源导入 `scripts/s4_m105_reset_display_evidence_join.py` 和 `tests/test_s4_m105_reset_display_evidence_join.py`，该源独立 Win/Linux [#49101877787 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49101877787)。它在以后 M 的一次性真实实机包中将原 Client x86 / Host x64 / 真实 DXVK261 模块的三个 SHA256、同会话 UID/Host Device9、原 Reset 物理 STOP/Pool/S3 COM 最终退役、后端 Reset UID+S_OK 和真正用户显示像素变动进行谨慎汇总。缺失实际显示器采集、同原会话窗口/SwapChain 归属、或 COM `pendingDrops` 尚未归零，全部 fail closed；用户过去「主菜单图像冻结、声音正常」属于可见冻结，不能以 Host Present 返回 600 次或游戏内部 GPU framebuffer 变化替代。新 CI 只测试证据审查器，绝不凭源代码编译/自报 JSON 授权用户游戏正向 Reset、FPS/P99 或 M106。不给游戏新引入线程/窗口捕捉/默认诊断。

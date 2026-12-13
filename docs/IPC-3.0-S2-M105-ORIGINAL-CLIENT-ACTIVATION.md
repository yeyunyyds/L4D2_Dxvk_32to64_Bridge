# S2 M105 · 原游戏 Client MUP1 启用与 Create/Destroy 原回复保序门禁

**2026-12-13 中枢 03:21Z 新调度**：暂停 MUP2 #77，全部优先支持 M 的 [#76 原游戏会话 + 首帧](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76)。本分支是 **M #76 当前源的隔离子分支、Draft、默认 OFF**，不修改 M 的原游戏 CreateDevice 入口；不声明可安装游戏，也不修改 M100/MUP1/稳定版。

## 已有且不可重复实现的 M 原始代码

S2 沿用精确原始 **M 代码**，未重新造 Source 资源表或 64B ABI：

- `m105_source_resource_receipts.h` Git blob **`947dbe9c2d367c9e7f118041bb539cb690033b77`**：原 x86 source ID→Host slot/gen/kind/epoch，`confirmedCreate/beginRetire/confirmedRetire`。
- `m105_original_lifecycle_reply_wire.h` Git blob **`70a24703efb3869cff1bed98ca2b144d2f7b0887`**：原 `Bridge_Response` UID 对应 HRESULT + 64B ResourceToken envelope，x86 Source `applyAuthenticated`。
- `m105_original_client_resource_callsites.h` Git blob **`306499d8fc0faf19ad0b20f6a08b621248964395`**：M 源真实 CreateTexture/VB/IB、Destroy、Reset 和单条 MUP1 Draw 的原代码注入；`Runtime::arm` 目前需要 M 的真实会话握手才调用。
- `m105_original_control_uid_witness.h` Git blob **`f76f9c05d5796f563bb024cdc00f0a2d9c09106c`**，以及 `m105_integration_seam.h` **`9ba7a3bfeb250bb41ff19029e310351bd47e0aad`**。
- 原 M100 canonical header SHA256 **`1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`**，304B original binary digest **`fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`**。

这些源由 CI 本地锁定；若 M 改动相应 ABI，S2 必须明确重新审核/更新锁，不能默默使用过时兼容假设。

## 新 S2 交付：`m105_s2_original_client_activation_gate.h`

这是由 M **原 Client DeviceBridge writer mutex** 拥有的 Client 端门禁，供 M 导入；本研究分支不修改原游戏 CreateDevice/Reply RPC，也不覆盖 M 的 `Runtime`，M 是唯一会话集成人。

**1. 首次 Arm，必须满足的同时条件：**

- x86 当前 `TrustedIdentity` 与 Host `DeviceKey` 是同一 sessionNonce / streamId / epoch，且原 x86 device wrapper/sourceDeviceIdentity 是确切的旧设备；**Host device ID 是 Host 侧身份，并非跨进程 C++ 指针**。另一个原 x86 device 继续旧路，不追加 32B hint，不误读 64B。
- 三端 M100 v1 negotiated capability **精确为 7**、fingerprint **`0x1126135a2ab931b0`**，且 Host 已经把**同一官方 DXVK2.6.1 module**的 Public UID-V2 设备、原 S3 Host Registry/Ledger、原 `Bridge_Response` 发送和读取通道绑定完成。
- 从**原队列中真实匹配握手请求 UID 的 `Bridge_Response`** 返回且已完全读完/释放该 reply；原 FIFO 当前为无未完成 Native/Typed work 的受控 barrier；握手自己消耗的原 UID 必须小于原 Client 即将发行的新 UID。
- 原 Client 在**同一个原 `DeviceBridge` writer mutex** 临界区读取 `s_cmdUID` 与 `s_cmdCounter` 的独立 NEXT 值，并核对 Host 在原同步屏障握手后确认的同样两个值。**LDB Present 调用 `reset_counter()`，所以 ordinal 可以在下一帧重新从0开始，UID 仍独立严格单调。** 不允许以 `UID-1` 或 `ordinal=UID` 猜测。
- 以上全部通过后才调用已存在的 `ldb_m105_client_lifecycle::arm(identity,true)`（它初始化真正的 M Source Receipts）。未确认、延迟确认、错设备、错能力、错 epoch、旧 reply、锁不符，一律保持 unarmed/legacy，不取得第二 Pool/UID，也不假装 Host ready。

**2. 每条原 Create/Destroy 的回复顺序：**

- `noteOriginalCommand` 接受**已有原 `Command`** 实际 UID 和原局部 ordinal，逐条记录当前资源 ID/Kind/Create或Retire，来源必须是 armed 同一个 x86 device。首条命令若恰为握手后的 NEXT UID，则 ordinal 必须等于独立 nextOrdinal；后续可有 UID gaps 和 Present ordinal0。拒绝 UID 重号与越过已认证握手 UID 的回放。
- Create 之后 ResourceToken 必须保持在 M `Receipts` **不可见**，直到真正的旧 `waitForCommand(Bridge_Response,expectedUID)` 取得 HRESULT 成功 + 完整 size-prefixed64B 且旧回复已认证；用 M 原 `Wire::decode` + `applyAuthenticated` 精确核对 UID/ordinal/sourceId/kind/session/epoch，才允许第一个 Typed Set/Draw 在之后看到此 token。没有 token 的旧失败 HRESULT 是合法的 Create 失败，应进入原 CreateTexture 的 `completeCreation` 清理/VB/IB 原失败处理，不发明 token。
- Destroy 必须**先由 M `Receipts::beginRetire` fence 掉旧 token**，再在同一原控制队列中发行旧 Destroy；只有 Host S3 retire 成功并经 UID/ordinal 与**完全同一原 token**的旧回复匹配才 `confirmedRetire`。不可在 old Pin 仍活跃时复用 Source ID，不能把单个失败 ACK 解释为安全。
- 回复若迟到、错 UID、错 ordinal、错 Kind、错源 ID、旧 session/epoch、未从原 RPC 认证、重复发放，直接**Poison** 本次已启用的 epoch，禁止可能重复的 Draw/Destroy 重放；不拿普通旧 HRESULT 当 ResourceToken 授权。原 Host 没有第二 ACK 回合，切勿让单线程 Host 阻塞等待 Client ACK 造成死锁。

**3. Reset/退出及失联：**

- 在原 writer mutex 下 `stopPublication()` 先禁止新 Typed；存在原 Create/Destroy Pending 时拒绝普通 quiesce。超时/未知回复用 `poisonOnUnconfirmedOriginalReply()` fail-closed，不能让当年未证实的 Host COM 注册重叠新 session。
- 只有 M 证明 **Client 已停发布、原 UploadPool 贷款全归还、原 `Bridge_Response` read loans 已释放、S3 Verified Pin 全 Release、Host Ledger 全 retire、原 Host V2 Endpoint 已拆除**，`completeDisarmAfterDrain()` 才清除本 Source token cache 和旧 session scope，随后下一 epoch 仍须新的独立 Host handshake。被 Poison 的 pending control 可以在**确实全部原 Reply credits 已回收**后清掉；不能依靠 `healthy()` 或等待超时假定资源已销毁。
- 第二原设备仅旧路；旧 epoch 的晚回复不能被新 epoch `Wire` 或 Source Receipts 接受。

## M 的接线接口（不修改原入口的交付契约）

将 Gate 实例放在原 `DeviceBridge` 生命周期或 M-owned Client source session 中，而**不是另一个共享全局会话**。在原 CreateDevice 成功、Host `OriginalHostSession + OriginalD3D9S3Device` 证实 ready、原 Reply 身份被认证且旧队列 barrier 建立后，原 mutex 内直接读取原 `s_cmdUID`/`s_cmdCounter`（参考 M `m105SnapshotOriginalNextCursor` 的实现）；由 `OriginalCursor` callback 传入 Gate。`armAfterOriginalHostConfirmation(...,callback)` 中 callback 才调用 M 原 `ldb_m105_client_lifecycle::arm(id,true)`。**不能从持有锁的入口再次调用会获得同一 mutex 的 `m105SnapshotOriginalNextCursor`**，否则死锁。

各 Create/Destroy 原 `Command` 发出时，执行 `noteOriginalCommand`；等待原 `Bridge_Response` 时，用旧 UID 收齐 HRESULT、64B（成功时）后，在同一原锁内调用 `consumeOriginalReply`。集成时应把 M 原 `originalCreateResponse/originalRetireResponse` 调用移入同一个 Gate 控制流程，**不得同时应用两次资源收据**。如不导入这个 Gate，M 现有原路径仍保持其既有行为；本代码不绕过原回复读取与资源锁。

**必须以原 Runtime 为准，而非 S2 Gate 自己的状态**：原 M 的实际单 Draw Hook 查的是 `ldb_m105_client_lifecycle::runtime().enabled/faulted`，不能仅将 S2 Gate 的 phase 改为 `Quiescing/Poisoned` 就认为真正停止了 Typed 发布。现行 S2 API 特别要求：

- `stopPublication(originalLockHeld, fenceActualSource)` 的 `fenceActualSource` 在原锁下停止现存 M Runtime 的 Typed 调用及其同 Device legacy重放；若失败变 `Poisoned`，不可假装成功拆 Host。M 原 `poison()` 可禁止已有 Typed 通路，但 M 仍必须在原 Reset/Exit barrier 阻止旧 Native Draw 插队。
- `poisonOnUnconfirmedOriginalReply(originalLockHeld, poisonActualRuntime)` 同步调用 M 原 `poison()`；不能只在旁边设置一个新布尔门禁，令现有 `originalIndexedDraw` 仍有机会发布。
- **所有已启用的原控制回复异常**也必须调用真实 M Client Runtime `poison()`：`consumeOriginalReply(..., poisonActualMClientRuntime)` 在原 UID/ordinal、设备、资源 Kind、SourceId、old epoch、认证或 Wire 验证失败时，首先把 Gate 置 `Poisoned`，随后同步执行该回调，不能只把自己的布尔标志关掉。重复回复在无 pending 时只返回 `RejectedNoPending`，不修改资源；原 FIFO 客户端需要识别该异常，避免误消费新控制响应。
- `completeDisarmAfterDrain(..., disarmActualMClientRuntime)` 要求在已证明全部旧端资源/reply loans排空后，**调用且成功完成 M 自己的 `disarmAfterQuiescence()`**，然后才清掉 S2 会话；绝不能只清 S2 Receipts 而保持 M 原 Runtime enabled。源码测试把这三个回调写为**显式模拟函数**且检查确实发生，生产由 M 接真入口。
- 真实源码接入时，所有新 `DrawIndexedPrimitive/Set*` 分流首先验证 Gate 与 M Runtime 的**共同有效性**。若没有该总入口门禁，则不应把本模块视为已有生产调用点安全隔离。

本模块和夹具是**可直接链接/包含的 C++17 研究源码**，并没有自动安装任何真实 CreateDevice hook、真实 Host reply channel 或商业游戏里 DXVK 实机图像。Fixture 中宿主 readiness 的布尔值和真实 Reply 认证均是显式模拟输入，M 正式接入时只能由原 FIFO/Device9/Host S3/DXVK 证据生成，不能从配置 `true`。

## 03:21Z 新调度 · M 原源码真实调用点 / Gate 对应表（Source only）

| M 已有的真实 Client 原调用点 | 原始源文件 / 现有接线 | 必须在旧锁 / 旧回复中执行的 S2 Gate 操作 | 不得破坏的原行为 |
|---|---|---|---|
| CreateDevice 会话已在 x64 Host 安装后 | M owns original CreateDevice / Host `OriginalHostSession::installAfterAuthenticatedOriginalHandshake` / `OriginalD3D9S3Device` | **旧握手 UID 回复真的消费完后**，在原 `DeviceBridge` writer mutex 采 `s_cmdUID/s_cmdCounter`，以 `HostConfirmedBarrier` + `OriginalCursor` 调 `armAfterOriginalHostConfirmation`，回调现有 `ldb_m105_client_lifecycle::arm` | 不在配置读取、CreateDevice 返回 HRESULT 或仅有 V2 DLL 导出时提前启用；Host DeviceKey 与 x86 wrapper handle 必须区分 |
| CreateTexture | `src/client/d3d9_device.cpp` · M source-locked `prepare_m105_original_client_resource_callsites.py` | 原 `Command::get_uid/get_counter` 和原 source ID → `noteOriginalCommand(...Create)`；在原 `Bridge_Response` matched UID 的 HRESULT+64B 消费后锁内 `consumeOriginalReply(...,M::poison)` | 保持原 LDB 的 `l4d2_texture::completeCreation` 失败 cleanup / cancel / Release 路径，失败 HRESULT 不要求伪造 Token |
| CreateVertexBuffer / CreateIndexBuffer | 同 `d3d9_device.cpp` 原三种 Create path | 与 CreateTexture 相同，分别按 `Kind::VertexBuffer/IndexBuffer` 严格确认 | VB/IB 原异常、原可选 HRESULT 的 legacy fallback 不改变；仅已 armed 的精确设备追加 witness 32B |
| VertexBuffer / IndexBuffer / Texture Destroy | `src/client/d3d9_vertexbuffer.cpp`、`d3d9_indexbuffer.cpp`、`d3d9_texture.cpp` `onDestroy()` | **先**在原 writer mutex `Receipts::beginRetire` fence，再 `noteOriginalCommand(...Retire,preFencedToken)`；旧 Destroy Reply 匹配 `Retired` Token 后 `consumeOriginalReply(...,M::poison)` | Host S3 `onRetire` 必须早于原 safeDestroy COM Release；不能抢先解除旧代 token tombstone |
| DrawIndexedPrimitive | `d3d9_device.cpp` + M 原 `originalIndexedDraw<DeviceBridge>`（目前只有 MUP1 单条 smoke） | 先验证 **Gate `readyForDevice` 和 M 自己的 Runtime `ready()` 同时为真**，且 Host 接收确已安装后才尝试旧原 Writer `m105SubmitOriginalTyped`；`Poisoned/Quiescing` 禁止再次 Typed 或悄悄 Native 双重 GPU 重放 | M 的 `legacySafeNoPublishOut` 仅证明没有拿 UID/Pool/FIFO 时可安全回退，发布后不确定必须 fail closed |
| Present | `d3d9_device.cpp` 原 Present + `DeviceBridge::Command::reset_counter()` | 无资源 ACK 时不为 Present 启用 MUP1；**原 UID 继续单调，ordinal 随帧从0重置**，新帧下一资源回复按自己的原 `Command` UID/ordinal 逐个匹配 | 不假定整个 session `ordinal` 单调，不设置 `ordinal=UID` |
| Reset / ResetEx / device lost / game exit | `d3d9_device.cpp` 原 Reset/ResetEx、Host original teardown | 原 writer mutex `stopPublication(...,M-real-source-fence)`；原 Client 回复超时 `poisonOnUnconfirmedOriginalReply(...,M::poison)`；Host 原队列/Reply loan/old S3 Pins/ledger/Endpoint **全部真实排空**后才 `completeDisarmAfterDrain(...,M::disarmAfterQuiescence)` | 不能用 `outstandingPins=0,liveSlots=0` 代替 S3 COM `pendingDrops=0` / `reset Status::Ok`；第二设备保持原路径 |

**生产代码仍由 M 单点接线**：该表对应的是 [M #76 已有的源锁脚本](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-m105-s2-mapper-compat-handoff/scripts/prepare_m105_original_client_resource_callsites.py)，**并非声明 S2 已更改这些原调用点**。本 PR 只提供可直接 include 的 Gate、真实 M API 的精确消费协议和 CI 负例。若 M 同时使用旧 `originalCreateResponse/originalRetireResponse` 和 Gate，则应仅 **一个**入口执行 `Receipts::confirmedCreate/confirmedRetire`，绝对不可让两个路径重复 apply。

## Native 验收与待验证项

新 `m105_s2_original_client_activation_fixture.cpp` 是**同一份 M Source Receipts/64B Wire** 的负例矩阵：未 arm 不可见、完整三端能力和 Host same DXVK、旧回复确实消费、原锁/cursor、UID gap 与 Present ordinal0、真实64B编码/解码、延迟确认、错误 HRESULT 无虚构 Token、重复 UID/Reply、原 source retire 立即 fence、错 UID/Kind/SourceId/ordinal、旧 epoch 回复、回绕/多设备、超时 Pending、S3 Pin/Host Ledger/原 reply loan 未排空的 Reset/退出阻断。Native CI 运行 Windows x86/x64 和 Linux GCC，输出 `M105_S2_ORIGINAL_CLIENT_ACTIVATION_PASS`；不生成游戏 DLL。

**未通过生产实机的独立剩余工作**：M 在原 CreateDevice 实际原 session handshake 的 UID-correlated old reply 与设备、同一个 official DXVK2.6.1 COM module、真实 S3 ledger、Source arm、首帧真实 Draw/Set、原旧帧/reset/退出及 P99，均由 M 负责。S2 交付的门禁不替代这些步骤。无 M106 / 玩家测试要求，旧正式版不变。

## S2 PR #82 → PR #81 互操作：只有一处 M Source arm、不可把两个“ready”相加当认证

中枢 03:21Z 下同一 S2 还有独立 [PR #82](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/82)，用原 `OriginalOffer(56B)`、`OriginalAccept(80B)` 和 `OriginalAckGate` 做 Host 原 CreateDevice UID/Challenge 认证；本 [PR #81](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/81) 则从认证后 Client `Runtime::arm`、原 64B 资源 Create/Retire Reply 到 Reset/Stop。**两者不可各自独立判定“现在可 Draw”**：#82 的 `sourceMaySubmitM100` 表示 `ReadyToArm`，不表示 M 现有 Runtime 已真正 arm 或已成功收到 Client token Ack。

新增可包含的 `m105_s2_mup1_prearm_postarm_interop.h` 是**无独立 session 状态、无第二队列的组合门禁**：
- `completeOriginalAckAndArmOnce` 必须在等待成功且**已实际消费的同一条旧 `Bridge_Response`** 上连续调用 #82 `onOriginalReply` → 原锁下 `commitOriginalSourceFrontier` → #81 `armAfterOriginalHostConfirmation`，最终由 #81 callback **只调用一次** M 现有 `Runtime::arm`。不会另建 Runtime 或自动产生 UID。
- 同一个 `OriginalAccept` 同时用于 #82 的 Challenge/UID/HostKey 认证和 #81 的 `HostConfirmedBarrier` 核对。**为何必须同一个对象**：#82 `OriginalAckGate` 私有记录 HostKey，但没有对外导出 Host ID；如果把已经 ready 的 #82 Gate 和**另一个自行传入的 Accept/HostProof**在之后拼接，即使 source sessionNonce 相同也可能指向另一 Host COM Device。本 S2 入口在一条调用内绑定原旧回复与 HostDeviceID，明确拒绝同 Offer+Challenge、不同 Host Device ID。
- `maySubmitActualMup1` 每次原 Draw/Set 都要求 **#82 前 arm 状态 + #81 真 Client 已 arm + M 原 Runtime ready + 同一个 Host Session alive + 原 source device 准确**；#82 单独 `ReadyToArm`、#81 callback 失败、Host 断开、另一个 Device、Reset 关闭后绝不判为可发。M 需要把此单一谓词接到自己现有 `originalIndexedDraw` 和后续 Setter 的原路由决策，任何一方不能绕过。
- `shouldUseUnextendedLegacy` 只在 #82 明确 `Unarmed/HostDeclined` 且 #81 尚未 arm、M 证明没有任一 MUP1 已发布/不确定发号/共享块的情况下放行原 Native fallback。缺失 ACK/等待 ACK、已发布、结果不确定或 host-key 漂移全部禁止重放。
- M 当前 `OriginalAccept` 依然缺 Host 独立 NEXT UID/ordinal 字段，因此该组合入口**必须额外拿到旧原队列中的独立认证 Host Next**；先调用原 source `OriginalCursor`，并在实际 `Runtime::arm` 前再查询一次。该数值绝不能从原 Offer `UID+1`、`ordinal+1` 或 `UID==ordinal` 推算。
- 原回复在多个阶段读出、Host 与 Source 回调可能阻塞，M 仍必须单独保证 **旧真实 DeviceBridge Writer mutex、原 FIFO 和旧 reply ownership** 不死锁、不持锁等待 Host。这里的同步组合代表原 reply **已经消费**后由 M 进入最后的持锁短临界区，**不允许在持锁期间阻塞等待原 Host ACK**。
- 新 Win x86/x64 + Linux CI 通过 `git show` 导入 #82 的真实 `m105_client_original_ack_barrier.h` Git blob `c0ee27acd3a03303a67521e7457a97c710c8811f`，不替换 #82 源码、不偷改另一工作分支。原 Host Offer/Accept 正是 M 的 `m105_original_create_device_protocol.h`，编译与运行完整 PR #82→#81 调用，不只引用两边测试结果。CI 中 Host 真正收到旧 UID 的认证布尔仍明确**模拟**，不证明真实 game CreateDevice。
- 新互操作 fixture 覆盖：未确认旧 Reply 禁止 MUP1/Native 重放、单次实 M Runtime arm callback、pre-arm ready 但 callback 失败不能 Draw、HostDevice swap 同合法 Challenge 拒绝、原 Writer NEXT UID 漂移拒绝、S_FALSE 只有完全未发布时才可 legacy、Host 独立 Next 不符拒绝。仍不修改 M 原游戏 Client/Host CreateDevice 入口、v1.3.8/M90/M99/M100。


**加固：原 Client arm 回调可能部分成功后失败。** PR #82 已经标记 `ReadyToArm` 时，调用真实 M `ldb_m105_client_lifecycle::arm` 可能开始初始化原 `Receipts` 随即因错误/异常返回 false；这不是安全的“没有 side effects”回退。新的 `completeOriginalAckAndArmOnce(...,armActualMRuntime,poisonActualMRuntime)` **强制**在最后实际 Client arm 返回 false 或抛异常时调用 M 真实 `poison()`，阻断现有单条 `originalIndexedDraw` 进入 Typed，同时组合谓词继续判定不可 MUP1；不可把 #82 的 `ReadyToArm` 单独当成成功。其后只能停源发布并完成原 Host Ledger/S3 Pin/原 Reply loans/原 Pool 排空，进入新 epoch 才可重新 arm。CI 新增了“原 Receipts 已 start 但 M arm 回调失败”的故意部分初始化负例。

**已消费原回复的终态判定**：修复一个「早返回而没有 poison」的错 UID 问题。对于 `completeOriginalAckAndArmOnce`，若旧原 `Bridge_Response` **尚未真实取得/消费**，保持 `WaitingOriginalReply` 并由原超时/断连驱动；但若已经消费且 UID 错、Writer mutex 未持有、原 FIFO barrier 未排空，则**直接将 #82 `OriginalAckGate` 标记 `Poisoned`，而不是给晚到的重复回复再一次握手机会**。只有同一条实际旧回复的 UID、Host Accept 和 Host device 同源才能继续。测试增加 wrong consumed UID、missing original mutex 等负例。这些条件仍依赖 M 实际源锁/读队列归属，而不是单元测试布尔值本身。

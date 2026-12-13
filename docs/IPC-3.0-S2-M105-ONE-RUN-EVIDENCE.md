# S2 M105：一次实机统一日志→Client/Host 原会话证据报告（默认 OFF）

**用途**：辅助 M 的下一次**统一** L4D2 原游戏实验，而不是提出另一轮测试任务。原统一包在独立 M #76 上构建；S2 提供独立的 Python 3.11+ 标准库工具，消费**已经收集好的**游戏日志 ZIP/目录，一次输出 JSON，交中枢/S1/S3/S4 复用。**既不修改游戏源、不接入 C53/Hook、不启用实验模式，也不替用户启动游戏**。只从历史日志里做轻量 marker 归纳；可用于现有 M78/统一游戏 ZIP 回传后的后处理。

## 调用

```powershell
py -3 scripts/s2_m105_one_run_evidence.py --input "D:\M105-log-capture.zip" --output "D:\m105-session-evidence.json"
```

或 `--input "D:\Steam\steamapps\common\Left 4 Dead 2\L4D2BridgeLogs"`，也可多次传 `--input` 汇总本次捕获 Client/Host 两侧日志。脚本处理普通文本/UTF-8/UTF-16、ZIP 内的 LOG/TXT/CSV/JSON 和一层嵌套 ZIP，不解压到文件系统、不上传内容。报告只输出匿名 `entry_1_log` 等标签、出现次数和缺失事件，**不输出真实路径、账号、原始日志行**。严控单文件 24MiB/总文本 160MiB/1024 项，避免异常压缩包无限处理。保留用户完整 ZIP 原样，由 M 再作必要详细诊断。

## 和 M 原代码的严格一致性

| 实际 M 原 Host/Client 标志 | JSON 事件 | 只能证明的范围 |
|---|---|---|
| `M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED` | `host_offer_accepted` | 某份 Host 文本报告原 Offer ACK 成功 |
| `M105_GAME_HOST_ORIGINAL_SESSION_DECLINED` | `host_offer_declined` | 某份 Host 文本报告拒绝 |
| `M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED` | `client_session_armed` | 某份 Client 文本报告 Source arm |
| `M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY` | `client_legacy_declined` | 某份 Client 文本报告 Host 拒绝且仍走原 legacy |
| `M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED` | `host_first_v2_accepted` | Host 源代码在真正的原 FIFO head 经官方 V2 receiver 接收后输出了一次 |

CI 在 **精确的 M 源码脚本 Git blob** 上验证这些字符串恰好各出现一次：`prepare_m105_original_create_device_runtime.py` **e69af85759021652e3dc02ecc4b7252b74ea2629**、`prepare_m105_original_host_v2_dispatch.py` **dbb9d05bfeff97cd3b28fc49f568401d094e74be**。若 M 改了真正的日志标志/格式，必须回顾证据意义并更新 pin，不能靠 S2 猜测。

## 证据裁定不越界

报告 `evidence_tier` 可能是 `no_m105_markers` / `partial_marker_trace` / `client_reported_legacy_decline` / `host_and_client_markers_no_first_v2` / `three_markers_present_not_proven_pixels`。**所有阶段的 `gameplay_proof`、`pixel_equivalence_proof`、`reset_recovery_proof`、`fps_or_p99_proof` 都为 false**。因为即使同一个 ZIP 中包含三项积极标志，也不能仅凭文本证明同一实际会话/源码 SHA/Client↔Host 消息认证、真实画面、同设备 Reset、持续运行或高压 FPS；真实证据必须结合本次 M 默认 OFF 包的 manifest/SHA、实际 L4D2 进程加载/截图、性能曲线和完整原始日志后另作认证。报告没有自动“认证成功”功能。

缺少 `host_offer_accepted` 提示需要回查真实 Host 启动/UID 和 ACK；有 Host ACK + Client arm 但无 `host_first_v2_accepted`，优先看第一条真实 Draw/PublicV2 出口；若 Client 和 Host 标志互相矛盾或多个正向标志重复，`review_flags` 只报告`possibly_multiple_sessions_or_mixed_capture` / `repeated_positive_markers_needs_session_correlation` 等**需人工关联**的事实，而非断言代码失败。多进程日志不同文件之间，不推断事件真实全序。

S2 工作不改变 #81/#82 Client Source arm /原资源 Reply 入口，也不改变 S3 Host session / S1 官方 DXVK 2.6.1 /S4 帧时间采样。保留 MUP2 #77 冻结、原 M100 V1 ABI 304B golden、正式 v1.3.8/M90/M99、配置默认关闭。

## 离线范围

纯标准库；Windows / Linux 单元测试覆盖单个 ZIP、嵌套 ZIP、UTF16、源标志意外拼接假阳性、Host/Client 标志矛盾、只看到 Host 而没看到 Client、正确 Host Decline、报告匿名化、超限拒绝和避免覆写原始捕获。源码-only 交付，不含可安装 DLL；**不要求新增一次游戏测试**。

## P0 冻结画面调度（中枢 07:11Z）· 当前交付增量

**实际故障事实**：旧两次游戏启用会话确有原 CreateDevice Host Accept / Client Armed / first V2 Accepted；画面冻结，音频和交互声继续。首块接收不能视作画面刷新，更不能把进程持续数十秒解释为可玩。中枢暂停连续 Mode2、性能排行和 M106，优先同源模式对照。M 当前诊断基线已经准备 Mode0（Client/Host 原会话与 S3 资源链 ON，DrawIndexedPrimitive 仍走原生旧路）、Mode1（至多一次 Typed）、Mode2（此前冻结的连续 Typed，不安排新玩家复测）。

**S2 对齐 M 固定源码版本**：CI 不再信任不断变化的 M 研究分支 HEAD，严格提取原 M Git commit `cf51a088adcd214ba13bb4a69f788b8f35e58bbf` 的代码，并验证以下原日志生成脚本 hash：原 CreateDevice/Host Present `2ced80dc2b5f367350cfc4f56629e7c543434bac`；原 Client Device/SwapChain Present `91fef9aa0874d25142619c6f4f297e0d598dc24a`；原 Host first accepted V2 `dbb9d05bfeff97cd3b28fc49f568401d094e74be`。若 M 后续改 marker，须重新验证实际语义，不能凭旧绿证据自动判新代码。

**升级脚本和调用**：

```powershell
py -3 scripts/s2_m105_one_run_evidence.py --input "D:\L4D2BridgeLogs.zip" --output "D:\m105-p0-timeline.json" --user-observed-frozen
```

`--user-observed-frozen` 只转录用户**已经明确报告的可见症状**，不从日志自行推断。保留每个原始 `bridge-client.log` + `bridge-host-x64.log` **同文件夹的一次会话**关联，匿名 `session_0001` 等，不输出 Windows 路径或完整日志。不同会话文件夹绝对不拼接成一份“Host/Client 均成功”；无法关联的目录仅归为待查。原日志可能跨进程采样时钟不一致，所以不能按两端时间戳差声明真实消息总耗时。

**原 Client/Host Display Present 证据：**

| 实际原代码日志标记 | 来源与边界 | 解释及严格限制 |
|---|---|---|
| `M105_GAME_CLIENT_DIRECT_DRAW_MODE=N` | 当前真实 x86 Client 会话 | `Mode 0/1/2` 明确；未出现则未知，Mode0 不得出现 Host accepted V2 |
| `M105_GAME_CLIENT_PRESENT_ENTER/RETURN count=N` | x86 D3D9 Device::Present wrapper（采样 1/120/600） | Device Present 包装入口、返回；部分游戏路径绕过包装器 |
| `M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=N` | x86 原 SwapChain::Present（采样 1/2/3/16/60/120/600） | 引擎进入真实原交换链 Present 的直接证据 |
| `M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=N` | 原 ClientMessage 通过 `c.finish()` 完成本地原 FIFO 发布 | **只是 x86 本地 FIFO 入队**；不是 Host 已取得/处理，也不是屏幕刷新 |
| `M105_GAME_CLIENT_SWAP_PRESENT_SYNC_TIMEOUT count=N` | 原 `syncOnPresent` 真正超时的记录 | 这是确定的原同步等待异常；需要关联 Host 前后日志，但单条不能定位根因 |
| `M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=N hr=...` | x86 原交换链 Present 返回 | 此次调用结束，不代表 Host 显示内容发生变化 |
| `M105_GAME_HOST_PRESENT_ENTER/RETURN path=SWAPCHAIN/DEVICE count=N` | x64 原 Host 使用原 `l4d2_api_wait::backend` 封装的 D3D9 Present | 表示 Host 对某条旧命令进入/返回 D3D9；两条路径各有独立 count，不和 Client count 当成逐帧 UID |
| `M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED` | Host 已拥有原 FIFO head，官方 DXVK261 Receiver V2 返回 Accepted 后 | Mode0 出现意味着与“没有 Typed Draw”合同矛盾；Mode1/2 出现不等于实际可见像素 |

脚本新 `per_original_session[].first_missing_or_divergent_observation` 区分 Source 原 SwapChain `ENTER` 未见 `ENQUEUED`、`ENQUEUED` 未见 `RETURN`、明确 `SYNC_TIMEOUT`、Host Present 未见进入/返回、Client Host 均返回但画面仍冻。**仅是最早缺失采样证据或协议矛盾，不是因果判定。** 同一路径/同 count 的两个标志可以计算日志内采样间隔毫秒，但不代表精确 CPU/GPU 事件时间；单次样本不等于连续 Present。

**Mode1 下现有代码仍未提供的必要证据**：`OriginalTypedPublished` 的确切原 UID、下一条**新**普通 Native Draw 的确切 UID、该 Native 命令的原 Bridge_Response 及相关 UploadPool/Reply credit 真正归还。当前公共原生会话日志没有这些 UID/credit 事件；`mode1_first_typed_uid`、`mode1_next_new_native_uid`、`mode1_original_reply_credit_return` 全为 `null`，`mode1_order_and_credit_verified=false`。绝对不能把「Host first accepted」和「Client Present return」组合后伪造上述值。M 若在未来新增一次性原 Writer/HOST 证据，应先保证**同一原队列 UID、真实对应旧回复及 loan 帐本**，且日志不带额外 IPC 或每帧热路径开销，再让 S2 在源码锁上扩充解析。

**S2 → M/S4 单条离线复验命令**：在已经拿到的那一份用户综合日志 ZIP 上执行上面的单条 `py -3` 指令，把 `m105-p0-timeline.json` 同时给 M/S1/S3/S4。没有下载新的播放器或拆成多个游戏会话的要求；Mode0 用户行动及后续 Mode1 是否安排仍由 M 统筹。Freeze P0 没有解决前，Mode2 玩家重复测试、FPS/P99 测试及正式发布均暂停。

原报告仍保留 `gameplay_proof=false`、`pixel_equivalence_proof=false`、`fps_or_p99_proof=false`、`reset_recovery_proof=false`，新增 `client_host_present_global_order_proven=false` 与 `mode1_uid_reply_credit_original_source_proven=false`。测试包含源标志 Git SHA、每会话严格配对、时间线/稀疏采样、真实原 SwapChain FIFO `ENQUEUED` 与同步超时、Mode0 V2 协议矛盾、Mode1 未知 UID/credit、不泄漏路径与多会话隔离；Win/Linux 独立跑全套，输出源码 ZIP。

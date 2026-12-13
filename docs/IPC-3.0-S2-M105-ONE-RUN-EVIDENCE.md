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

# S3 M95 · 一页下游归因与 M/S4 最小采集交接

**2026-12-12 · Remote-DXVK 2.0 · P1 S3 #23 · 冻结 M90 / 正式版不变**

本页据 [M 对真实原始游戏 ZIP 的 #53 分析](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/53)、[S4 冻结的 M91 索引](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-s4-evidence-harness/docs/IPC-3.0-S4-M91-EXISTING-EVIDENCE.json) 和 [中枢最新任务](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7650955238)整理；S3 此轮**没有重新读取原始游戏 ZIP**。已有 CI/离线验收不能替代实际显示帧长延迟实测。

| 归因层级 | 已观察到的 M90 C | 已观察到的 M90 C+Shader-v5 | 成本能否归因 |
|---|---|---|---|
| **版本与负载** | Host PID 25912，同源 Build `+1f5d9b...`，约 341s | Host PID 19044，同源 Build，约 338s | 源版本相同，**场景负载未严格配对**；旧 A 属于 M86 |
| **Host 处理路径** | M75 Direct 28,590,632；Generic 108,559；NativeScalar 0 | Direct 20,198,034；Generic 7,514；NativeScalar 0 | 能证明**实际执行了 Direct**，不能代表所有游戏 API，也不能证明 C 是 v4 子类型 |
| **v5 Shader 接收** | Shader-v5 关闭；M85 typed audit 关闭 | M80 确认 11,194,597 v5 Direct，另 9,003,437 Direct **子类型未知** | v5 命中是事实；余数**不是自动 v4** |
| **C63 资源上传** | #53 报告 completed batches=0 | #53 报告 completed batches=0 | 只说明**完成的 C63 Host-owned Upload-v5 批次为零**，未覆盖标量锁/解锁、DXVK 其它上传 |
| **Host replay/preflight CPU** | null | null | 无真实 Host 每层完整线程 CPU 成本；M92 只证明孤立前缀存在正反成本 |
| **DXVK VB/IB / SWVP UP** | null；M84 OFF | null；M84 OFF | 原版 2.6.1 的 S3 V8/V9 已证明 UP 与 staging 可走不同机制；**游戏命中率未知** |
| **DXVK fence / Vulkan submit / GPU completion** | null | null | 无游戏硬件等待和 GPU 完成的阶段归因，禁止与重叠 Host wall-clock 相加 |
| **物理显示长帧** | P99=null，>50ms/min=null | P99=null，>50ms/min=null | 近似 177/46/33 与 201/51/37 FPS 只作故障回归参考，不得算净增益 |
| **旧日志扰动** | M74 逐 Draw 文本 0 | M74 逐 Draw 文本 0 | 对比旧 M86 C 有 1,115,489 行，确认旧型灾难性日志路径已消失，仍非受控性能证明 |

## 给 M/S4 的最小字段，按依赖顺序

| 优先级 | 字段及已有入口 | 判定规则 |
|---|---|---|
| **P0** | **同源 M90 A 与 C+v5**（必要时 C）的完整 Client/Host PID、会话 ID、两端 Build + 真实加载 DXVK 文件 SHA、目标模式与场景边界。尽量由原有 M/S4 统一包自动收集 | 旧 M86 A 不得混入；严禁手工混换 DLL |
| **P0** | **原始物理显示帧序列**，与真实画面进出、后台/前台、场景切换、丢样率关联。S4 原有 PresentMon / one-run 采集即可 | 分场景 P99、每分钟 >50ms、A/A 噪声后 AB/BA；不得用 `Present` 调用次数代替 |
| **P1** | **Host 真正 CreateDevice BehaviorFlags (SWVP/HWVP/MT)** 与 v3/v4/v5 typed receipt。在已有 quiescent 摘要存在时复用；必要时 M 在**独立诊断模式**添加一次生命周期记录 | timed M85 / M84 关闭，不能把关闭后缺测值写零；诊断模式不能假定性能无扰动 |
| **条件触发** | 若上述真实显示帧及路径显示 Host/DXVK 可能为主要瓶颈，再做**单变量**的 bounded CPU/resource/fence 观察，记录采样开销；复用 S3 官方 DXVK261 V8/V9 模块 | 仅归因，不新增默认热路径 probe；CPU wall/子区间嵌套不可相加，GPU completion 独立；先做观察器 A/A |

## 本轮交付与使用

- S3 冻结数据：`docs/IPC-3.0-S3-M95-FROZEN-M91-INDEX.json`（明确 S4 原 Git blob SHA，数据不是 S3 自主复验）。
- 可执行归因：`scripts/s3_m95_handoff.py`（只读、严格检查两个 M90 会话，生成机器 JSON + 中文 Markdown 一页报告）。
- 完整免拼装模块：`scripts/s3_m95_package.py build s3-m95-downstream-offline-ready.zip`（ZIP 内是 `measurement/s3_m95/`、只读原始冻结索引、执行脚本、两份现成报告、README 与 SHA256 清单，无游戏二进制）。
- S3 另有 `scripts/s3_review_m90_paths.py` 用于 M 后续提供的**真实 Host 日志**；当前 M91 索引不足以独立重放该审计。未观测数据仍为 null。
- M96 可把完整 ZIP 中 `measurement/s3_m95/` 文件夹直接纳入其离线统一分析包；**不修改 M90 已冻结的 Client/Host/DXVK/bridge.conf**，不需要再让玩家安装单独的 S3 模块。

**结论：M95 已收敛证据和最小缺口，但 Host/DXVK/GPU 哪层主导高压 P99 仍为“证据不足”；零运行时优化获准。** 下一次实机验证统一由 M/S4 组织，不以 S3 包为前置条件。

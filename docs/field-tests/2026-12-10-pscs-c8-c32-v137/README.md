# L4D2 Bridge — 2026-12-10 实机对照全量档案

> **原始证据完整归档**：保留 5 份用户实际上传的日志 ZIP 与 9 张截图，文件字节不做修改；包含 SHA-256 清单与独立可检索的机器可读指标。没有改写或删除失败日志。供后续 IPC 3.0 PSCS 与 v1.3.8 备用路线研究使用。

## 版本与会话核对

| 会话 | UTC 启动时间 | 日志确认的构建 ID | 实际 IPC 批量 | Client / Host 持续 | 截图 |
|---|---|---|---:|---|---|
| 兼容 PSCS C8 初测 | 2026-12-10T08:29:45.933Z | `ldb-pscs-compat-dev+ae5a96a12bde2767` | 8 | 186s / 185s | 无 |
| Candidate 16 Native C8 初测 | 2026-12-10T10:20:40.559Z | `ldb-pscs-native-dev+4fb6321b616a58bb` | 8 | 318s / 317s | 无 |
| Candidate 19 Native C32 | 2026-12-10T10:31:17.825Z | `ldb-pscs-native-dev+e28e7ba79152ecb6` | 32 | 891s / 890s | 3 张 |
| Candidate 19 Native C8 | 2026-12-10T10:50:13.060Z | `ldb-pscs-native-dev+e28e7ba79152ecb6` | 8 | 610s / 610s | 3 张 |
| 正式版 v1.3.7 C8 | 2026-12-10T11:11:03.238Z | `l4d2-1.3.7+139a25f5b1ca4c16` | 8 | 382s / 381s | 3 张 |

**版本身份**直接来自每份 ZIP 的 `session-info.txt`，不是按用户描述猜测。Candidate 19 的 Host 接收自旋为 512 次属于源码/CI 已验收的构建事实，日志中的 `client.ipcBatchSize` 确认 Native C32 与 C8 分别配置全局批量 32 和 8。Client 侧 Device/Module 都受这个配置影响，而非只切换 Native 命令。

## 同序三场景实测结果

测试顺序：①空屏/空视野，②群怪关手电筒，③群怪开手电筒。用户确认**测试计时及其统计值重置**，但监控**曲线显示窗口保留过去历史**，因此图中旧曲线不能视为该次测量的完整 FPS 时间序列。

表中 `Mean` 按截图右侧平均 FPS 读数抄录；`instant` 为截图左侧即时 FPS，`frame ms` 为截图显示的即时帧耗时，**不是** p95/p99。低帧数字来自截图面板右侧。正式版群怪关灯的 0.1% Low 被截图高度截断，标记 `—`，不做猜测。

| 测试 | 场景 | Mean FPS | Instant FPS | Frame ms (瞬时) | 1% Low | 0.1% Low |
|---|---|---:|---:|---:|---:|---:|
| Candidate 19 / C32 | 空屏 | 167 | 168 | 6.2 | 114 | 92 |
| Candidate 19 / C32 | 群怪关灯 | 47 | 48 | 21.3 | 40 | 23 |
| Candidate 19 / C32 | 群怪开灯 | 36 | 37 | 30.7 | 32 | 28 |
| Candidate 19 / C8 | 空屏 | 170 | 162 | 6.6 | 117 | 91 |
| Candidate 19 / C8 | 群怪关灯 | 47 | 48 | 19.7 | 39 | 35 |
| Candidate 19 / C8 | 群怪开灯 | 35 | 36 | 29.3 | 30 | 28 |
| v1.3.7 / C8 | 空屏 | 208 | 206 | 3.7 | 128 | 85 |
| v1.3.7 / C8 | 群怪关灯 | 46 | 46 | 23.0 | 36 | — |
| v1.3.7 / C8 | 群怪开灯 | 31 | 31 | 34.4 | 26 | 24 |

### 三版本平均 FPS 汇总

| 场景 | v1.3.7 / C8 | Candidate 19 / C8 | Candidate 19 / C32 | Native C8 vs 稳定版 | Native C32 vs 稳定版 |
|---|---:|---:|---:|---:|---:|
| 空屏 | 208 | 170 | 167 | -18.3% | -19.7% |
| 群怪关灯 | 46 | 47 | 47 | +2.2% | +2.2% |
| 群怪开灯 | 31 | 35 | 36 | +12.9% | +16.1% |

**重要：** 以上是每个场景各一张截图对应的重置统计窗口，并非 3 次以上重复跑分，无法计算可信区间；复杂战斗的精确负载、手电筒投射物体、怪物活动/视角也可能随时间变化。空屏性能明显回退、群怪开灯有可观的平均 FPS 增幅，不能任选其一来宣称“全面提升”或“完全无收益”。

## 原始截图（保留字节）

| | 空屏 | 群怪关灯 | 群怪开灯 |
|---|---|---|---|
| Candidate 19 C32 | ![](evidence/screenshots/native-c19-c32-empty.webp) | ![](evidence/screenshots/native-c19-c32-crowd-flashlight-off.webp) | ![](evidence/screenshots/native-c19-c32-crowd-flashlight-on.webp) |
| Candidate 19 C8 | ![](evidence/screenshots/native-c19-c8-empty.webp) | ![](evidence/screenshots/native-c19-c8-crowd-flashlight-off.webp) | ![](evidence/screenshots/native-c19-c8-crowd-flashlight-on.webp) |
| v1.3.7 C8 | ![](evidence/screenshots/stable-v137-c8-empty.webp) | ![](evidence/screenshots/stable-v137-c8-crowd-flashlight-off.webp) | ![](evidence/screenshots/stable-v137-c8-crowd-flashlight-on.webp) |

## 原始日志与异常（完整未删）

五份 ZIP 原件均保存在 `evidence/logs/`，含 Client/Host 原始日志、`session-info.txt`、原有的 exception 文件（若有）以及空 `session-active.lock`；原始上传文件名、大小和 SHA-256 均见 [manifest.json](manifest.json)。

- 所有五个会话均出现 Host `CreateTexture` 失败：`width=1 height=1 format=0x31545844 (DXT1) HRESULT=0x8876086c`，目前不能归因于新 PSCS。
- 四次 PSCS 相关会话的 ZIP 均含 Client `0xc0000005` 退出访问冲突日志，堆栈包含 `necola.dll+0x1512D1 / +0x1513B3`；v1.3.7 原始包**没有** `exception-client.txt`。这不等于正式版绝不会异常，只代表其上传包里没有对应记录。
- Host 日志中还存在释放阶段 `Resource map` 未释放对象报告（十个对象），不能自动解释为 PSCS 的资源泄漏。应独立复现、比对。
- 多次记录中 `client.apiWaitDiagnostics = False`、`client.memoryMonitoring = False`，不能量化 IPC 等待、Client x86 VA 或显存归因。
- 原始 ZIP 内含完整本机安装路径、进程 ID、会话标识与模块地址。用于工程复核，不代表全部内容已进行匿名化处理。

## 复现与证据限制

1. 统一游戏分辨率、地图、模型包、怪物密度、手电筒状态、视角和后台占用；在每个场景开始前重置 FPS 统计计时与统计值。
2. 监控曲线历史**不会**随统计重置而全部清空；复查时只看重置点之后的区域，不能从整个屏幕下半部分推断逐帧时序。
3. 每组至少做 3 次同长度连续录制，保存逐帧时间 CSV（或 PresentMon/CapFrameX 可导出的原始时间戳），计算均值、p95/p99、1%/0.1% Low 及置信区间。
4. 只改 Bridge 构建版本或单一 IPC 参数，记录 Host CPU、Client CPU、x86 可用地址空间/最大连续空间、GPU 利用率、显卡功耗、手电筒光照 draw 成本，防止 CPU 与 GPU 瓶颈混淆。
5. 现有截图只能证明三种负载下的**单次统计概况**，不能构建真实全时间 FPS 曲线；保留原图避免错误推导。

## 源码与 CI 对照

- [正式 v1.3.7 基线源码](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/tree/main)（实机日志 Build ID 为 `l4d2-1.3.7+139a25f5b1ca4c16`）
- [v1.3.8 PSCS 兼容备用](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/tree/backup/v1.3.8-pscs-compat)
- [Candidate 16 Native 构建 CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48521486864)
- [Candidate 19 Native Host 512 自旋构建 CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48523353315)
- [C8/C16/C32 固定核微基准](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48522197354)
- [Host 自旋专项微基准](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48522849783)

此档案只归档证据，不发布版本、不修改游戏代码、不证明 VAC 安全、也不修改冻结的 v1.3.8 备用分支。

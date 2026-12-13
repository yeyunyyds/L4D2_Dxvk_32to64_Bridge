# M105 P0 · 原游戏画面冻结：统一诊断与回退（实验分支）

**依据：** [中枢调度 #29/7667988636](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7667988636) · [两次真实报告 #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76#issuecomment-7667736947)

## 0. 已知事实和误判边界

原游戏开启 `client.m105OriginalGameSession = True` 后，用户两次观察到**屏幕停留在旧画面，背景声和输入交互声继续**。两次原 Client32 与 Host64 日志均出现原 Host Offer 接受、原 Client 会话激活、首个真实 FIFO→官方 DXVK261 UID-V2 block accepted。

这**不是可玩、实时画面或性能优化成功**：进程存活 133s / 39s 和一次已接收 MUP1 block 都不能证明持续 Present、更不能证明显示像素在更新。此前 260/76/58 目测 FPS 已被用户撤回；245/44/32 属于明确 `m105OriginalGameSession=False` 的老路径，不作为 M105 性能数据。

先冻结 Mode2 压测、Reset 强制测试、FPS/P99 比较、M106 晋级及正式发布。

## 实机更新：Mode0 主菜单也冻结，Reset 拒绝已实证（12/12 23:48 PST）

**暂停此前 Mode0 现场复测要求。** 用户上传真实同源实验包一份单会话完整 Client/Host 日志，确认为 `client.m105OriginalGameSession=True`、`client.m105OriginalDrawMode=0`，听觉/交互继续，但主菜单画面冻结。

- `23:48:58.438`：原 Host Offer 接受，原 Client armed，Mode0。
- `23:48:59.253`：Client 原 Device 和真实 SwapChain Present 入队/返回 S_OK，Host 同步返回 S_OK。
- `23:49:08.993`：真实 Client SwapChain Present 第二次入队/返回 S_OK。
- **`23:49:09.213`：`M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0`。** 不是推测，源代码 `originalResetMustStop()` 即使 Mode0 无 V2 block，仍返回 `D3DERR_DEVICELOST` 并标记整个 source epoch faulted；Host 自己也有严格的原设备 Reset 阻断。
- `23:49:09–23:49:13`：Host 原 SwapChain backend Present 3/16/60/120/600 均返回 S_OK；不能证明画面像素更新。
- 本轮不含首个 UID-V2 Accepted（Mode0 应当如此）。`23:51:51` 资源映射清理警告发生在正常发出 Terminate 之后，不是主菜单持续冻结的证据。

**结论边界：** Reset 在 Mode0 被拒绝是已确认的实机功能缺陷，也是静止画面的高度可疑原因；但在首次 Reset 前两个 Present 相差约 9.7s，不能据此排除更早的资源/窗口/帧调度问题。由于此前的 Client Present 埋点只观察 `ready()` 状态，在 Reset 将 `runtime.faulted=true` 后它会误失踪。M 在实验分支修复诊断专用 `wasOriginalGameDevice()`，允许**已经 faulted 的同一设备仍输出 Present 轨迹**，但绝不解禁 old epoch 的 Create/Draw/Reset。

**正式修复必需：** 在原 FIFO 控制与 Client/Host 两侧停止发布新 V2、确认所有原 UploadPool lease 返回、Verified S3 资源全部 retire、COM pins/Release callbacks quiescent、原 UID/ordinal ledger 排空之后，进行 Reset 并按新的 deviceEpoch 重新握手/绑定。不能只在 Client 的 `if(mode==0)` 放行——原 Host 仍有相同 Reset guard，且跨 epoch 的资源 token 可继续暴露。稳定 v1.3.8 未动，实验保持默认 OFF，暂停用户重复 Mode0/Mode1 测试，直至原游戏 Reset 迁移有完整离线门禁。

**用户暂时恢复正常游戏：** 用备份恢复稳定包，或只将匹配实验包的 `client.m105OriginalGameSession=False` 并完全重启；后者仅是实验包传统路径，不代表可用的 M105。

## 1. 不重复测试的 A/B 定位

仅使用 M 一份源码/二进制同源、**四项 CI 全绿**的诊断实验包。先备份 `bin/dxvk_d3d9.dll` 和完整 `bin/.l4d2bridge`，三端一起替换，禁止混用不同构建。普通游戏保持稳定包。设置必须是：
```ini
client.m105OriginalGameSession = True
client.m105OriginalDrawMode = 0
```
**Mode0 = 真实原 CreateDevice+S3 资源协议，但 DrawIndexedPrimitive 走旧 Native；它不应出现任何 M105_FIRST_UID_V2 accepted。** 若仍旧冻结，优先追查握手/资源、原 FIFO、Client→Host Present、窗口/显示链路，不应继续研究连续新 Draw。

只有 Mode0 画面随移动连续更新、且日志清楚记录 Client+Host Present 后，才允许 M 再统一安排一次 Mode1：最多**尝试**一次真实 typed Draw（不保证一定命中）；后面是**新的**旧 Draw，禁止重放已发布的 UID。Mode1 必须确认 Host 首 V2 接收，才能称“一次直通已被试验”。Mode2 连续 V2 是历史已知冻结路径，仍暂停。

## 2. 新日志事件，分段追踪真正的 SwapChain

曾经的日志盲区：只在 Client `Device9::Present` 包装层看 `M105_GAME_CLIENT_PRESENT_*`，但引擎可能直接调用 `SwapChain9::Present`，故**没有 Device Present 不等于没有帧提交**。

修正后读取三段：

| 进度证据 | 事件（会采样 1/2/3/16/60/120/600 或 1/120/600） | 能证明 | 不能证明 |
|---|---|---|---|
| Client 真的进入旧 SwapChain | `M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=N` | 到达 SwapChain 入口 | 已发 IPC |
| 原 FIFO 已完成一次 Present 消息提交 | `M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=N` | 原 `ClientMessage` 结束提交 | Host 已取得、DXVK 已执行 |
| Client 返回 | `M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=N hr=...` | 本次 Client 函数返回 | Host/backend 已完成 |
| x64 Host 对原 SwapChain/Device 调用 backend | `M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN/DEVICE count=N` | Host 进入 backend 调用前 | backend 返回 |
| x64 Host backend 返回 | `M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN/DEVICE count=N hr=...` | 对应 Host Present 调用返回 | 实际显示窗口像素已经变化 |

Client Device wrapper 另保留 `M105_GAME_CLIENT_PRESENT_ENTER/RETURN`，不能替代 SwapChain 证据。Host 的 DEVICE 和 SWAPCHAIN 是独立计数域，禁止用 A 路径 `ENTER count=1` 配对 B 路径 `RETURN count=1`。采样稀疏，未观测到中间日志只能报告缺测区间。

若 Client SwapChain 进而未 `ENQUEUED`，优先查 Client command 创建和 FIFO 提交；已提交但 Host 完全无 `ENTER`，查原 FIFO 消费、排序和 Host handler；Host `ENTER` 不返回，查 backend DXVK/等待；Client/Host 均持续返回但用户看到静止画面，查像素内容、交换链和 Presenter 显示合成。**这些是后续定向检查条件，不是当前已确认的根因。**

## 3. 离线判读器和自动防误报

```powershell
py -3 scripts/analyze_m105_display_freeze.py "L4D2BridgeLogs.zip" --user-observed-frozen
```
工具读取原始 Client/Host 日志 ZIP，针对每个会话输出模式、握手、V2 首块、设备级 Present、真实 SwapChain 入口/ENQUEUED/RETURN、Host 两条 Present 路径及故障阶段。**永远不会依据日志声称像素更新或 FPS 已证实。**

对应 `tests/ipc-3.0/test_m105_display_freeze_analysis.py` 覆盖两会话、Mode0 禁止 V2、Client 入队前/后停滞、Host Enter 未返回、SwapChain 直接调用以及跨 Host path 的计数误配。

只在失败是确切语义变化时动 M100、UID、S3 或官方 DXVK261。原始公开 wire/黄金文件、稳定版 v1.3.8、默认 OFF 不变。日志或游戏截图不提交游戏私有源码、也不存储含个人路径的原日志于公开 GitHub。

## 4. 当前交付边界

- `ab68fc1` 完成 Mode0/1/2 和 Device/Host Present 埋点，原始三端 CI 四项 SUCCESS。
- `cf51a08` 又增加真实原 SwapChain FIFO 事件；真实 Client32/Host64 编译和原 Host gate 已 SUCCESS。首次统一包的 S1 Job 因 **Lavapipe GitHub 未认证 API rate limit** 中断，不是像素比较或 C++ 编译失败。
- `0c1bdef` 为 Lavapipe action 加 `github_token`，需要等待本次统一完整匹配包 CI 终态才允许引用新的游戏 ZIP。
- `eab1fc4` 的源日志判读与反例测试独立 CI SUCCESS；它不改变可运行三端二进制。

**每次只能依据确切完整 CI run/artifact SHA 给用户实机包。模式0 实机动态画面尚未验收。**

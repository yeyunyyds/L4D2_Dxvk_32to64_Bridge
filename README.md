# L4D2 DXVK Bridge · v2.0.0-rc.3

[候选版下载](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v2.0.0-rc.3) · [正式版 v1.3.8](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v1.3.8) · [问题反馈](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues)

LDB 将《Left 4 Dead 2》的 D3D9 渲染交给独立的 64 位 Host 和配套的 DXVK 2.6.1，为 32 位游戏进程中的模型、纹理和 MOD 留出更多地址空间。

## v2.0.0-rc.3 预发布版

- 修复 [#197](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/197) 涉及的 32 位 IPC 命令 UID 回绕问题，调整 M108 批次校验、资源创建与释放顺序检查及 Reset 应答。此前约 71 分钟后出现的故障仍需长局实测确认。
- 移除 StudioRender 模型诊断 Hook、模型上下文记录及 `client.studioModelDiagnostics` 配置项。保留基础崩溃报告。
- 默认使用 x64 Host、DXVK 2.6.1 和 M125 RAW。PageBlock 继续使用 `learned-aggressive`，保留原学习数据库。`drop` 仍为实验选项。

本版使用[构建 #55](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/50971508096) 的已验证二进制。尚未完成长时间游戏验证。

## 安装

1. 退出游戏和所有 Bridge Host，备份游戏目录中的 `bin/dxvk_d3d9.dll`、整个 `bin/.l4d2bridge/` 和 Steam 启动选项。如果游戏根目录另装了 DXVK 的 `d3d9.dll`，先备份并改名。
2. 从 Release 的 Assets 下载并解压 `l4d2-bridge-v2.0.0-rc.3.zip`。将其中的 `bin` 合并到 `left4dead2.exe` 所在目录，覆盖四个二进制和配置。保留已有的 `resource-retention.db`。保留随包的 DXVK。
3. 在 Steam 设置启动选项 `-vulkan -insecure -windowed`，从 Steam 启动游戏。Host 会自动启动。`-insecure` 会关闭 VAC 安全模式，请先离线测试。

## 配置和验证

`bin/.l4d2bridge/bridge.conf` 已使用 M125 精简版 RAW 配置，无需手动切换。保留 `threadSafetyPolicy = 2` 和 `client.m125Raw = True`。周期性能统计已关闭，请用外部工具记录帧率。

该候选版假定单线程写入。批次未关闭时，其他线程接管写入可能导致程序主动终止。请检查切图、重载、窗口切换、手电光照和多人高精度模型场景。反馈时请附同一会话的 Client、Host 日志及 session-info.txt。

## 回退

退出游戏和 Host，移走候选版文件，恢复备份及原启动选项。若曾改名根目录的 d3d9.dll，请恢复原名。

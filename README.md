# L4D2 DXVK Bridge · v2.0.0-rc.1

[候选版构建](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc3-m105-m-complete-true-c53-postreset-game-package.yml?query=branch%3Arelease%2Fv2.0.0) · [v1.3.8 正式版](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v1.3.8) · [反馈问题](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues)

LDB 将《Left 4 Dead 2》的渲染工作交给独立进程，为 32 位游戏和高精度模型、纹理 MOD 留出更多可用地址空间。候选版使用 x64 Host 和配套的 Remote DXVK 2.6.1。

## 安装与回退

1. 退出游戏和全部 Bridge Host，备份游戏目录下的 `bin/dxvk_d3d9.dll`、整个 `bin/.l4d2bridge/` 和 Steam 启动选项。
2. 下载构建产物 `LDB-v2.0.0-rc.1-CLIENT32-HOST64-DXVK261`。解开内层压缩包，将 `bin` 合并到 `left4dead2.exe` 所在目录。四个二进制和配置需要成套替换。
3. 使用 Steam 启动选项 `-vulkan -insecure -windowed` 离线测试。`-insecure` 会关闭 VAC 安全模式。
4. 回退时退出游戏和 Host，移走候选文件，恢复备份及启动选项。

## 配置和验证

随包 `bin/.l4d2bridge/bridge.conf` 已启用 RC1。保留 `threadSafetyPolicy = 1` 和随包 DXVK。需要排查时，可用 `diagnostics/standard.bridge.conf` 覆盖此文件后重启，关闭快速写入。

请在相同地图、MOD 和视角下分别测试空屏、尸潮、尸潮加手电，再检查切图、重载、切换窗口、手电光照和人物动画。反馈时附上同一会话的 Client、Host 日志及 session-info.txt。

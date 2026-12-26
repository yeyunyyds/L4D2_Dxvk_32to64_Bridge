# LDB v2.0.0 RC4

LDB 将《求生之路 2》的 D3D9 渲染交给独立进程，通过配套 Remote DXVK 后端使用 Vulkan。默认使用 64 位 Host 和 DXVK 2.6.1，安装包同时包含 32 位 Host 和后端。

## 安装

1. 退出游戏及 Host，备份游戏目录中的 `bin/dxvk_d3d9.dll`、`bin/.l4d2bridge` 和 Steam 启动选项。
2. 解开主包 `l4d2-bridge-v2.0.0-rc.4.zip`，将其中的 `bin` 合并到游戏目录。升级时先移走旧的 `.l4d2bridge`。
3. 在 Steam 启动选项中填写 `-vulkan -insecure -windowed`，先离线验证。`-insecure` 会关闭 VAC 安全模式。
4. 可选后端包提供 2.3.1、2.6.1、3.2.1。退出后选一个版本，将内层压缩包的 `bin` 合并到同一位置，成对替换两个 DLL。回退时移除本包文件并恢复备份和启动选项。

## 配置

编辑 `bin/.l4d2bridge/bridge.conf`，完全重启游戏和 Host 后生效。

- `client.testX86Server = False` 使用 Host64，改为 True 使用 Host32。两种模式均保留 `forceX64Server = True`。
- `client.m125Raw = False` 使用同步 Writer。True 启用 RAW，其他线程接管活跃批次时可能导致游戏退出。
- `threadSafetyPolicy = 2` 关闭设备锁。0 跟随游戏，1 强制开启。此项独立于 Writer。
- `server.plugins = False` 默认关闭插件。启用前请阅读 [插件说明](docs/HOST-EXTENSION-V1.md)，只加载可信且位宽匹配的插件。

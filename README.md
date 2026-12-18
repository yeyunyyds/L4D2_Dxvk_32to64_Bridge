# L4D2 DXVK Bridge · v2.0.0-rc.2

[候选版下载](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ldb-rc2.yml) · [正式版 v1.3.8](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v1.3.8) · [问题反馈](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues)

LDB 将《Left 4 Dead 2》的 D3D9 渲染交给独立的 64 位 Host 和配套的 DXVK 2.6.1，为 32 位游戏进程中的模型、纹理和 MOD 留出更多地址空间。

## 安装

1. 退出游戏和所有 Bridge Host，备份游戏目录中的 `bin/dxvk_d3d9.dll`、整个 `bin/.l4d2bridge/` 和 Steam 启动选项。如果游戏根目录另装了 DXVK 的 `d3d9.dll`，先备份并改名。
2. 解开下载的构建产物，再解开 `l4d2-bridge-v2.0.0-rc.2.zip`。将其中的 `bin` 合并到 `left4dead2.exe` 所在目录，覆盖四个二进制和配置。保留随包的 DXVK。
3. 在 Steam 设置启动选项 `-vulkan -insecure -windowed`，从 Steam 启动游戏。Host 会自动启动。`-insecure` 会关闭 VAC 安全模式，请先离线测试。

## 配置和验证

`bin/.l4d2bridge/bridge.conf` 已使用 M125 精简版 RAW 配置，无需手动切换。保留 `threadSafetyPolicy = 2` 和 `client.m125Raw = True`。周期性能统计已关闭，请用外部工具记录帧率。

该候选版假定单线程写入。批次未关闭时，其他线程接管写入可能导致程序主动终止。请检查切图、重载、窗口切换、手电光照和多人高精度模型场景。反馈时请附同一会话的 Client、Host 日志及 session-info.txt。

## 回退

退出游戏和 Host，移走候选版文件，恢复备份及原启动选项。若曾改名根目录的 d3d9.dll，请恢复原名。

## LDB v2.0.0

LDB 将《求生之路 2》的 D3D9 渲染移到独立进程，给 32 位游戏和 MOD 留出更多地址空间。新版采用 Remote DXVK，优化高负载场景中的状态设置、缓冲区更新和绘制命令传递。实际帧率随硬件、地图和 MOD 而异。

- 同一客户端支持 64 位和 32 位渲染进程。默认使用 64 位 Host 和 Remote DXVK 2.6.1。
- 更新 Steam 游戏内界面适配，加入可选的 Host 插件和消息接口。插件默认关闭。
- 默认使用标准同步写入。可设置 `client.m125Raw = True` 尝试高性能写入。跨线程访问可能导致游戏退出，遇到异常请恢复 False。

## 下载与安装

首次安装或从旧版升级只需下载 **[l4d2-bridge-v2.0.0.zip](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/download/v2.0.0/l4d2-bridge-v2.0.0.zip)**。

1. 退出游戏和 Host，备份启动选项，移走并备份原有的 `bin/dxvk_d3d9.dll` 和 `bin/.l4d2bridge`。请勿混用旧桥组件和旧配置。
2. 将压缩包内的 `bin` 合并到 `left4dead2.exe` 所在目录。
3. 设置 Steam 启动选项 `-vulkan -insecure -windowed`。**-insecure 会关闭 VAC 安全模式**，请先离线验证。

可选的 `remote-dxvk-*.zip` 各含同一版本的两种位宽，切换后端时成对替换。开发包 `ldb-host-sdk-v2.0.0.zip` 提供插件头文件和接口说明。校验值见 `SHA256SUMS.txt`。

[使用与卸载说明](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/v2.0.0/README.txt) · [配置说明](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/v2.0.0/config/v2/bridge.conf)

# L4D2 DXVK Bridge（LDB）

大量高精度模型和纹理可能耗尽《求生之路 2》32 位进程的可用地址空间。LDB 把 D3D9 渲染移到独立进程（Host），给游戏和 MOD 留出更多地址空间。游戏仍以 32 位运行，默认由 64 位 Host 通过 Remote DXVK 将渲染命令转为 Vulkan。实际帧率取决于场景、硬件和跨进程通信开销。

## 高负载场景下的优化

v2.0.0 的 Remote DXVK 让后端直接处理支持的命令流，减少 Host 逐条重放 D3D9 调用的工作。游戏端也减少了高频状态设置、资源查找和动态顶点／索引缓冲区更新的开销。这些优化主要针对高精度角色同屏、密集尸潮等每帧提交大量命令的场景。

[相对 v1.3.8 的升级说明](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v2.0.0)

## 下载与安装

[下载 v2.0.0 完整包](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/download/v2.0.0/l4d2-bridge-v2.0.0.zip) · [后端与开发包](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v2.0.0) · [随包使用指南](README.txt) · [默认配置](config/v2/bridge.conf) · [反馈问题](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues)

以下说明适用于 **v2.0.0**。首次安装只需完整包，内含两种位宽的 Host 和 Remote DXVK 2.6.1。

1. 在 Steam 中右键游戏，选择「管理」→「浏览本地文件」，找到 `left4dead2.exe` 所在目录。
2. 退出游戏和 Host，记下启动选项。将原有的 `bin/dxvk_d3d9.dll` 和 `bin/.l4d2bridge` 移到游戏目录外备份。若曾在游戏根目录单独安装 DXVK，也请移走并备份其 `d3d9.dll`。
3. 解压完整包，把包内的 `bin` 合并到游戏目录。确认文件位于 `bin/dxvk_d3d9.dll`，避免多套一层 `bin`。
4. 在 Steam 游戏属性的启动选项中填写 `-vulkan -insecure -windowed`，从 Steam 启动。Host 会自动运行。

### 核对安装目录

```text
Left 4 Dead 2/
├── left4dead2.exe
└── bin/
    ├── dxvk_d3d9.dll          # 32 位客户端
    └── .l4d2bridge/
        ├── bridge.conf
        ├── L4D2Bridge64.exe   # 默认 Host
        ├── d3d9vk_x64.dll     # 64 位 Remote DXVK
        ├── L4D2Bridge32.exe   # 可选 Host
        └── d3d9vk_x86.dll     # 32 位 Remote DXVK
```

> **注意**　`-insecure` 会关闭 VAC 安全模式，建议先离线验证。卸载时退出游戏和 Host，仅移除本包安装的文件，恢复备份和原启动选项。请保留游戏的其他 `bin` 文件。

## 常用配置

退出游戏和 Host 后编辑 `bin/.l4d2bridge/bridge.conf`，保存并重新启动。

| 需求 | 设置 | 说明 |
|---|---|---|
| 切换 32 位渲染 | `client.testX86Server = True` | 默认 False。两种位宽均保留 `forceX64Server = True` |
| 尝试高性能写入 | `client.m125Raw = True` | 默认 False。跨线程写入可能导致游戏退出，遇到异常请恢复 False |
| 调整设备锁 | `threadSafetyPolicy = 2` | 0 跟随游戏，1 强制加锁，2 关闭。与命令写入选项独立 |
| 加载本地插件 | `server.plugins = True` | 默认 False。仅加载可信且位宽匹配的插件 |

## 后端与插件

- **Remote DXVK**　建议先用 2.6.1。需要对照兼容性时，可从配套后端包选择 2.3.1 或 3.2.1，退出游戏和 Host 后成对替换两份 DLL。上游原版 DLL 缺少 LDB 接收接口。
- **Steam**　在 Steam 客户端和游戏属性中启用游戏内界面。邀请或创意工坊异常时，先检查 Shift + Tab 能否打开界面，再按[随包指南](README.txt)排查。
- **HEV2 开发分支**　[验证包与实机验收](docs/HEV2.md) · [V2 头文件](plugins/host/) · [后端接口](plugins/sdk/v2/)。仅 x64 Host，默认关闭插件。上方 v2.0.0 下载属于历史稳定版，不能与 HEV2 混用。

## 致谢与许可

基于 [NVIDIA RTX Remix Bridge](https://github.com/NVIDIAGameWorks/dxvk-remix) 和 [DXVK](https://github.com/doitsujin/dxvk)。详见 [MIT 许可](LICENSE) 与 [第三方声明](THIRD_PARTY.md)。

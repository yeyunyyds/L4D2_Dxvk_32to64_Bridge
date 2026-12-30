# L4D2 DXVK Bridge（LDB）

[English](#english) | [中文](#中文)

## 中文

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
- **插件**　64 位插件放在 `bin/.l4d2bridge/HostPlugins/`，32 位插件放在其 `x86/` 子目录。插件与 Host 权限相同。[接口说明](docs/HOST-EXTENSION-V1.md) · [开发头文件](plugins/host/)

## 致谢与许可

基于 [NVIDIA RTX Remix Bridge](https://github.com/NVIDIAGameWorks/dxvk-remix) 和 [DXVK](https://github.com/doitsujin/dxvk)。详见 [MIT 许可](LICENSE) 与 [第三方声明](THIRD_PARTY.md)。

---

## English

[English](#english) | [中文](#中文)

High-resolution models and textures can exhaust the available address space of the 32-bit Left 4 Dead 2 process. LDB moves D3D9 rendering to a separate process (the Host), freeing up more address space for the game and its mods. The game remains 32-bit, while a 64-bit Host uses Remote DXVK by default to translate rendering commands into Vulkan. Actual frame rates depend on the scene, hardware, and inter-process communication overhead.

### Optimizations for demanding scenes

In v2.0.0, Remote DXVK processes supported command streams directly in the backend, reducing the need for the Host to replay individual D3D9 calls. The game-side client also reduces overhead from frequent state changes, resource lookups, and updates to dynamic vertex and index buffers. These optimizations primarily target scenes that submit large numbers of commands per frame, such as multiple high-detail character models on screen and dense infected hordes.

[Upgrade notes from v1.3.8](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v2.0.0)

### Download and installation

[Download the complete v2.0.0 package](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/download/v2.0.0/l4d2-bridge-v2.0.0.zip) · [Backend and development packages](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v2.0.0) · [Bundled user guide](README.txt) · [Default configuration](config/v2/bridge.conf) · [Report an issue](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues)

These instructions apply to **v2.0.0**. For a first-time installation, you only need the complete package, which includes both 32-bit and 64-bit Host builds and Remote DXVK 2.6.1.

1. In Steam, right-click the game and select Manage → Browse local files to locate the directory containing `left4dead2.exe`.
2. Exit the game and the Host, and make a note of your launch options. Back up the existing `bin/dxvk_d3d9.dll` and `bin/.l4d2bridge` by moving them outside the game directory. If you previously installed DXVK separately in the game's root directory, also move and back up its `d3d9.dll`.
3. Extract the complete package and merge its `bin` folder into the game directory. Make sure the DLL is at `bin/dxvk_d3d9.dll`, rather than inside an extra nested `bin` folder.
4. In the game's Steam properties, set the launch options to `-vulkan -insecure -windowed`, then launch the game through Steam. The Host starts automatically.

#### Verify the installation directory

```text
Left 4 Dead 2/
├── left4dead2.exe
└── bin/
    ├── dxvk_d3d9.dll          # 32-bit client
    └── .l4d2bridge/
        ├── bridge.conf
        ├── L4D2Bridge64.exe   # Default Host
        ├── d3d9vk_x64.dll     # 64-bit Remote DXVK
        ├── L4D2Bridge32.exe   # Optional Host
        └── d3d9vk_x86.dll     # 32-bit Remote DXVK
```

> **Note**　`-insecure` disables VAC-secured mode. We recommend testing offline first. To uninstall, exit the game and the Host, remove only the files installed by this package, and restore your backups and original launch options. Leave the game's other `bin` files intact.

### Common configuration options

Exit the game and the Host before editing `bin/.l4d2bridge/bridge.conf`. Save your changes and restart.

| Goal | Setting | Description |
|---|---|---|
| Switch to 32-bit rendering | `client.testX86Server = True` | Defaults to False. Keep `forceX64Server = True` for either Host architecture |
| Try high-performance command writing | `client.m125Raw = True` | Defaults to False. Writes across threads may cause the game to exit; revert to False if problems occur |
| Adjust device locking | `threadSafetyPolicy = 2` | 0 follows the game, 1 forces locking, and 2 disables locking. Independent of the command-writing option |
| Load local plugins | `server.plugins = True` | Defaults to False. Load only trusted plugins matching the Host architecture |

### Backend and plugins

- **Remote DXVK**　Start with version 2.6.1. For compatibility comparisons, you can select 2.3.1 or 3.2.1 from the matching backend package. Exit the game and the Host before replacing both DLLs as a matched pair. Unmodified upstream DLLs do not contain LDB's receiving interface.
- **Steam**　Enable the in-game overlay in both the Steam client and the game's properties. If you experience issues with invitations or the Workshop, first check whether Shift + Tab opens the overlay, then consult the [bundled guide](README.txt) for troubleshooting.
- **Plugins**　Place 64-bit plugins in `bin/.l4d2bridge/HostPlugins/` and 32-bit plugins in its `x86/` subdirectory. Plugins run with the same permissions as the Host. [Interface documentation](docs/HOST-EXTENSION-V1.md) · [Development headers](plugins/host/)

### Credits and license

Based on [NVIDIA RTX Remix Bridge](https://github.com/NVIDIAGameWorks/dxvk-remix) and [DXVK](https://github.com/doitsujin/dxvk). See the [MIT license](LICENSE) and [third-party notices](THIRD_PARTY.md) for details.

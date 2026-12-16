# L4D2 DXVK Bridge (LDB)

**[下载 v1.3.8 正式版](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v1.3.8)** · [配置指南](docs/CONFIGURATION.md) · [反馈问题](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/new/choose) · [English](#english)

<a id="chinese"></a>

## 项目简介

安装大量高精度模型和纹理 MOD 后，即使电脑仍有空闲内存，《Left 4 Dead 2》的 32 位游戏进程也可能耗尽可用地址空间。LDB 将渲染工作移到独立进程，**为游戏引擎和 MOD 留出更多地址空间**。

游戏和桥接客户端（Client）仍以 32 位运行。默认的 64 位渲染进程（Host）接收 D3D9 命令，交给 DXVK 转为 Vulkan。跨进程通信也有开销，实际帧率取决于地图、MOD 和硬件。

## 下载与安装

| 使用场景 | 下载文件 | 包含内容 |
|---|---|---|
| 首次安装 | `l4d2-bridge-v1.3.8.zip` | 桥接程序、DXVK 2.6.1 和默认配置 |
| 从 v1.3.7 升级 | `l4d2-bridge-patch-v1.3.8.zip` | 仅更新桥接程序，保留配置、DXVK 和 ReShade |

可用发布页的 `SHA256SUMS.txt` 校验压缩包。安装前记下原 Steam 启动选项。

1. 退出游戏和所有 Bridge Host，备份游戏目录下的 `bin/dxvk_d3d9.dll` 和 `bin/.l4d2bridge/`。若根目录另装了 DXVK 的 `d3d9.dll`，先备份并改名。
2. 将压缩包内的 `bin` 合并到 `left4dead2.exe` 所在目录。**Client 和两个 Host 必须一起更新**。完整包会覆盖同名配置和 DXVK 文件。
3. 在 Steam 游戏属性中设置启动选项 `-vulkan -insecure -windowed`，从 Steam 启动游戏。Host 会自动启动。

> [!WARNING]
> `-insecure` 会禁用 VAC 安全模式。建议先离线测试。要恢复 VAC 安全模式，请先还原原始安装和启动选项。

### 核对安装目录

```text
Left 4 Dead 2/
├─ left4dead2.exe
└─ bin/
   ├─ dxvk_d3d9.dll           ← 游戏加载的 32 位 Client
   └─ .l4d2bridge/
      ├─ bridge.conf
      ├─ L4D2Bridge64.exe     ← 默认 Host
      ├─ d3d9vk_x64.dll
      ├─ L4D2Bridge32.exe     ← 可选 Host
      └─ d3d9vk_x86.dll
```

首次启动后进入地图，检查画面和输入。无需单独运行 Host，也不要用普通 DXVK 的 `d3d9.dll` 覆盖 Client。

## 配置与日志

用文本编辑器打开 `bin/.l4d2bridge/bridge.conf`，修改已有配置项，每个键只保留一条有效设置。保存后完整重启游戏和 Host。

| 配置项 | 完整包默认值 | 用途 |
|---|---|---|
| `client.testX86Server` | `False` | 默认使用 x64 Host。改为 `True` 可切换到 x86 Host，渲染端可用地址空间会缩小。 |
| `forceX64Server` | `True` | 选择桥接运行目录。两种 Host 都保留此值。 |
| `client.forceWindowed` | `True` | 让渲染后端使用窗口模式。 |
| `client.pageBlockRetentionPolicy` | `learned-aggressive` | 选择性释放可恢复的资源副本。排查资源恢复问题时可用 `keep` 对照。 |
| `client.ipcBatchSize` | `8` | 控制每批提交的命令数量。建议先保留默认值。 |
| `logLevel` | `Info` | 控制常规日志详细程度。排障时可临时改为 `Debug`。 |

- **其他选项**　DXVK 参数写入单独的 `dxvk.conf`。可选功能见 [L4N 菜单](docs/L4N-BRIDGE-CONTROLS.md)、[ReShade 输入](docs/OVERLAY-INPUT-EXPERIMENT.md) 和 [Steam 覆盖层](config/STEAM-OVERLAY-FIX.conf)。
- **连接中断**　完全退出游戏和 Host 后重新启动。反馈问题时请附上 `L4D2BridgeLogs/<session-guid>/` 中同次运行的日志，并注明显卡、DXVK 版本和复现步骤。
- **回退或卸载**　退出游戏和 Host，移走本次安装的桥接文件，保留其他 MOD，整组恢复备份文件及原启动选项。若改过根目录的 `d3d9.dll` 文件名，也请还原。

## 从源码构建

在 PowerShell 中检出正式版源码。示例将 [DXVK 2.6.1](https://github.com/doitsujin/dxvk/releases/tag/v2.6.1) 解压到 `C:\dxvk-2.6.1`，请按实际位置调整两个 DLL 路径。

```powershell
git clone --branch v1.3.8 --single-branch https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge.git
Set-Location L4D2_Dxvk_32to64_Bridge
python -m pip install meson==1.3.2 ninja==1.11.1.1
./scripts/build_bridge.ps1 -DxvkDll C:/dxvk-2.6.1/x64/d3d9.dll -Dxvk32Dll C:/dxvk-2.6.1/x32/d3d9.dll
```

脚本准备固定版本的上游 Bridge 源码，应用项目补丁，构建 x86 Client 和 x86/x64 Host。工具链与测试步骤见[构建说明](docs/TESTING.md)和[发行版 CI 脚本](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/v1.3.8/.github/workflows/build.yml)。

## 实现流程

1. **加载与启动**　游戏通过 `-vulkan` 加载 `bin/dxvk_d3d9.dll`。Client 启动所选 Host，建立共享内存通道。
2. **转发命令**　Client 用代理对象记录游戏的 D3D9 调用，按顺序提交命令。高频状态设置和绘制调用可走专用路径，其余调用通过通用路径处理。
3. **上传与回收**　Client 将纹理、顶点和索引数据传给 Host。资源完整上传后，Client 可按策略释放部分本地副本。游戏再次需要旧内容时，可从 Host 恢复，期间可能产生等待。
4. **渲染与呈现**　Host 将代理标识映射到实际资源，调用对应位数的 DXVK，由 Vulkan 驱动提交给 GPU 并呈现画面。

[技术架构](docs/ARCHITECTURE.md) · [API 与 ABI](docs/API.md)

## English

LDB routes Direct3D 9 calls from 32-bit Left 4 Dead 2 to a separate host running DXVK. The default 64-bit host gives rendering resources more address space. This leaves more of the game’s limited address space available for the engine and mods.

Download the [v1.3.8 release](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/releases/tag/v1.3.8). Use the full ZIP for a new install or the patch ZIP to upgrade from v1.3.7. Close the game and all hosts, back up `bin/dxvk_d3d9.dll` and `bin/.l4d2bridge/`, then merge the entire `bin` folder into the game directory. Rename any existing DXVK `d3d9.dll` in the game root first.

Launch through Steam with `-vulkan -insecure -windowed`. **This disables VAC secure mode.** Test offline and restore the original files and launch options before returning to secure play.

### Configuration and logs

Edit `bin/.l4d2bridge/bridge.conf` and restart the game and host. Keep `forceX64Server=True` for both hosts. Set `client.testX86Server=False` for x64 or `True` for x86. The default memory policy is `learned-aggressive` and the command batch size is 8. DXVK settings belong in `dxvk.conf`.

For troubleshooting, collect both logs from the same `L4D2BridgeLogs/<session-guid>/` folder. Include your GPU, host architecture, DXVK version and steps to reproduce. To uninstall, close both processes and restore the backed-up files and Steam launch options.

### Build and implementation

Use the [PowerShell commands above](#从源码构建) with the x64 and x32 DLLs from DXVK 2.6.1. The build script prepares the pinned upstream Bridge source and applies the project patch.

The client sends ordered D3D9 commands and resource uploads through shared memory. The host resolves resource handles and renders through DXVK and Vulkan. The client can release selected local copies after upload and recover their contents from the host when needed.

## Credits / 署名与归属

> All newly added implementation code in this fork was generated by OpenAI Codex from prompts and specifications provided by yeyunyyds.

需求、规格和实机验证由 [yeyunyyds](https://github.com/yeyunyyds) 提供。生成声明仅适用于本项目新增实现，不适用于保留的上游代码。Requirements, specifications and hardware validation were provided by yeyunyyds; upstream code remains credited to its original authors.

| 来源 / Source | 原作者与用途 / Authors and role | 许可 / License |
| --- | --- | --- |
| [NVIDIA RTX Remix Bridge / dxvk-remix](https://github.com/NVIDIAGameWorks/dxvk-remix) | NVIDIA CORPORATION & AFFILIATES and contributors; Bridge proxies, IPC, window/lifecycle foundation | Bridge MIT and original bundled notices |
| [DXVK](https://github.com/doitsujin/dxvk) | Philip Rebohle, Joshua Ashton, Robin Kertels, Jeffrey Ellison and contributors; D3D9 → Vulkan | zlib/libpng |
| [Microsoft Detours](https://github.com/microsoft/Detours) | Microsoft Corporation and contributors; API hooks | MIT |
| [Tracy](https://github.com/wolfpld/tracy) | Bartosz Taudul and contributors; upstream profiling component | BSD-3-Clause |
| [TXVK](https://github.com/tianxiaols/TXVK) | tianxiaols / TXVK contributors; public documentation/binary analysis reference, no custom code copied or binaries redistributed | Closed source; current TXVK license reserves all rights; reference only |
| [ReShade 6.0.1 / 6.8.0](https://github.com/crosire/reshade) | Patrick Mours; public addon ABI and input behavior reference, no SDK implementation or DLL redistributed | SDK: BSD-3-Clause OR MIT |
| L4N plugin SDK v2 | User-provided official interface header; preserved verbatim, optional HUD controls | License unspecified in supplied header; not relicensed as MIT |
| L4D2 / Steam | Valve; game/platform, not distributed here | Valve's terms |

保留全部原作者版权与许可；完整清单见 [THIRD_PARTY.md](THIRD_PARTY.md) 与 `licenses/`。Preserve all upstream notices; third-party code is not claimed as original fork work.

## MIT License

本项目新增代码和修改采用 **MIT License**，Copyright © 2026 yeyunyyds，全文见 [LICENSE](LICENSE)。原代码继续遵循原许可证；本项目 MIT 不重新授权 DXVK、Tracy、游戏或显卡驱动。

New fork implementation and modifications are released under MIT, Copyright © 2026 yeyunyyds. Original upstream code retains its own copyrights/licenses; the project's MIT license does not relicense third-party components. Preserve the original notices when redistributing.

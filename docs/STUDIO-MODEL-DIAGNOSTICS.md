# v1.3.3 StudioRender 诊断与持久化菜单测试版

本分支在正式 v1.3.3 与可选 L4N Native HUD 的基础上加入模型构建崩溃归因。它不修改模型数据、不跳过异常，也不修改正式 `VERSION`、Tag 或 Release。

## 使用

三个 Bridge 文件必须来自同一构建：

- `bin/dxvk_d3d9.dll`
- `bin/.l4d2bridge/L4D2Bridge32.exe`
- `bin/.l4d2bridge/L4D2Bridge64.exe`

L4N 菜单插件安装到 `bin/neko/plugins/L4D2BridgePlugin.dll`。它把用户调整后的菜单坐标写入同目录的 `L4D2BridgePlugin.ini`。没有保存坐标时，菜单默认位于屏幕左侧、垂直中心略偏上。插件仍不读取或捕获鼠标。

模型诊断默认关闭。复现崩溃前在现有 `bin/.l4d2bridge/bridge.conf` 中加入：

```ini
client.studioModelDiagnostics = True
```

重启游戏后，先在 `bridge32.log` 确认出现 `studio_model status=installed`。异常报告应包含 `studio_model kind=active`；名称来自进入 Hook 时复制到 TLS 的 `studiohdr.name[64]`，报告阶段不会读取模型指针。

## 支持的 StudioRender 文件

只接受下列经过实际文件审计的 x86 文件。加载后的完整 `.text`、PE 身份、虚表槽与入口必须同时匹配；其他文件会拒绝安装。

| 变体 | SHA-256 | SizeOfImage |
| --- | --- | ---: |
| ThinFlex | `03964dedcf8b7f4ebde24cd3d0738873d37c075a7a9b313dad001bb937f9d1b6` | `0x653000` |
| Valve | `3f5f5b0f539e8ad22bcfc4381be41571257c0c29e8061057682f9b8525ca7b85` | `0x453000` |
| Valve-new（用户 2026-11-24 / 12-05 样本） | `a7efe8304d0e0bb5cfa87193d234670ea59ead1323d43a10da60b2fbd6f65d14` | `0x453000` |

三者具有相同的已审计模型入口 ABI、`CStudioRenderContext` 虚表槽和已确认调用链：

```text
LoadModel 0x69cd0
  0x69e36 -> 0x69b00
  0x69c62 -> 0x69950
  0x69a32 -> 0x69560
  0x696f2 -> 0x68890
  fault 0x6896f: movss xmm6, dword ptr [eax]
```

ThinFlex 文件额外包含 `.cflex` 虚拟节并修改五处 flex 常量；这些差异不在 Hook 入口和模型追踪 ABI 内。实现仍按完整文件哈希选择各自的映像尺寸和代码验证，不进行特征扫描。

## v1.3.6 内部实验：新版身份修正

两个用户样本 `studiorender(6).dll` / `studiorender(8).dll` SHA-256 一致，文件长度 634672，PE32/I386，映像尺寸 0x453000，PE 时间戳 0x6af27334。与旧 Valve 样本相比，LoadModel 及三级 mesh helper 范围逐字节一致，末级 vertex helper 有变化；调用边、虚表槽、RTTI、两个 ret 0x0c、名称偏移及原故障指令的字节均已静态核对。相同故障指令不代表相同崩溃原因。未放宽完整文件哈希、重定位后完整 .text 和虚表验证，不新增 Hook。

新版 DLL 不提交到仓库。原双样本 CI 保留；后续可用 `scripts/test_studio_model_diagnostics.ps1 -AdditionalStudioReference <实际 DLL 路径>` 增加新版静态检查与 native 映像测试。本次仅静态检查和源码修正，未编译或运行 native 测试。

## 边界

- Hook 只覆盖安装后经已验证虚表槽进入的 `LoadModel`。
- 当前 LOD 在该入口无法可靠取得，报告为 `unknown`。
- 模型头不可读或名称为空时只能记录状态和已复制的指针数值。
- 开启时每次模型构建会增加有界复制、TLS 更新和 begin/end 日志；正常逐帧绘制不经过该 Hook。
- 关闭时不安装 Hook、不分配模型 TLS，也没有周期扫描。

Windows CI 必须同时完成双文件静态审计、双映像加载校验、x86 Hook ABI/TLS/异常测试、三端 Release 构建、L4N x86 插件构建以及既有回归测试。游戏实机结果仍需单独记录。

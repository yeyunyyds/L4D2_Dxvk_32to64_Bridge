# LDB v1.3.8 正式版 — PSCS Native

**版本状态：正式发布。** v1.3.8 在 v1.3.7 的基础上引入 C19 PSCS Native 命令快路径，主要目标是降低复杂场景的 Client → Host 命令处理开销。它不更换 DXVK 后端、不加入 Remote-DXVK 研究分支，也不改变游戏玩法。

## 本版更新

- 将八项高频 D3D9 命令转为 Native typed 提交和 Host 快速分发：SetRenderState、SetStreamSource、SetSamplerState、SetIndices、SetVertexShader、SetPixelShader、DrawPrimitive、DrawIndexedPrimitive。
- 保留顺序约束、原通用命令处理、上传资源 lease 与回复语义；其余 API 不强行进入 Native。
- 延续 C19 Host 512 次接收自旋和 Client 128 次自旋，默认 IPC 批量保持 **C8**；不自动切换 C32。
- 保留 v1.3.7 的资源管理、ReShade/Steam Overlay 适配、R3 状态去重和 R4 Shader Constant batching 等已有行为。L4N 菜单插件无需随着三件套更新；原 v1.3.7 插件可继续使用。本次不发布内容未变化却重新标号的插件附件。
- 保留既有标准 x86 Client → x64/x86 Host → DXVK 架构；不引入新的后端、更改 ReShade 或插件加载方式。

## 性能与验证

完整 x86/x64 Release 构建、启动时序、跨进程 IPC、Native/Generic/Upload 混合回退、文件身份与 SHA-256 校验已通过 CI。此前同源 Native RC1 通过约 17 分钟游戏实机，没有报告运行期间的崩溃或渲染失效。

同日、相同 76 项 Bridge 配置的单次高模群怪开灯截图中，v1.3.7 C8 与 Native RC1 C8 的均值分别是 **35 FPS 与 38 FPS**，1% Low 是 **30 与 34 FPS**；空屏均值是 229 与 224 FPS。**这些是单次场景截图，性能收益未获得多次严格配对的统计证明，不承诺任何硬件、MOD 或场景都有提升。** 新的正式打包构建身份也不是原 RC1 的同一组二进制字节。

本次主要作为**功能稳定、收益待更多用户反馈验证**的正式更新。若遇到掉帧、特定 MOD 兼容性变化或黑屏，欢迎附上相同地图/画质/MOD 下的 v1.3.7 对照、C8/C32 配置、FPS 与 Low、Client/Host 日志反馈至 [GitHub Issues](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/new/choose)。请勿把截图上的即时毫秒数当作 P99 帧时间。

## 下载和安装

- **升级补丁：** `l4d2-bridge-patch-v1.3.8.zip`。适用于已安装 v1.3.7 的用户，只有三个匹配的 Bridge 文件；**不覆盖**已有 DXVK、ReShade、`bridge.conf`、L4N、资源数据库。
- **完整安装包：** `l4d2-bridge-v1.3.8.zip`。包含新的三件套、沿用 v1.3.7 发布版未修改的官方 DXVK 2.6.1 双架构后端和默认配置，适合首次安装；**升级用户不要用完整包直接覆盖自定义配置**。
- **SHA256SUMS.txt：** 包含以上两个 ZIP 的 SHA-256，另有包内 BUILD-INFO.json / SHA256.json 校验构建身份和 Bridge 文件。

三个 Bridge 文件必须**同时**升级：
`bin/dxvk_d3d9.dll`、`bin/.l4d2bridge/L4D2Bridge64.exe`、`bin/.l4d2bridge/L4D2Bridge32.exe`。

安装前关闭游戏及全部 Bridge Host，备份原三件套，合并补丁 `bin` 到游戏目录。原 `client.ipcBatchSize=8` 无需改变；如之前使用其他批量设置，本次默认不强制覆盖。建议先离线 `-insecure` 启动测试；不作 VAC 安全保证。如异常或明显性能回退，关闭游戏并将三个文件**整组**恢复为 v1.3.7。

## 已知情况

- 某些主动退出时出现 `0xc0000005`，历史 v1.3.7 亦曾观察到相似 `necola.dll` 偏移。**本版未修复，也不保证根因相同。**
- 极小 DXT1 纹理创建失败（1×1，`0x8876086c`）在 v1.3.7 和 Native 测试日志中均被观察到，暂不归因于本版，也不在本次修复范围。
- 性能收益随场景、模型、光照、驱动、CPU/GPU 负载及 DXVK 版本变化；发布后根据用户的可复现反馈决定后续优化和修复方向。

**源码：** 此次正式 Release 的 tag `v1.3.8` 指向实际构建源码。该版本的 PSCS Native 性能路径来自经过 RC1 实机验证的 C19 源码，新增发布工作流仅做版本与构建身份、完整/补丁包的归档和验证。

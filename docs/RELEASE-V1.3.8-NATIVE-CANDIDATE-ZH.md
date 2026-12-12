# LDB v1.3.8 Native — 预备发布说明（尚未正式发布）

**定位：** 以 C19 Native 作为 v1.3.8 的正式候选技术基线，重点减轻复杂场景的跨进程渲染命令负担；保持已有 DXVK、插件、ReShade、游戏运行模式及安装配置。此文档属于 `release/v1.3.8-staging`，不是正式 Release 公告。

## 主要变化

- **Native 热路径：** 对 `SetRenderState`、`SetStreamSource`、`SetSamplerState`、`SetIndices`、`SetVertexShader`、`SetPixelShader`、`DrawPrimitive`、`DrawIndexedPrimitive` 共八类指令，减少旧 Command 对象及通用封包/反序列化的部分开销。
- **回退兼容：** 所有未覆盖指令、回复以及 Upload lease 保留原有次序与生命周期；本版不做 DXVK 直连、更不替换图形后端。
- **调度：** 保留 C19 Host 收包主动自旋 512、Client 自旋 128；默认 `client.ipcBatchSize=8`，不自动改为 C32。
- **性能目标：** 优先减少高模群怪与手电筒开启时的掉帧。空屏 FPS 属次要观察项。
- **功能保持：** v1.3.7 原有 ReShade 适配、页面块/GC、Steam Overlay、输入、L4N SDK v2、R3 去重及 R4 inline Shader Constant batching 等机制未在 Native 收敛过程中重写。

## 实测证据

2026-12-11 PST，相邻两次实机会话中的 76 项已解析 Bridge 配置一致；日志确认 v1.3.7 与 Native RC1 各自匹配的 Client/Host 构建身份，均使用 C8 和 x64 Host。RC1 运行约 17 分钟，正常清理结束。

| 场景及指标 | v1.3.7 C8 | v1.3.8 Native RC1 C8 | 变化 |
| --- | ---: | ---: | ---: |
| 空屏均值 | 229 FPS | 224 FPS | -2.2% |
| 群怪关灯均值 | 48 FPS | 50 FPS | +4.2% |
| **群怪开灯均值** | **35 FPS** | **38 FPS** | **+8.6%** |
| 群怪开灯 1% Low | 30 FPS | 34 FPS | +13.3% |
| 群怪开灯 0.1% Low | 24 FPS | 30 FPS | +25.0% |

**限制：** 上表是每场景一轮截图均值，不是三组配对测量，未提供独立 P99 帧时间。不得宣称全设备、全 MOD 场景保证 +8.6%，也不能把历史 31 FPS 基线套入同日对照。详见 [RC1 首测](field-tests/2026-12-11-v138-native-rc1-c8-first-pass.md)与[同日对照](field-tests/2026-12-11-v137-c8-rc1-c8-same-day-ab.md)。

## 已知问题与处理范围

- **退出时 `0xc0000005`**：在正式版 v1.3.7 日志中也有相同 `necola.dll` 偏移特征；暂不修复、只记录，不能据此断言底层原因一致。
- **1×1 DXT1 纹理创建失败**：两版均出现，尚无证据属于 Native 新回归；本版不修。
- 若出现**游戏运行期间**渲染缺失、花屏/黑屏、UID/IPC 故障、资源错误、实际高压严重退化，则仍应撤回候选，不能以退出异常豁免覆盖。

## 安装和回退

候选采用三件套补丁形式，必须同时更新 `bin/dxvk_d3d9.dll`、`bin/.l4d2bridge/L4D2Bridge64.exe`、`bin/.l4d2bridge/L4D2Bridge32.exe`，禁止只混装一个文件。保持现有 `bridge.conf`、DXVK x64/x86 后端、ReShade、L4N 插件、资源保留数据库。安装前退出游戏及 Host，备份全部三个文件；故障时整组回退。只建议离线 `-insecure` 环境测试，不承诺 VAC 安全性。

暂存 CI 生成 `l4d2-bridge-patch-v1.3.8-native-staging.zip`，其构建 ID 带 `staging`，只供最终打包验证；不得重命名冒充已发布正式版。正式版仍需对仓库 `VERSION=1.3.8`、README/CHANGELOG 与完整包、插件的版本标签进行统一处理；目前 **main 与 v1.3.7 均未改动**。

## 发布判定

代码路线已经定案：C19 Native 收敛，不合并 Remote-DXVK 激进研究改动。RC1 CI 已通过；暂存 CI 必须再次确认所有二进制/包件一致性。现有实机数据支持高压优化的方向与功能可用性，但并非严格统计证明。经所有者最终审核后，方可将暂存版本转为正式 v1.3.8 发布；不自动创建 Tag 或 GitHub Release。

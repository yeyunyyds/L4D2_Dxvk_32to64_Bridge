# M92 — 官方 2.6.1 M88 ↔ M89 单变量 v5 前缀预检成本核验

中枢 2026-12-12 第二阶段安排：M92 只检查 M89 的有界 Header 预筛选，M90 真实用户游戏包永远不自动替换。完整问题是：**Shader-v5 无常量前缀是否免除重复 Host map 查找？同负载下整段 Host CPU 净收益是否实际成立？**

## 锁定版本与真实执行证据

- 原始 M88 quiet Host：真实 Windows x86 Client → x64 Host → 官方 DXVK 2.6.1 [CI #48964009832 成功](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964009832)，源 SHA `19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d`。
- 仅增加 M89 Header fast gate：真实 Windows x86 → x64 → 同一官方 DXVK 2.6.1 [CI #48964866494 成功](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964866494)，SHA `580d5f1e3c7a54af3b4d922ebf62968df78f6712`。
- 两套真实 CI 都使用 S1/S3 的相同 **官方 2.6.1 DLL SHA256 `21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`**，不是改版 3.2.1。实际四个 Host Native 接收器 8 帧像素/Reset/UID、M75 与 M85 v3/v4/v5 统计需相等；不能把构建成功替代真实两进程。
- M92 工作流下载**上述已绿色的原始制品**，不重复进行昂贵的 DXVK 全量构建。校验两个原始 `source_hashes` 除 `server/main.cpp` 和 M89 新头文件外均相同；如果 Client 或其他 Host 文件发生源码漂移直接失败。

## M92 独立 x64 MSVC 前缀对照

用**相同已审查的源码头文件** `ldb_m80::build`、`ldb_m74::build`、`ldb_m89::eligible`，编译一个 Windows x64 Host 预检局部试验，不需要额外游戏实机。

- 四种 Native 命令序列：Shader-v5 Float4+Draw 与不含 Float4 的 Texture-v4+Draw，各分 sparse / dense 两种已知资源引用。
- 原始逻辑 `M80::build → 失败时 M74::build` 与候选 `M89::eligible && M80::build → 失败时 M74::build` 在同一进程内逆序 AB/BA 六次，每次 6000 个相同包，CPU 微秒、实际 map.find 次数与输出引用签名单独保存。
- **预期资源查询**：无 Float4 的前缀原始搜索两次、M89 一次；有 Float4 的前缀二者都只做一次真实资源查询，但 M89 增加一遍 Header 扫描。两个方向都有成本，不能只挑无 Float4 的收益。
- 每条试验的资源引用、是否命中 v5、状态签名必须相同；不允许修改原 Shader v5 接收器、HRESULT/UID 或跨进程协议。
- 配对 CPU 数值只描述**局部 Host 预检 QPC 墙钟时间**；严格设 `whole_host_cpu_us=null`、`game_p99_ms=null` 和 `performance_promotion_allowed=false`。工作流不会因为合成 CPU 正收益自动把 M89 交给用户测试。

## 仍需的 M92 完整净收益证据

本独立局部试验只解决“重复查找是存在且可避免的吗？”；**尚不能直接证明真实游戏中多少原始批次命中/不命中 M89，整段 Host CPU 改善，或者开灯 P99 改善**。实际 M90 v5 曾有 11,194,597 个 Shader-v5 Direct Draw 和大量 v4/fallback 工作，但这些 Draw 计数**不能**被当作原始 Native prefix 命中比例。

只有补齐相同构建、仅切一项性能开关、真实 Host 总 CPU/队列耗时并有 S4 独立有效性判断，M96 才能考虑纳入此优化。任何收益不稳定、命中极低、真正 Host 成本无净改善或状态/资源退化，均留在独立研究分支并停止推广。

请不要重复 M86 逐 Draw 日志错误版的 FPS 测试。M91 已归档的首次进图崩、退出执行 AV、1×1 DXT1 失败是独立稳定性项目，不在这个性能变体中偷偷修复或忽略。
# M91 · M90 原始实机基线冻结与稳定性独立归档

**中枢新调度：** [Issue #20 · 2026-12-12 11:11:23 UTC](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20#issuecomment-7650516061)。本分支只归档、审核与做离线证据验证；**绝不修改原始 M90 实验包、Client/Host/DXVK、游戏脚本、稳定版或 Shader/Texture 热路径**。

## 原始输入与源锁

本目录的 `m91-frozen-field-index.json` 来自**本项目用户在对话中上传的五份原始 ZIP，包含六次实际会话**。每份 ZIP 都按当次文件**实际 SHA256**校验，未把包含本地路径和模块清单的原始日志上传公开仓库。

- M90 研究原始源码分支：`research/ipc3-m90-quiet-field-261@5bee70c15811ba34902cd83eaec3d8dbd329a0cf`。
- M88 无逐 Draw 日志的实际二进制源码：`19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d`，实际 x86 Client→x64 Host→官方 2.6.1 DXVK、8 帧/Reset/Draw 完整验证 [CI #48964009832](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964009832)。
- M90 完整实验包 [CI #48964711709](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964711709)，artifact **#16613191354**，内层 ZIP SHA256 `f3246e7e8fbf2312119135060be6c96ae8df5e9d8c354376349ddb9e06c74585`，官方 DXVK DLL SHA256 `21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`。
- **A 的两个实际会话属于 M86**，build `ldb-pscs-c53-host+9d5167ec39e2df3b`；**M90 C 与 v5 同属另一 build** `ldb-pscs-c53-host+1f5d9b3893edf05b`。**从未取得 M90 A 的实机计时会话；禁止以旧 A 200/50/34 当作严格匹配的 M90 A 对照。**

## 已收集的实机结果与限制

| 游戏场景（用户约值 FPS）| 原始 A (M86) | 旧 C (M86) | 旧 v5 (M86) | 新 C (M90) | 新 v5 (M90) |
|---|---:|---:|---:|---:|---:|
| 空屏 | 200 | 100 | 120 | 177 | 201 |
| 尸潮关灯 | 50 | 10 | 40 | 46 | 51 |
| 尸潮开灯 | 34 | 5 | 8 | 33 | 37 |

这里没有原始 PresentMon 显示帧 CSV、场景边界、5 组 AB/BA 或采样损失校准。**真实呈现 P99、每分钟长帧数、可重复净收益均为 `null`，不可从 FPS 三个数推算。** M90 C/v5 性能恢复强烈支持旧 M74 逐 Draw 日志是严重回退成因；不等于证明 Direct/Shader-v5 的固有性能改善。

**路由证据：** 在 M90 C 真实游戏中，M75 记录 28,590,632 Direct Draw，但计时模式 M85 不启用，所以 v4 确切 subtype **未知**；不得把独立八帧合成验证得出的 v4 subtype 套用到这次真实游戏。M90 v5 有独立 M80 11,194,597 Shader-v5 Direct Draw + 25,347,883 Float4 records。M90 两个会话逐 Draw M74 日志均为零。

## 独立稳定性清单（不与性能优化混算）

| 问题 | 已知复现范围 | 当前可确认范围 | 仍缺证据 |
|---|---|---|---|
| **M86 A 进图崩** | 用户报告首次 A 进图时 KERNELBASE+偏移异常；第二次 A 能正常游戏 | 首次 ZIP 有完整 Host M75 退出摘要，但它**不证明**游戏成功进图；首次未提供可对应的 Client faulting-stack | 真实异常代码/偏移/故障线程栈、是否可用同一安装重复复现 |
| **退出执行 AV** | 旧 M86 v5 与新 M90 C 的两份真实 `exception-client.txt` | 均为 x86 `0xC0000005` execute 到 `0x000104b0`；最佳努力栈含 `necola.dll` 的 `+0x1512d1/+0x1513b3`；新 M90 C 中 Host 先正常关闭 | 是否同一调用链、实际跳转目标为何失效、与 Bridge/外部插件关系、可靠复现和完整调试栈。**不等于已确定 necola 或 KERNELBASE 为根因** |
| **1×1 DXT1 `D3DERR_INVALIDCALL`** | M86 A 第二次、旧 C、旧 v5、新 M90 C 与 v5 均各出现一次；首个 A ZIP 无记录 | 宽高 1×1、DXT1 `0x31545844`、Pool 1、HRESULT `0x8876086c`；之后继续运行 | 是否为游戏本身发出无效组合、原生 DXVK/稳定 LDB 的同输入行为、是否有任何帧可观察差异 |

以上问题分别编号追踪，**不允许一个性能补丁暗中“顺便修复”并一起宣称稳定性通过**。M90 v5 本次未发现 Client fault dump，不表示所有退出路径稳定。

## 可重复离线审查（仅本地，不上传原始 ZIP）

~~~sh
python scripts/m91_audit_original_game_sessions.py \
  --index docs/field-tests/2026-12-12-m91/m91-frozen-field-index.json \
  --archive-dir /path/to/original-user-zips \
  --out local-m91-audited.json
~~~

原始五份 ZIP 完整放入指定目录。脚本逐个按 SHA 对照，**以流读取**旧 C 89 MB 的 Host 日志，校验六个 Session GUID、Client/Host PID 和同会话构建 ID、A/C/v5 配置、M75 Draw/UID/Reset、M74 逐 Draw 计数、DTX1 与原始故障模块偏移。输出**只含去路径聚合量**，而且 M86 A 与 M90 C/v5 的不匹配基线会被标记为不具备配对收益资格。

## M 下一行动与中枢接口

1. **M91**：本归档、稳定性问题分别定位；不要因为 Host 正常退出而关闭首次 A crash，也不要只根据 `necola.dll` 栈推断根因。
2. **M92**：同源官方 DXVK 2.6.1、M88 quiet 基线，**只增 M89 Host fast gate**；在相同真实 x86→x64 合成负载上报告正确性、命中率与 Host CPU 成本，观察器开销单独标注，不引用上表 FPS 算 M89 收益。
3. **M96**：仅接入证实净收益或必要的正确性修复，可独立关闭/撤销。S2、S3、S4 已交付的离线工具优先组成**测量侧模块**，不替换原始 M90 游戏二进制。无需让用户重复上一轮简单 FPS 三段。

中枢摘要遵守 [计划 2.0](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/experimental/ipc-3.0-pscs/docs/IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md)，每条结论明确独立构建、合成双进程、真实游戏与实际收益的证据级别。
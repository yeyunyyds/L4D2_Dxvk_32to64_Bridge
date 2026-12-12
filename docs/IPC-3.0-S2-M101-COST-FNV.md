# S2 M101 — x86 Client 直接写入成本与 FNV 写读回实验

**2026-12-12，实验隔离，默认禁用。** 本分支仅探索 CPU 成本和一次写入时的增量校验策略；不是已经接入游戏旧 PSCS 的性能数据，不能据此发布 FPS 增益或改变 M105 默认路径。源代码须通过独立 CI，所有 M90/M99、稳定版和 M100 v1 线上格式保持不动。

## 独立源码和比较边界

- **A — 真正原始 Writer**：每个 CI job 从原 [S2 PR #69](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/69) 锁定提交 `44d7356d98e5e92e24b372b8bfe3e10f67bd67c3` 的 `m101_direct_writer.h` 导出原始字节，通过 Git blob SHA `7f19b983a0332e611199b60f849703bcc5d275d2` 验证，然后仅做 C++ namespace token rename 供同一测试 TU 并列编译。**A 不包含任何实验模式分支，也不重写原实现。**
- **B1 — 逐字节融合实验（已否决）**：`HashPolicy::FusedSourceCopy` 逐字节对共享区存储并同步更新 FNV，结果 x86 严重退化。**B2 — bulk memcpy + 来源哈希（当前验证）**：只在同时定义 `LDB_M101_FUSED_HASH_EXPERIMENT` 且显式传入 `HashPolicy::CopyThenSourceHash` 时启用，先保留优化过的原 `memcpy` 向最终共享 Span 写入，再从原始调用数据源计算 FNV（不重新读取 shared span），不生成第二个全量包。M100 原始格式、边界检查、UID 和接收端实际共享字节 FNV 不变。
- B2 的 Consumer 仍以**收到的实际共享字节**做原 M100 `decodeOnce` 及 FNV 校验，坏数据仍在任何 setter/draw 生效之前拒绝。B2 的 Client 来源哈希不再充当自身的写后读回，因此写入出错会推迟至接收方发现；这不是对共享字节正确性的预先证明，更不能消除源 UID 授权和租约检查。
- A/B2 在每一场景 48 个不同的 header/lease/UID/资源样本上逐字节比对最终块的完整 FNV 指纹与实际 M100 receiver 解码，包含原始 304 B 单 Draw 样本。数据完全相同才运行 CPU 配对。

## 预先固定的成本门禁

Linux GCC `-O2 -Wall -Wextra -Werror`、Windows MSVC 真 x86/x64 `/O2 /W4 /WX`；线程 CPU 时间（Linux `CLOCK_THREAD_CPUTIME_ID` ns；Windows `QueryThreadCycleTime` cycles）与耗时墙钟（辅助），**不同操作系统或机器的值不可互相作绝对对照**。

按单块 1/2/4/8 Draw × 资源固定/资源 churn 各 8 档。每档独立预热；**2 次 A/A 平衡对照，6 次 A/B/B/A 配对**，每一运行 1,000 blocks；每档 6 次配对 CPU % 改变按中位数裁决，B2 至少 5/6 配对更快且中位改善超过 `max(5%,2×A/A 最大噪声)` 才能标记 `research_candidate`。即便出现此状态，也仅允许**下一步进一步测试**，不是自动启用/合入/上机。

`writer.begin/append/seal/publish` 和 B2 编译模块的完整 Client 本地 CPU 都计入配对。Benchmark 的 publish callback 是单进程合法长度 mock；**不计游戏真实旧 PSCS credit/wait/原锁争用/原 Host queue/UID receipt、DXVK/S3/GPU**。静态计数单列写入字节、源值 memcpy 字节、FNV 输入字节、实际 shared readback 字节、封块后再次扫描字节、发布次数。单项校验、复制、FNV 的 CPU 尚未完全通过生产 Writer 原锁内分段计时归因，不能从整体差值直接说某阶段省了多少。每千 Draw 是实验 Writer 本地 CPU，不是整链 CPU，也不是 P99。

| 单块 Draw | 最终共享块 | 内容/记录区 | 源 API 值复制 | A 的写后 FNV 共享读 | B 的写后 FNV 共享读 |
|---:|---:|---:|---:|---:|---:|
| 1 | 304 B | 224 B | 128 B | 224 B | 0 B |
| 2 | 528 B | 448 B | 256 B | 448 B | 0 B |
| 4 | 976 B | 896 B | 512 B | 896 B | 0 B |
| 8 | 1872 B | 1792 B | 1024 B | 1792 B | 0 B |

**不能把 224B 哈希读取直接算成 224B 复制**；B2 的 FNV 输入字节数仍为相同的 224B/Draw，且仍有 Client 来源字节读取。A/B2 每个首块存在固定的 80B 块头成本。M100/Receiver 的 FNV 仍然读取实际 payload。

## 真实运行时接线边界

S2 的此优化若离线确有收益，仍需 M 在原 **Native + C53** 的 Writer mutex 和原 allocator queue 中验证**真实来源** UID receipt（slot+generation/leaseId/stream/epoch/blockOrdinal/firstLogicalOrdinal+UID 序列）；旧 `s_cmdUID` 不能用 `firstSequence+i` 推导。有 Query/StateBlock/Lock/Present/Reset 或错误能力时由原控制通道 flush/barrier，未发布才可回退；发布不明不得 replay。完整路径 source-lock、真原锁等待、失败通知、超时/断开、原资源生命周期和 live game batch histogram 均由 M105 统一验证，S4 负责同路噪声审计。**目前原游戏运行路径仍未证明接线完成，禁用实验模式。**

## 首轮 B1 结果（明确否决，而非代码故障）

[真正锁定原始 A 的三平台 CI #49041735255](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041735255) **PASS**；B1 逐字节融合在 Windows MSVC Release **x86 8/8 场景全部退化 +100%～123% CPU/1000 Draw**，每档 0/6 ABBA 优胜，判定 `no_proven_gain`。Windows x64 和 Linux 部分档虽有所改善，但 x86 为目标 Client 架构，因此 B1 **不准继续集成或默认启用**。

B2 是与 B1 不同的候选，在拿到独立 CI 的 x86/x64/Linux 源码锁定配对测量、完整字节一致性及噪声门槛前，**不作收益预测**，也不修改 M 已导入的 PR #69 版本。

## 第二轮 B2 结果（否决）与 B3 下一步

[MSVC x86/x64 + Linux CI #49041871486 全绿](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041871486)，锁定原始 Writer；B2 保留块状 `memcpy` 但随后从输入数据计算 FNV。Windows **x86 全 8 档仍退化约 +100%～126%**，6/6 配对无一次胜出。Windows x64 部分较快，Linux 近乎持平，目标平台 x86 明确不满足成本门禁：**B2 不集成**。

B3 为诊断 x86 MSVC 的编译器分支影响，增设**纯编译期开关** `LDB_M101_STATIC_SOURCE_HASH_EXPERIMENT`，A 仍为独立锁定的原始 blob，B3 在编译阶段确定 `memcpy + source FNV`，不保留每条记录的 HashPolicy 条件跳转。即使 x86 因此转正，也仍需真实共享映射/原 Writer mutex/UID receipt 和处理延迟测量，不能仅用此独立夹具做默认启用决定。

## 第三轮 B3 原始源锁定结果（最终决策）

三平台 GCC/Linux + MSVC Windows **x86 + x64 均编译与执行 SUCCESS**：[CI #49041991958](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041991958)，B3 C++ 源提交 `42a900ddccfdeb1c34e91139510448a56bcccd03`，A 原始源码 blob 仍为 `7f19b983a0332e611199b60f849703bcc5d275d2`。严格验证同一 48 组输入的完整共享字节、M100 envelope 和一次完整 decode，原始 304B 布局不变。

| 单块 Draw | Win x86 稳态 A CPU 周期/千 Draw | Win x86 B3 CPU 周期/千 Draw | x86 B3 相对 A（固定 / churn） |
|---:|---:|---:|---:|
| 1 | 652,115 | 690,406 | **+5.96% / +5.72%** |
| 2 | 588,968 | 613,662 | **+4.18% / +4.74%** |
| 4 | 555,528 | 580,092 | **+4.46% / +4.57%** |
| 8 | 539,992 | 563,608 | **+4.36% / +4.52%** |

*表中 A/B3 CPU 周期列为固定资源输入的中位结果；百分数同时包含固定资源 / churn 两类。每档均为 6 组 A/B/B/A 的配对中位数，x86 8/8 均 `no_proven_gain`，没有一个场景的 B3 获得 5/6 胜出。*

相同 CI 中，Windows x64 的 B3 离线 CPU 下降约 13%–25%，Linux x64 约 5%–9%（个别场景未超过 5% 的预注册门槛）。**二者均不能推翻目标 x86 的反向结论。**

**工程决策：停止 S2 的 FNV 输入地址/写入融合微优化，不合入 M101 原始 Writer，也不在 M105 原 PSCS 上启用任何 B1/B2/B3。** 现有读回校验方式仍为基线；保留本研究 PR 和 CI 以供日后做代码生成分析。由于消除运行时分支令 x86 退化从 >100% 收敛到约 4%–6%，有明确编译器代码生成效应，不能将 B1/B2 劣势直接推为 FNV 算法复杂度的结论。只用 x86 机器上**真实旧 writer mutex/credit/UID receipt**的 CPU 配对测量，才有理由考虑另一种完全不同的策略。

### 下一优先级：真正有可能解释高压落差的 S2/主节点接点

1. **M 负责真实旧 PSCS 源内接线**（不是本研究 mock）：在旧 UID 分配锁之内授权 `slotIndex, leaseGeneration, leaseId, deviceEpoch, streamId, blockSequence, firstLogicalOrdinal, recordCount, UID[recordCount]` 的有序 receipt；控制命令屏障仍属于原 PSCS 有序队列。不得额外创建平行 UID/无序队列，不跨进程传指针或 callback。
2. **S2 提供成本字段与对照方法**：按同一提交/输入、A/A/ABBA 配对记录旧 writer 实际每千 Draw CPU、记录检查次数/周期、最终 shared bytes、源 payload bytes、FNV hash read CPU、授信/封块/Release publish CPU、原 mutex 等待墙钟与线程 CPU、所有 synchronous barrier/wake 次数。隔离来源 UID receipt 的额外字节和 CPU。
3. **M/S4 验收实际高压批次分布和端到端独占关键路径**，报告普通场景代价、关灯/开灯长帧、真实 P99，不将 Client 小样本 CPU 直接外推到用户游戏 FPS。

所有实验默认 OFF，S2 当前不索要用户实机、不要求部署 DLL、不修改冻结 M90/M99/stable。此结论不是“桥架构优化失败”，只是**当前 FNV 微优化路线在 x86 测量中没有价值**。

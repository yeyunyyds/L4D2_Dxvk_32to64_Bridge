# S2 M90 — DXVK 2.6.1 Client 源端减量离线可行性、观测扰动与最小交接

**分工依据：** [S2 task #22 / 中枢 M90](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/22#issuecomment-7650170288)。
与 M/S4 的冻结 M90 A/C 同包同场景高压实机 **并行但不构成前置条件**。
本分支直接从已经通过的真实 M87
`research/ipc3-m87-s2-fr6-on-dxvk261@1aa806e2d81ace8fc9bc29d540163758066138c8`
分出，只添加分析器、隔离 CPU 测量和测试，不改变游戏运行码、IPC ABI、
x86 Client、Host 或官方 DXVK 2.6.1 DLL。不能与旧 M79 3.2.1 二进制混装。

## 已有 M87 真实验证能证明什么

[M87 Windows 三角色 MSVC + 实际 x86 Client→x64 Host→DXVK261 Vulkan
CI #48954535034 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48954535034)，
恰好固定同一组 Client/Host/官方 DXVK 2.6.1 二进制，四个实际独立进程
(A、C、C+Shader v5、A+FR6) 运行：
`client.s2Fr6Counters=False/True` 是原始游戏 `bridge.conf` 源开关，
而不是依赖环境变量穿越 Steam；输入强制 `LDB_S2_CLIENT_COUNTERS=0`
仍有正常源端记录，证明 Client 采用 `bridge.conf`。
M87 中实测 x86 Client 实际 Client logging
`M87_FR6_REAL_X86_CONF_ENABLED_OVER_ENV_DISABLED_PASS ... 191`；
三种关闭场景无 FR6 行；多轮 8 帧像素、Reset、真正 Host v3/v4/v5
执行路由与 UID 对照均通过。对应 Host/DXVK 是**同一**
`d3d9.dll` SHA
`21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`。

这些结论 **不**证明 FR6 没有 CPU/游戏 P99 观察扰动，也不证明它可以删除新
IPC 命令；M87 的低负荷八帧软件 Vulkan 测试不是高精度模型开手电群怪场景。
后者仍属于 M90/S4 实机判定。

## 新增的严格离线分析器

`scripts/s2_m90_source_reduction.py` 有两种互斥输入，输出
`ldb.s2.m90.source-reduction.v1` JSON。**不会创建新游戏二进制或修改 Source 提交**。

**模式 A：实际 M87/M90 的 FR6 Client 日志（有界累计快照）**

```bash
python scripts/s2_m90_source_reduction.py --fr6-log genuine-client.log \
  --build-info genuine-paired-bridge-receipt.json --out s2-source-counts.json
```

沿用完整旧版严格 parser/真实来源 receipt；七种 API 分别输出
`raw_original_api`、`existing_client_filtered`、
`generic_queued`、`confirmed_source_elided` 等。
注意：Source 只验证了 VSFloat 两处真实提前跳过，**不能把其他相等值当作原来就被过滤**；
`confirmed_source_elided` 就是**已经存在的** Client 不排队，不是潜在收益。
`physically_published_records_for_family=null`：FR6 只统计**所有 Client PSCS block 总量**，不能归到每个 Setter 家族。
`generic_queued` 仅是原始 DeviceBridge Generic `finish()` 成功，
**不是** Host 执行或 PSCS block 对应家族的物理发送；M74 Native Texture
可能绕过这个 Hook。原始 PSCS bytes/blocks 反映**整个** Client 各 Writer，
不是这 7 类的字节。

由于快照跨 API 原子计数/Device writer lock/独立 PSCS writer
**不是全局同步**，且 API 可返回失败或走 native 路径：
`native_queued=null`、`unknown_or_failed=null`、
`conditionally_equal_state_not_proven_elidable=null`。
不允许用 `raw - skipped - queued` 反推可删命令或 FPS。

**模式 B：仅作研究的离线有序源调用证据账本**

```bash
python scripts/s2_m90_source_reduction.py --source-events source-events.jsonl \
  --out s2-semantic-candidates.json
```

第一条需包含 Client PID、`ldb-pscs-c53-host+` 构建身份、
`official-dxvk-2.6.1` 源后端、与 M87 完全一致的
`dxvk_sha256=21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86`
及准确 `ldb.s2.m90.source-events.v1` schema。
其余必须具有连续原始序号、实际 UID、dispatch 及
Device/Reset epoch。仅 `vsF` 的两种原始 skip branch 允许计为
`existing_client_filtered`；失败/未知不允许虚构 UID。
区分真正 `generic_queued` 与 `native_queued`；
纹理需要 slot+资源 ID+资源代次；Shader 需要确切寄存器范围
与数据 SHA256。完全相同值且不存在已知屏障时，**仅计结构候选**
`conditionally_equal_state_not_proven_elidable`。

严格使候选失效的条件有 Draw/Present、GetState/Readback、
StateBlock Capture/Apply、Reset/DeviceLost、资源生命周期、
Reply、UID gap、validation/unknown、Shader 寄存器部分重叠、
资源代次改变。UID 允许 UInt32 回绕，但不会把漏掉的命令当连续。
任何一个未知源码行为只会把可证明区域进一步收紧。

`additional_provably_elidable=0` 是当前原理性结论，**不是算法失败**：
仅凭离线 hash 相同并不能证明 API 可在不改变 HRESULT、
UID/回复、资源引用持有、StateBlock、Get*、Reset 等可观察语义时被丢弃。
此工具允许提出候选，不允许验证后的新删除数量被虚构。
任何额外 source no-op 快门/命令拦截必须先做 M 所属真正
x86→Host→DXVK 同位图/UID/回复/Reset 与 A/A 成本门禁。

## 同一源码的观察扰动测量（非游戏）

同一个 `test_s2_m90_observer_cost.cpp` 编译二进制在 Linux
中交替按 OFF/ON、ON/OFF 共六对**新进程**运行，调用真实
`s2_fr3_live_hooks.h` 中的 raw/已有 skip/Generic queue/PSCS block
与低频 checkpoint，而不是伪实现。源端为 240,000 调用/运行；
同一二进制通过严格进程环境开关，OFF=全部计数 0，ON 则核对
240,000 raw、30,000 原有 skip、210,000 Generic queue、7,500
物理块。保存全部 `elapsed_ns`、顺序和 binary SHA、分位趋势。

这项结果只能说明**独立单线程 Linux 源钩子 CPU 自负担**，
包括分支/原子/小数据汇总，**不**等于 x86 Windows 游戏线程
锁/P99、Host v4 Direct 净成本、灯光群怪 FPS。
M90/S4 的同游戏场景 A/C 与 OFF/ON 采集自扰动仍是终点。

## 给 M 的最小直接接入差异

1. **M87 已经真实集成 FR6**：不需要 M 复制这批源码钩子、
   再产一份新 Client/DXVK，且不能将老 M79 3.2.1 的
   `dxvk_d3d9.dll` 混进去。本 S2 工具仅需两个新 Python 文件
   （分类器与 OFF/ON 观察器测试运行器）及测试，不改任何 M90
   实机二进制。
2. 将本分类器作为**事后离线采集补充**放在统一包
   `measurement/`，传入与游戏 Client PID/build ID 相符的
   原始 FR6 文本和配对 build receipt；没有完整 Source
   标签的结果统一报告 **unknown**。它不是 M90 发布前置项。
3. 如果真实 FR6 显示原有 VSFloat skip 已经占据显著数量，
   只算旧优化效果；若发现 Texture/Shader 原始命令很多、
   相似窗口候选多，下一步只收敛一项、只读验证 Device 的
   **native/Generic 双分支真提交 UID** 与 HRESULT。未提供
   同步物理字节/成功回复证据之前不增加新的省略逻辑。
4. 没有真实 M90 观察扰动、反作弊或超时因果数据，
   **不要**把这里的 Source CPU 时间推断为游戏收益，
   不合并到正式版。

**结论：** 从现有 M87 可证明的「额外安全省略量」为 **0（尚无新增证明）**，
不是「没有未来空间」；能确认的只有现有真实过滤次数。
源端进一步减少必须由这项结构候选 → 原始流程语义
→ 双端相同命令及结果 → 实机场景净收益逐级证明。

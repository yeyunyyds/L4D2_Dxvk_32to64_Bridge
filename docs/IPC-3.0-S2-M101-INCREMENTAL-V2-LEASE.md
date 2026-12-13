# S2 M101 · 原 D3D9 API 逐次进入时的单一物理租约增量 Writer 与固定 V2 收据实验

**研究分支；默认关闭；M100 v1 线上格式没有修改；M105 原 MUP1 V1 provenance 收据也没有修改。未经 M 决策和版本协商，不得接入游戏或发布。**

## 真实主线阻塞：调用点不是预先存在的六记录数组

M 已在 [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76) 建立实际提取的 Native+C53 x86 `DeviceBridge::m105SubmitOriginalTyped`，它在原 mutex 内收到**一个已完成的 Call[] 数组**，能直接写入原 PSCS UploadPool，支持 seq0 和可信 UID。其源内真跨进程 CI 已通过。然而游戏公开 D3D9 的 `SetStreamSource/SetIndices/SetTexture/Set*ShaderConstantF/DrawIndexedPrimitive` 是**分次调用**；若想把多个调用在未来的 Draw 处收束，必须处理每次调用后传入的浮点数组指针失效、对异步 Setter 的保序、其他 Query/Present/Reset/StateBlock 控制屏障以及不可预知的最终记录数。

M105 已锁定的原收据 `m105_pscs_original_uid_receipt.h`，其 `prefixBytes(N)=64+4*N`，M100 Writer 一开始就要求最终共享区固定的起始指针。**在发布前逐条原位写入、且不预知 N、又不拷贝完整 M100 body 的三个条件下，动态前缀 V1 与现有原位 Writer 不兼容。** 如果一开始按最多64条分配并写 M100 于 offset320，最后只有6条时旧 V1 读取器按 offset88 取 M100；需要整体搬移232B，实际上再次复制304B、损失原路线的关键优势。也不能用假的记录或 UID 填充以凑满64条。

## 本分支的受控解决方案：仅扩展原 UploadPool metadata 为 MUP2

新增 `experiments/ipc-3.0/direct-span/m101_incremental_original_lease_v2.h`。为研究保留原 M105 的64B envelope布局，但使用**完全不同魔数 MUP2 + version2**，末尾原 `reserved` 字段被显式约定为 `payloadOffset`。与原 V1 一样，它是**原 UploadPool 物理租约内 metadata，不是 M100 block 的 on-wire ABI**。本分支没有替换 M 生产的 MUP1 V1 解析或 Host 代码，V1 必须拒绝 V2；接收 V2 需要 M 单独协商 capability/fingerprint/version，并通过原队列及 Host/DXVK 端的完整审核。

具体行为：

- 原 PSCS Writer mutex/UploadPool 承担所有权，原 FIFO/信用分配/UID 与 leaseId 都由 M 提供，S2 不创第二队列/UID/信用。`Batch::begin` 借原物理租约，按已协商的最大记录数 K（1–64）预留 `64+4*K` 字节的**固定元数据区域**，直接将原 M101 Writer 指向 `physical+prefix`。因此即使只写一条记录，也绝不挪动 M100 body。
- 每个 API 在原锁下做 `eligible` 元数据和资源资格验证。无法支持时**先 flush 之前的快路径块**，随后才由现有 FIFO 提交这条旧命令和同步回复；不占用该条新的原 UID。新路径 `append` 只在原 Writer 锁内使用源端分配的原真实 UID，马上将调用数据复制到唯一最终共享 span，调用返回后原值指针不再使用；记录 UID 的有界数组最多256B，仅是收据元数据，不是第二份完整命令包。
- `finalize` seal 完整现有 M100 原块，将原 UID 收据和新版64B metadata写在已预留区域；通过**原 PSCS 先有的 publish callback**发布原 credit/lease。任何发布尝试失败均 Poisons，不允许后续 scalar replay 或未确认 refund。只有尚未尝试发布的预留租约可经原 allocator cancel。
- Host 借用在现有原 Reader 持有租约、lease generation 和物理容量受信任后才能调用 `borrow`。只校验原 lease、epoch、session、block ordinal、UID receipt 和 padding；**不扫描 M100 的 opcode 体**。原 D3D9/Vulkan 的唯一结构/FNV decode 仍由 S1 official261 接收端执行并决定零副作用拒绝。
- seq0/UID0 与 Reset/epoch rebind 继续只在 M 的实验编译宏允许；旧正式路径默认 OFF。

## 额外成本与对照

| 最大记录容量 K | 实际记录数 N | V1 动态前缀 | V2 固定前缀 | 额外 padding | M100 body 额外复制 |
|---:|---:|---:|---:|---:|---:|
| 6 | 6 | 88 B | 88 B | 0 B | 0 B |
| 16 | 6 | 88 B | 128 B | 40 B | 0 B |
| 64 | 6 | 88 B | 320 B | **232 B** | **0 B** |
| 64 | 48 | 256 B | 320 B | 64 B | 0 B |

K=64、N=6 时一次物理提交是 **320B metadata + 304B M100 = 624B**，而旧 V1 同批是 **88B + 304B = 392B**。这不是无代价优化：UID padding 增加 IPC 流量、缓存/共享内存占用和 metadata 检查。S4 必须用真实批次分布和原池 credit 压力证明值得；不能用一次 fixture 功能 PASS 就宣称提升 FPS。没有新的命令 body copy，但旧 Builder 的 FNV read 224B仍保留。

## 源锁、测试边界、待 M 审核

- [原 S2 Typed mapper PR #75](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/75) 是当前实验依赖；原 M101 Writer 和 M100 v1 contract 未被此模块修改。
- CI 从 M branch 只**源码锁定导入原 `m105_pscs_original_uid_receipt.h`（Git blob `4e632b5375a91f3db73a632c8194098713ea4220`）作为兼容拒绝测试**；不会覆盖它。当前 M 生产的 V1 原收据和已绿双进程源码不受影响。
- 单进程 source-only fixture 反复使用实际现有 `m101::Writer`，检查6条典型 public D3D9 记录直接写入唯一物理 span、原 304B golden 不变、真实 source UID 序列及跳号、V1 拒绝V2、V2 bound/epoch/lease/padding 拒绝、FNV损坏必在 DXVK authoritative decode 拒绝、非快路径命令必须按序 flush、重复 UID poison/无重放、原 allocator 有效 cancel、首次 seq0/UID0。**这不是原生产 PSCS 的真实跨进程 transport；不产生可安装游戏 DLL。**
- 真正生产落地由 **M** 判断是否引入 MUP2 metadata + 版本协商，或改用其他同等无二次完整命令体搬移的策略。若 M 坚持 MUP1 V1，则只可继续采用已完成的**整块一次性 Typed Call[] 方法**，不能谎称已经实现跨公开 D3D9 API 的原位流式 batching。
- M 还须连通真实 D3D9资源原 Create/Destroy/Reset→x86 source identity/token↔S3 Host 可信 registration/retire ACK、Host FIFO→DXVK261 V2 自动分派、游戏原回复/Reset/退出；没有该完整路径时继续默认关闭。

## 2026-12-13 增量原 UID 单次查验与原 FIFO 所有权门禁

代码 `Batch::begin(..., OriginalQueueGate)` 现在**强制接受原生产所有权证据**：由 M 原 `StreamWriter::publications()` 提供物理队首序号，并由原 `DeviceBridge`/原 mutex 内维护独占 lease gate。每次 `eligible/append/finalize/cancel` 必须在原锁下复核同一 `queueSequence + leaseId`。队首被其他 Native 提前发布、兼容命令正在原 Writer pending、租约丢失、Reset 或断线，均必须停止，不能事后让旧 UID 的绘图命令越过控制命令。**此 gate 的生产回调尚未在 M 原源码安装**；单进程测试使用明确标记的假队首/假独占标志，证明拒绝语义而非真实 PSCS 运行。

新增 `Batch::appendSourceCall` 是可由 M 在同一个**实际原 writer+resource mutex 临界区内**调用的快路径入口：只做一次可信资源 token 查验，复制一条 caller 传入的当次参数到至多260B本地单记录，先证明原池 credit/负载上限，**再**调用 M 提供的原 `s_cmdUID` 发号回调，随即由 M101 写最终 shared span。原调用退出后可立即覆盖/释放 VS/PS 浮点数组，不会被异步持有。失去原锁、资源 callback 抛异常、原发号回调失败/抛异常（可能已发号）均使批次 fail-closed/poison，**不允许标量重放**。

独立测试还覆盖原 pool **124B** 最小只容一条 VB 的边界、`29×(16+260)` shader byte 上限（第30条提前 flush）、资源与队首突变、错 UID/重号、区分 MUP1 和 MUP2、48记录有 UID gaps 的完整 decode、UID callback 零次/一次及源 shader caller内存修改不影响已复制的 304B 完整黄金数据。原始 M100 ABI 与 FNV 计算不变。

## 三平台 A/A + ABBA 成本对照（仅 source-only）

复用原 `m101_direct_writer.h`、M 定版 MUP1 V1 receipt Git blob `4e632b5375a91f3db73a632c8194098713ea4220`，同一 D3D9 内容与每条 UID、相同 1/2/4/8 Draw、资源固定/churn。MUP1 与 MUP2 都保留原 M100 内容、记录和 FNV；发布边界**因策略本身而不同**。每个方案每档：2次 A/A 漂移，6组 ABBA，300块/次，Windows x86 MSVC Release `QueryThreadCycleTime`、x64 及 GCC Linux 原生线程 CPU。门槛：6对至少5对更快，中位数改善超过 `max(5%,2×A/A最大噪声)`，只标记 `isolated_candidate`，不自动合入。

**最重要的合法比较不是理想的已收集 MUP1 批次，而是分次 public API 到达时的 MUP1 单记录发布模型：**

| Draw/组 | Windows x86 K=8 单查验相对 MUP1 单记录 | K=16 | K=64 |
|---:|---:|---:|---:|
| 1 | +1.65% / +1.39% | +0.72% / +1.46% | +1.46% / +1.25% |
| 2 | +5.08% / +5.42% | **-7.18% / -7.17%** | **-7.75% / -7.69%** |
| 4 | +1.02% / +0.60% | **-5.87% / -5.65%** | **-12.09% / -11.20%** |
| 8 | +1.68% / +1.60% | **-7.63% / -7.87%** | **-13.93% / -14.12%** |

第一数字固定资源，第二数字资源 churn。加粗的 x86 源码夹具格在当前 6/6 ABBA 均胜且超过双倍 A/A 噪声门槛；1 Draw 和 K8 不应晋级。**注意：单记录 MUP1 是一种可逐调用的技术对照，但不等于实际 Native+C53 已在多个调用之间积累、批量 flush 的现有生产通道；因此表格不能代表原桥整链收益。** 理想一次性 MUP1 的纯 Client CPU 依然明显低于 MUP2，因为它直接有完整 Call[]、只需一次本地锁。其获取 Call[] 的真实复制/保存成本在当前夹具中**未计**。

同样在 Windows x86 中，同容量 MUP2 的 `appendSourceCall` 单次资源查验版本相对旧的 `eligible→append→prepare` 重复资源查验版本，在全部1/2/4/8 Draw × 静态/churn × K8/16/64 中，配对单元 CPU 下降约 **16%–19%**；全24档 6/6胜出，且均过门槛。这只是**来源 CPU 的重复检索节约**，不是删掉实际 D3D9 Setter、UID或接收端校验。

**物理成本，均以相同六记录/Draw负载核算：** 当只有1 Draw时，MUP1单记录×6块提交1112B/Draw；MUP2 K8、K16、K64 分别400B、432B、624B/Draw。8 Draw聚为一组时，MUP2 K64物理提交274B/Draw，K16为302B/Draw，K8为356B/Draw。模拟一个 `4096B` 原 grant 时，原 pool reserved credit按 `metadata + 4096B` **理想化**计算；GitHub runner 中的模拟 `std::mutex` 非原PSCS锁，QPC/Wall lock-wait/CPU 不是实际游戏里原 mutex 的争用时间。**原池页面大小、信用等待、Host wake/解码、GPU纹理更新、真实批次分布、P99 和 FPS 均未测量。** 不应该使用任何一条客户端离线 CPU 比例声称游戏收益。

本实验的工程判定是：**MUP2固定偏移+原 UID/队首保护在独立原位 Writer 源码中有可验证的能力，单查验版本在较大批次有候选 Client CPU 优势，但尚不足以替换MUP1，也不能据此创建M106实机包。** M 当前优先打通 MUP1 游戏 Create/Destroy/Reset/有序生命周期 ACK、Host Endpoint官方DXVK261；S2仅保留隔离 MUP2 v2 元数据协议与 M 原 FIFO Gate 的接入契约，并交 S4 后续实测决定是否升级。

## 2026-12-13 S2 真实原资源表 + ordinal 见证 + MUP2 双端协商（替代前述纯 UID 基准口径）

**重要：本节是最新、更严格的验收口径；前文 Win x86 K64 的 -13.93% 源码结果是尚未计入原 ordinal 见证的旧实验，不能作为当前 MUP2 真实性门禁开启后的性能宣称。**

### 源码可复用契约

- `OriginalSourceCursor::peekNextOrdinal` 与 `issueOriginalPair` 必须在**同一真实 Client `DeviceBridge` writer mutex** 下取原 `s_cmdCounter` 和原 `s_cmdUID`，并返回 `(uid,ordinal)` **两个独立值**。此前只看 `OriginalQueueGate::originalPublished()` 不够：Native 命令可能已获得新的原 ordinal，却还没 publish FIFO 头。S2 新 `appendSourceCallAttested` 在消费任何新 UID 前检查期望 ordinal `grant.firstSequence+writer.recordCount`，不相等立即 poison（不能错误地先 publish 旧 M100）。回调发号后 ordinal 仍不匹配时按不确定 UID 处理，**既不可退信用后标量重放，也不能静默提交**。`UINT64_MAX` 溢出以前必须拒绝。
- M 已有的真实 x86 来源资源收据 **`m105_source_resource_receipts.h`** Git blob `947dbe9c2d367c9e7f118041bb539cb690033b77` 被 S2 CI 精确锁定、从 M 的 `research/ipc3-m105-s2-mapper-compat-handoff` 读入；新 `m101_original_cursor_m105_receipts_fixture.cpp` 直接调用其 `Receipts::start/confirmedCreate/beginRetire/confirmedRetire/resolveExisting` + 本分支原 Mapper/Writer，而不是写另一个假表。实验 `confirmedCreate(...,true)` 是**模拟 Host 已 ACK**，没有来自实际游戏 `Bridge_Response` 的认证证明；原游戏 ACK 和 S3 slot/gen 真实交接仍由 M 负责。验收用的是相同的 M100 304B golden 以及合法 UID 500…505、独立 ordinal 1000…1005、UID 按7跳号两种轨迹。
- **MUP2 独立双端能力门禁** `Mup2Negotiation` 必须由 M 原始 x86 Client 与 x64 Host 在同一 session/stream/deviceEpoch 上握手，确认 Host Device ID、metadata `Version=2` 和共同 K 值。即使已有 M100 v1 三方 capabilities=7，也**不等于** Host 已支持新 UploadPool MUP2；`Batch::begin` 在分配/使用任何快路径信用之前拒绝未握手/错版本/错 K/错 session/无 Host 设备。当前测试 `originalClientAndHostConfirmed=true` 是**显式模拟授权输入**，不是真实协议实现，也不授权游戏启用。
- Host V2 必须使用 `borrowWithOriginalOracle`（而不是仅自洽的物理包 `borrow`）验收每个原 ordinal、原 UID；MUP2 元数据可以与自身 M100 完全匹配，却不是独立的原生产 UID 证明。严格原 Host queue UID oracle 缺席时 whole loan fail-closed，杜绝资源 Pin/Draw 前用假元数据自证。此工具只验证元数据+原UID，不扫描 opcode/FNV；由现有 DXVK V2 `decodeOnce` 承担一次完整消息解析和绘图零副作用拒绝。
- 当前 M 的 `m105_original_control_uid_witness.h::OriginalOrderedWitness` **只保留最近一次 Create/Retire 的 ordinal+UID**，不能据此伪造批量 M100 所有 record 的独立 oracle。M 若决定推进 MUP2，需要提供同一原队列、lease 范围内的**每条 UID↔ordinal 授权记录**，或证明另一个原 Writer 历史 oracle；不允许以 `UID=ordinal` 或解析 MUP2 自身收据代替。M 仍独占协商与原 Host 安装。
- 原行程：合法非快路径命令先 flush 旧快路径，再走**同一个**原 Native/control FIFO；失去原独占租约、旧 Native 已分配未发布的 ordinal、Source Create/Destroy retire、Reset / Disconnect / UID callback 抛异常、队列头前进等均不允许继续当前 fast batch。

### 带原 ordinal 回调成本的独立 MSVC x86 A/A + 6 ABBA

直接在已通过的 [CI #49054576609](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054576609) 的 **Windows x86、Release `QueryThreadCycleTime`** 里将 MUP2 单查验路径改为**每条都调用 `peekNextOrdinal` + `issueOriginalPair`**，其余分组和单记录 MUP1 对照保持不变。这是比早先 UID-only benchmark 更严格的源端性能验证，且源端原锁、Host 资源 ACK 和原 FIFO 完整协议仍为**不争用模拟**。

| 每组 Draw | K8 单查验+原 ordinal 相对逐条 MUP1 | K16 | K64 |
|---:|---:|---:|---:|
| 1 | +7.45% | +7.03% | +8.23% |
| 2 | +5.83% | -2.60% | -0.85% |
| 4 | +4.47% | -2.62% | -4.67% |
| 8 | +7.58% | -3.28% | **-9.63%** |

上表为固定资源；churn场景 **8 Draw/K64 -9.18%（6/6胜）**，4 Draw/K64 **-5.58%**，其他绝大多数未达到至少 5/6 赢及超过 `max(5%,2×A/A noise)` 的晋级门槛。**仅 8 Draw/K64 的固定与 churn，以及 4 Draw/K64 的 churn 在此次 x86 样本中过门槛**。数字没有包含 Host 对每条原 UID oracle 的成本、原 PSCS 真实 mutex/credit/P99、S3 资源驻留和 DXVK261，故仍不证明游戏端会更快。不能因为纯客户端模型多条 Draw 有益，就扩大至 1/2 Draw 或替换原 MUP1。

**S2 当前裁定：** 真实来源 ordinal 与能力安全边界是必要工程验收，MUP2 可以保留隔离研究候选，但无充分证据升级生产或 M106 包。以 M #76 正在接线的原 MUP1 Create/Destroy/Reset/真实 Reply 与 Host DXVK261 public V2 为主线。原游戏源码、真实 COM 引擎实现及跨进程生产代码没有被本 PR 提交或替换；稳定 v1.3.8/M90/M99 不动。

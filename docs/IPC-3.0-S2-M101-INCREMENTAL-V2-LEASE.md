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

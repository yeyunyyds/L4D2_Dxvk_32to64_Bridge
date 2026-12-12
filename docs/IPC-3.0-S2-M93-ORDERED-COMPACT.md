# S2 M93 · 官方 DXVK 2.6.1 保序紧凑提交与源端减量证据

**依据：** [M93 新任务 #22](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/22#issuecomment-7650516695)。本研究分支从已验证的 M87 DXVK2.6.1 与 S2 [PR #57](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/57) 扩展。**不修改 M90/M91 实机候选、原始 PSCS 格式、Client/Host/DXVK 运行代码、稳定版，也不申请另外的游戏测试。**

## 可直接接入的三个模块

1. **无损紧凑编码器/解码器**：experiments/ipc-3.0/core/s2_m93_lossless_compact.h。C++17 单头文件，不改变原始 UID、命令类型、Device、Reset 代次、原始数据字节和回复 HRESULT。字典最多 16 项，每项最多 512B，只有同一个 opcode、Device、epoch 且完整内容逐字节一致才重用数据。Get/Read、Draw、Present、StateBlock Capture/Apply、Reset、资源重建/销毁、Reply 和 Unknown 都会清除字典。畸形长度、旧字典引用、错 UID/内容摘要和截断包全部拒绝；在**完整解码成功前不能进行部分重放**。FNV32 仅为意外损坏检验，不是抗恶意篡改保证；发行包使用 SHA-256。
2. **真正 x86 Client 编码与 x64 Host 解码的独立离线测试**：tests/ipc-3.0/test_s2_m93_cross_arch.cpp。Windows MSVC **分别编译真实 x86 和 x64 PE**。x86 写出原始 literal 序列和紧凑候选字节，另一个 x64 进程读取并逐字节重新生成原序列、UID、HRESULT、Reset、状态及资源等。实际测试通过 [CI #48967775934](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48967775934)，46 条原始命令 2,978B → 1,405B，节省 1,573B（52.8%），**不删除任何命令**。
3. **原始源端→Host UID/回复取证与反事实审计**：experiments/ipc-3.0/core/s2_m93_diagnostic_seam.h 是默认 OFF 的 x86 与 x64 C++17 纯标量诊断组件；多生产者原子 slot 不分配裸指针、没有游戏热路径 JSONL/日志。线程完全静止后读取、格式化；丢事件、容量满、无 session 等情况不承认完整证据。scripts/s2_m93_provenance.py 要求相同 build ID、实际官方 DXVK261 SHA、真实 Client/Host PID、session ID、每条原始调用 ID、真实 Generic/Native 发布 UID、Host 已执行和实际收到的 HRESULT；无原始钩子时结果只能 UNKNOWN。scripts/s2_m93_counterfactual.py 对 Shader 寄存器部分重叠直至完全覆盖，以及 Texture 同槽/资源代次变化只做结构分析，**不会删除原命令**。

本模块是供 M 直接在其官方261 同源候选中引用的头文件、解析器与实际编译好的角色测试程序，不是可直接替换游戏 DLL 的发布包。

## 完整字节与 CPU 的诚实边界

第一轮原生 MSVC x86 测试：
- 原始 46 条命令 literal 2,978 bytes；紧凑后 1,405 bytes；27 个真正 payload 字典引用，包含 12 条屏障/回复/Reset 类命令，逐条 UID 与回复完整恢复。
- 40,000 条重复状态，literal 3,285,000 bytes，紧凑 1,001,250 bytes，减少约 69.5%。
- 40,000 条高变化状态：literal = compact = 3,285,000 bytes，**零字节收益，编码 CPU 首次实测更慢**。
- 单次 CPU 测量易被指令缓存和测量顺序扰动；后续执行真实 x86 六组 AB/BA 倒序对照并附全部原始时间，不以一次样本宣布胜利。

以上都是**该实验编码 envelope 实际序列化的字节**。原始 Bridge PSCS 实际物理发送字节、真正 Client→Host IPC 吞吐、Host replay CPU、真实屏幕 P99 和 L4D2 FPS **没有测得**。字典可在一些重复输入上省字节，但也可能在高压/高变化场景纯增加 CPU；因此不自动引入新的原始 Wire 协议或任何命令删除。

## 只读源端反事实：需要原始完成路径证明

M87 原始真实 x86 Client 官方261 Profile A 先前只有七类 Setter 累计：VS Float raw8/skipped0/Generic8；PS Float 8/0/8；Texture 24/0/24；其他0。总计40/0/40。它**不能证明** Native v4 Texture 的成功发布、UID→回复、Host 真正消费、每 Setter 物理字节以及高压游戏的分布。

对更细粒度的只读事件：
- 原始 call_id → 原有 VSFloat 两个 skip 返回点 → 原始 Generic/Native 成功发布 UID → Client 实际收 reply → Host 已完成该 UID 的执行及 HRESULT 是分别不同的事实，不能从一个累计计数推导另一个。
- Shader 写入例如先写 4–7，再写 4–5 和 6–7，可成为**部分覆盖直至完整覆盖的结构候选**，但不能在原始 Get*/StateBlock/Draw/Reset 等屏障之间跳过，也未证明任何 HRESULT 或回复保持。
- Texture 同槽再次绑定只是结构候选；resource generation 不同先中断，COM 引用/读取语义仍不明。
- UID wrap 合法，未观测的 UID gap、不同 Device/Reset epoch、Source/Host session 不符、重复回复、并发到达顺序不能被默认为安全。
- 分类器分别给出 raw 分母、queued 分母、已过滤、结构候选、候选仍语义不可判定、非候选和**额外已证明安全删除**。在实际 FR6 仅有累计快照时，缺失的 Native / 逐命令字段用 null 而非 0。

**当前额外可证明安全删除 = 0（尚无完整证据）**；这不是未来空间为零。即使反事实候选很多，也只允许保序无损编码实验而不实际删包。

## 给 M 的最小 hook 合同

| Source/Host 原始位置 | 可直接调用的诊断事件 | 未补齐时的边界 |
| --- | --- | --- |
| x86 Setter API 入口 | Api + 唯一原始 call_id | 多线程 source 原始调用不可按到达时间映射 |
| 真正已有 VSFloat 两个提前返回点 | Skipped + 原始 HRESULT | 别的 Shader/Texture 等值不能自称已过滤 |
| 真正 Generic **和 Native** 完整发布之后 | Queued + call_id、UID、dispatch、Device、Reset epoch、expects_reply | Native 原始发布不可由 Generic finish 推算 |
| Client 收到实际回复后 | ClientResult + UID、HRESULT | 不能从 Host 假设结果已返回 |
| Host 完成实际命令处理后 | HostConsumed + 原始 UID、dispatch、HRESULT、Device、epoch | queued 并非 consumed |
| Session 与所有原始任务 Quiesce | sealAfterQuiescence + writeAfterQuiescence | 截断、overflow、错版本一律 fail closed |

M 应只在真正同源、完全配对的官方 DXVK261 候选中按需接入，游戏开关默认 OFF，原有 PSCS/UID/HRESULT 和图形效果完全保留；绝不覆盖冻结 M90 包的 Client、Host 或 DXVK。先核对 Original x86→Host→DXVK 的完整数据、Physical bytes、Client/Host CPU 与 P99，再决定能否考虑新 Envelope。不存在经本项目证明的生产级省略捷径。

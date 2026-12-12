# M100 — 唯一共享 Direct-Span 契约（IPC3 / 执行方案 3.0）

**阶段**：M100 ABI / Host 块交付接口 / 黄金向量已设计与离线验证；**不是可上机的新游戏二进制，也未验证真实 DXVK 像素或游戏收益**。所有实验默认关闭。不得修改冻结 M90、M99 或正式版。

[中枢 3.0 方案](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/3103b1477a0574c29ac42fa96b3e636d35556e19/docs/IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md) / [M100 主任务](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20)。

## 唯一格式 SHA 和真实样本

所有 S1、S2、S3、S4 必须采用 `experiments/ipc-3.0/direct-span/M100-ABI-CONTRACT.json` 中 **`header_sha256`** 字段锁定格式，且禁止在保留 ABI=1 的前提下私改字段。Host 接口另有 `host_handoff_sha256`。如发现问题，反馈 M 后由 M 发布 v2 + 新黄金向量，不能各自演进不同 ABI。固定上游 DXVK 2.6.1 commit `2b1a284f8453baa2bd193709b67e5183074c74ba`。

首批 **1 Draw、6 条记录**，包括非空资源和实际状态：

| 记录 | UID | 内容 |
|---|---:|---|
| BindVB | 500 | VB slot=7, generation=3, deviceEpoch=2，stream0 offset0 stride32 |
| BindIB | 501 | IB slot=8, gen2, epoch2 |
| BindTexture | 502 | Texture2D slot=9, gen5, epoch2，stage0（非空） |
| SetVSFloat | 503 | register3: 1,2,3,4 |
| SetPSFloat | 504 | register5: 0.5,0.25,0,1 |
| DrawIndexed | 505 | triangle list，base0, min0, vertices3, start0, primitives1 |

**80B BlockHeader + 6×16B RecordHeader + 128B 载荷 = 304B**。真实字节文件以十六进制保存在 `m100-golden.hex`，golden SHA256 `fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`，FNV1a payload `7df5bf34`；会话 nonce=0xa1a2a3a4a5a6a7a8，firstSequence1000，blockSequence42，leaseId0x1122334455667788。此状态用于一组可以逐字节核对的**输入**，并不是已验证的实际像素输出：S1 必须在真实 DXVK 2.6.1 中证明像素、状态、HRESULT 与原始路径等价。

`m100_contract.h` 编译时断言所有 x86/x64 的 size、offset、alignment。Wire 为 LE 固定宽度，不传 x86 指针、COM 地址、vtable 或闭包；`SlotDescriptor` 由映射区单独持有，8B 对齐，State 需实际跨进程 Interlocked CAS。实验 lane 6 **不是 M90 已支持的 lane**，必须经三端能力、ABI、源码构建指纹确认，再启用。Capabilities=resource/float/indexed-draw（掩码7）；第一阶段仅无同步返回的异步块（flags1，replyCount0），不能丢掉要求原来 HRESULT 的调用。

## 三端顺序与资源所有权

```text
x86 Client：既有 PSCS writer/锁 → 在原共享区预留 Credit/Span
  → 最终字段直接写入 Span（不建立第二个完整包）
  → 写入时增量计算 FNV 或严格计量尾部重扫 CPU → Release 标记 Published
x64 Host：现有单一有序 reader → Acquire Published→Borrowed
  → 仅校验块头、会话、设备代次、范围、借用权、序号与能力
  → 将原字节区间/长度交付一次，既不扫描 opcode，也不拷贝/快照
x64 DXVK：同一 borrowed Span → 一次权威 decode（暂存 <=64 个描述符）
  → 校验完整尾部与 checksum；S3 只读资源注册表检查与在途 Pin
  → 通过后才按序执行，不能重新解码或经 Host 标量重播
Host：DXVK 完成读取后 Completed，失败为 Poisoned，通知等待者
```

真实跨进程借用权靠**现有 PSCS 容量、Producer UID/顺序、信用和 Win32 Interlocked**实现。当前 `m100_host_handoff.h` 是可链接的 Host-local 同步提交模板，唯一正常命中路径调用一次 Submit，没有逐记录循环、Host 资源快照和第二次包化。它要求调用者提供实际跨进程 acquire/release CAS 和已经锁定的 Host 身份；CI 的本地 CAS 模拟**不能**视为生产跨进程正确性验证。Complete 仅为 DXVK 同步消费完成，**不等于 GPU 完成**。

资源 token `{slot,generation,deviceEpoch,kind,reserved}` 不保存任何跨进程地址。S3 按创建、替换、注销、Reset 更新本地真实对象登记；S1 使用只读 token 解析和保持有效 Pin，必须覆盖设备错配、类型错配、代数回绕、尚在途对象的销毁与复用。未经完全验证不得借口回退忽略非法资源；接收端按**整块无副作用预检 → 顺序执行**，损坏末记录不得先执行前面记录。

## Barrier、回复、异常语义

- Query、Get*/Readback、StateBlock、Lock/Unlock、Present、Reset、资源生命周期和未知调用，发布前封住当前块并**按原有序控制通道**处理；需要逐项 HRESULT 的调用不得进入异步无回复块。任何路径不允许跳过先行 UID、伪造返回值或者让已有回复失序。
- 在发布前发现未协商、容量不足或撤销，可以选择旧路径，仍须按原始 FIFO 序列；一旦发布，不得在未知执行进度时重发标量命令。尾部破损、过期资源和双次发布须 fail closed，PartialExecuted 仅能停止并唤醒等待者，不能 replay。
- 生命周期结束前 Borrowed Span 不可回收，Reset 要 drain 旧设备 epoch 后失效令牌，再推进新 epoch；session、stream、blockSequence、leaseGeneration 回绕不得在活跃流静默复用。
- Host 的 envelope 检查**不扫描命令体和 payload checksum**；S1 的接收侧单次结构解析同时验证 checksum。不能把 checksum 成本隐藏成零；必须单列接收端 CPU 和临时描述符开销。
- 当前只建立单有序流契约。多线程产生者必须使用既有 writer 的线性化点，禁止新增无序高优先级队列。正式接入前需验证发布/读锁的内存顺序、交错写入、撤销、回绕、信用、Reset、崩溃和进程退出。

## 节点最小交付（所有人使用相同 SHA）

**S2 M101**：直接在原有 x86 PSCS writer 预留区中写上述六记录，保留 UID/源 API/发布顺序，无第二份全量包。真实 x86/MSVC 生成相同 golden；给出发布次数、复制字节、锁等待、阻塞、Client CPU；验证多线程、回绕、Credit 与回复/屏障。未证明删除任何原调用；不复活 M93。

**S3 M102**：x64 常驻资源 slot/gen/epoch/kind 注册/替换/注销，提供 S1 只读查找+Pin/Release，向 M 提供有序生命周期入口；验证在途销毁、generation wrap、Reset、错误类型、真实对象 ref 平衡；统计频繁替换成本。

**S1 M103**：在定制官方 DXVK 2.6.1 中提供一个可调用的真实内部接收入口，使用 M100 一次解码描述符及 S3 资源查找，验证最终 frame pixels / VS/PS 状态、错误 HRESULT、未使用的输入变化、末条坏记录零副作用；测真正完整 CPU、临时字节。不能把此独立 decoder 视为已完成渲染链。

**S4 M104**：先固定 1 Draw (重复/变化)、2/4/8、同路噪声和 AB/BA 判据，单列 Client/Host/DXVK CPU、整链 CPU 去嵌套、墙钟、Wait、队列年龄、输入延迟、x86 VA。按**实际空场景/关灯/开灯的批量分布**标明每档盈亏及覆盖；分布未知不拿整场均值代替，必要时先针对性采样。按中枢 3.0.1：小批变慢或只大批获益**不单独否决探索性实机**；若代表性高压关键路径净改善超过同路噪声且结构正确/稳定，可单独高压验收并把普通场景损失并列，默认采用和发布另审。先核算真正可省的扫描/快照独占关键路径；收益只发生在真实高压没有的批量时停止扩大。

**M M105–M106**：负责在单一原版有序队列处安装 M100 Host 块交付和三端协商，集成 S1–S3 **真实**可链接模块、统一 Win x86→x64→official261 构建及三路像素、CPU/等待对照，默认 OFF，可完整回退。结构、资源寿命与稳定性先通过；高压代表性整链 CPU 或关键路径净收益超过噪声后，可按 3.0.1 安排**探索性实机**，即便小批或空场景存在可量化回退。默认采用/发布另审；不修改既有 M90/M99，退出 AV 和 DXT1 单列。

## 当前已验证 / 未验证

验证：本地 GCC C++17 编译运行；六记录 304B/哈希、header offsets、已有物理缓冲单次借用，错误能力/租约/代次和尾部破损拒绝；独立 Python golden 解码。跨 Windows x86/x64 的 CI 是下一道门槛。

**未验证**：Windows MSVC 双架构源编译、共享 Interlocked 原路径、真实 Client/Host/DXVK 同包、真实资源状态、GPU 像素、完整 CPU 净收益、游戏 P99；上述未完成不得表述为已通过。

可复验：Linux `g++ -std=c++17 -Wall -Wextra -Werror -pedantic experiments/ipc-3.0/direct-span/m100_fixture.cpp -o m100_fixture && ./m100_fixture m100-native.bin && M100_NATIVE_FIXTURE_FILE=m100-native.bin python -m unittest discover -v -s tests -p test_m100_contract.py`。Windows MSVC 用相同 `m100_fixture.cpp` x86/x64 生成独立字节并核对 `M100-ABI-CONTRACT.json`。

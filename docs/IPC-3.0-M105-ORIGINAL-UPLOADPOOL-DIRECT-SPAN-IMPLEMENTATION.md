# M105 原 PSCS UploadPool 同队列 Direct-Span 传输接缝（研究默认关闭）

2026-12-12。本交付属于 [M105 集成 Draft PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72)，继续落实 [中央 3.0.1 #29](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7661265811)。**本方案仍没有把新路径接入实际游戏 D3D9 调用点和 Host 生产分派，也没有可交付 M106 游戏包。**

## 核心突破：使用既有共享池，不新造 IPC 队列

真实 Native+C53 Bridge 已经具备 `ldb_full::UploadPool`，具有槽位、单调 generation、原发布/消费状态、引用和原信用回收；`pscs_core::StreamWriter` 是 Native/兼容命令已有的 FIFO。**不再独立造第二个共享内存池 / 控制队列。**

新的研究源码为：

- `experiments/ipc-3.0/direct-span/m105_pscs_original_uid_receipt.h`：64B 原池 lease 外围收据头、每条原始 UID 4B，头与原本 304B M100 记录处于**同一原 Pool 租约**。S1 的接收端读取 M100 记录，UID V2 oracle 只读取该前缀的原 UID 数组。
- `scripts/prepare_pscs_m105_original_upload_transport.py`：**仅对临时准备好的 Native+C53 工程源码**做严格前后 SHA 锁定补丁。将上面头文件与已冻结的 `m100_contract.h` 复制到原 Bridge，增加 `UploadPool::m105GrantedBytes`、`MessageQueue::m105ReserveOriginal`、`m105CancelOriginal`、`m105PublishOriginal`、`m105Ready`、`m105BorrowOriginal`、`m105FinishOriginal`。
- `experiments/ipc-3.0/direct-span/m105_pscs_uid_receipt_fixture.cpp`：原 M100 304B 同源字节、真实允许 UID gaps 负例、重新签哈希后伪造 UID 不匹配、会话/lease/epoch/序号/容量失配等。
- `.github/workflows/ipc-3-m105-original-pscs-transport.yml`：Linux GCC、真实 Windows MSVC x86/x64、原 PSCS 官方 Native+C53 **实际完整 x86/x64 Bridge 编译**（临时 source checkout，实验宏开启），没有制作或上传用于玩家游戏的 DLL。

所有线协议字节不变：M100 header canonical SHA256 `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`，原 M100 304B golden SHA256 `fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`。新的 64B+UID 数组在**原 UploadPool 租约的 M100 数据区间之前**，不改后者 ABI、UID 或 FNV。

## 真正的所有权路径（当前是可编译接缝，不是现网调用点）

```text
原 Client DeviceBridge writer mutex（尚待真实 API callsite 挂接）
  → 原 s_cmdUID 发行 UID，记录原始且允许跳号的 UID 证据
  → 原 UploadPool::allocate(pre + capacity)
  → Writer 直接在原 pool 指针上填充 64B + 4*N UID + M100 最终字节
  → 与原 UploadPool slot/generation 派生的 leaseId 一致
  → 原 StreamWriter::publications() 已有 queue block 序号一致
  → 原 UploadPool::publish + 同一个 StreamWriter FIFO 追加特殊 Upload 描述符
  → Host 原 MessageQueue::waitForCommand 借用原 Pool 区间
  → 由 m105BorrowOriginal 确认原 read queue seq、slot generation、
     leaseId、块会话/设备代次/长度/能力/304B M100 头
  → M105 Host 自身 zero opcode-body scan；V2 DXVK 一次权威 decode 后
     通过相同 pool 前缀 UID receipt 逐条核对 original ordinal
  → 同步使用结束后原 MessageQueue::m105FinishOriginal 归还原信用
```

真实匹配队列的发送/接收方法受 `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1` 保护，所有普通构建默认不含这条代码。特殊 Upload marker `0xfffe` 不能由普通服务端当作 D3D9 命令解释；**Host 正式分派尚未接入时必须保持默认关闭**。

实际临时编译通过不等于代码已启用。当前**尚未接上**真正 D3D9 API 调用产生的批量原始 UID（目前只保留原 Writer 锁与 UID 读取点）、原始 Reply/Reset/StateBlock barrier、DeviceKey 资源创建与注销、Host 对 V2 入口的最终分派及退出异常处置。不能把独立夹具中固定 1000..1005／500..505 当作真实游戏 Source UID。

## 验收结果与后续强制门禁

- [CI #49040147317](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49040147317) 首轮实际 prepared C53 原队列 `x86+x64` MSVC 编译成功，输出 `M105_REAL_PREPARED_QUEUE_X86_X64_OPT_IN_SOURCE_COMPILE_PASS`，但 UID 收据夹具首轮存在测试源码编译错误，因此**该次总 workflow 非绿**。
- [CI #49040186610](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49040186610) 三平台 UID 收据 fixture 已分别成功，prepared C53 工程编译也在执行时确认通过第一步源审计；最终验收须以 workflow 终态为准。
- 加严版本将 `leaseId` 必须由原 Slot+generation 派生，且原队列 `blockSequence` 来源为现有 `StreamWriter::publications()` / 读端 `m_sequence`。非原授权的派生 ID 不允许通过；生成的真实原 Pool descriptor、原 M100 UID 与 queue frontier 必须同一 writer mutex 中线性化。
- 新版本严格验证原 UploadPool **物理 pages 容量**，不能仅信 M100 header 声称的容量；同步消费后的原 `finishRead()` 回还的是 CPU 借用和原信用，**不是 GPU 完成**。S3/DXVK 保留后端在途资源引用。
- 真正“游戏运行”证据必须同时包含原 Writer 生产命中、同队列 Host 消费、外层 lease/UID 收据验真、一个 Draw 的完整画面/状态/HRESULT、相同 workload 的 A/C+v5/M105 CPU 和队龄、真实批量分布。缺任一项不出 M106 实机包，不声称 FPS 提升。

研究阶段只能在当前研究分支做独立源锁补丁；`M90/M99`、正式 `v1.3.8` 一律冻结。S1 独立 private DXVK route 用相同 M100 源输入作成本和像素对照，M 不取代其私有内核入口工作。

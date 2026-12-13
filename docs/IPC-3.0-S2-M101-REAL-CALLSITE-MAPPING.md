# S2 M101 · 原 D3D9 调用点 / 资源身份 -> M100 typed record；原 PSCS seq0 对齐

**研究源码，默认关闭，不是游戏 DLL 或真实 gameplay 调用点替换。**

## 来源与验收事实

- M 统一的 M100 v1 文件内容 SHA256：`1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`；官方 304B golden 的二进制 SHA256：`fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`。本分支**不改这两个文件**。
- M 原 Native+C53/真实原 PSCS 上传池+FIFO 同队列接口已经由 [主节点 PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72) 和 [四项实际原 Bridge CI #49041987340](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49041987340) 证明；本 S2 分支**不新造队列、credit 或 UID counter**。M 原 UploadPool 64B+4*N UID 来源收据和 M100 最终 byte span 保持不变。
- M 已在**临时生产源 staging** 中，默认 OFF 地放宽原 StreamWriter FIFO 首块 seq0 并测试首块立即 M100；[CI #49043554106](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043554106) 最新 4/4 SUCCESS。S2 在独立源码中增加对应**编译宏保护**和原生拒绝测试，只作为可复核的统一收敛候选，不要求 M 重做它已完成的工作。
- 原 S2 M101 PR #69、M90/M99 和 stable/release 不受本分支影响。S1 DXVK 私有/公开执行与 S3 COM Device attest 均由各自节点管理。

## 可直接链接的 S2 组件

`experiments/ipc-3.0/direct-span/m101_d3d9_typed_mapper.h` 是单 header、C++17 的**单条** D3D9 调用数据序列化组件，直接调用原 M101 `Writer::append`；`m101_d3d9_mapper_fixture.cpp` 使用原 `Writer` 对照 304B 黄金数据、所有输入值、原 UID 与接收端实际 `decodeOnce`。

| 原 D3D9 公共调用类型 | M100 v1 | 生效前提 |
|---|---|---|
| `SetStreamSource` | `BindVB` | 原对象 ID 已在可信 lifecycle 服务中绑定匹配 VB `slot/generation/epoch`，stream 0–15、stride 合法 |
| `SetIndices` | `BindIB` | 有效非空 IB token，原装置范围和代次正确 |
| `SetTexture` | `BindTexture` | **非空 Texture2D** token、stage 0–15；空纹理解绑、Cube/Volume 等留原兼容 |
| `SetVertexShaderConstantF` | `SetVSFloat` | 1–16 个 float4、起点+count<=256、原 caller 的 4×count float 值 |
| `SetPixelShaderConstantF` | `SetPSFloat` | 同上；零寄存器、空指针或超出本版范围留原兼容 |
| `DrawIndexedPrimitive` | `DrawIndexed` | `primitiveType==4`（triangle-list）、非零顶点/基元数、signed baseVertex 保留 |
| `SetRenderState`、`SetSamplerState`、`SetVertexShader`、`SetPixelShader`、`DrawPrimitive`、`Query`、`Present`、`StateBlock`、`Lock`、`Reset` 等 | 不支持 | **先在原 FIFO flush/控制屏障，再按原逻辑及 reply 发送**；不得篡改 UID、删除 Setter、跳过状态同步或事后补放 |

原 D3D9 创建/销毁对象的 object ID **不是** M100 的 `ResourceToken.slot`。本组件只接收外部提供的 `ResourceAuthority::resolveExisting` 回调，在**同一 trusted device identity + epoch + resource kind + original object ID** 下查原资源注册；验证返回的非零 slot、非零且非溢出的 generation、相同 epoch 和 kind。**从不猜测 `generation=1`，不自行分配 token**。若 Host 的 S3 `RegisterExact` 尚未从相同旧生命周期和跨进程 ID 拿到同一 slot/gen/epoch，必须维持 M105 OFF。

## 两阶段原地生成，不产生第二命令包

**源端先在原 Writer 锁内**调用 `preflightBatch(calls,count,device,authority)`，走模板特化的 `prepare<false>` 检查整组，仅核查参数边界和可信 token，不读写任何 VB/IB/VS/PS 的 payload；保留的 `Prepared` 至多 260B，仅在 `prepare<true>` 生成当条实际要写入的值。测试用固定字节填充校验，确认元数据预检不改变临时 payload。一旦需要 fallback，必须在**任何新 UID/lease 发布之前**走原有序兼容路径。只有整组都获可信授权后，由 M 的原生产方法获取真实 `UploadPool` lease、原 UID 值序列及真实序号，调用 `appendBatchAuthorized(writer,calls,count,device,authority,originalUids)`：每次只在正式写入阶段生成**一个** `Prepared`，紧接着直接写到 M101 最终物理 span。没有新的整批 raw packet 和另一次传输。

**重要：`originalUids` 必须是原 Writer 锁分配的每条真实值、原 lease receipt 使用的同一数组。** 允许 UID 500,502,507... 等 gaps；`firstSequence` 是原逻辑 ordinal，不能根据它重新计算 UID。旧实际 `s_cmdUID` 只可由 M 的原源码管理。本组件不提供源 UID oracle 实现，更不生成 UID。

需要 M 最终保证**资源代次查找与原调用序列化共享同一事务性临界区或可靠 pin/snapshot**；当前两个阶段如果资源生命周期在检查与写入之间变化，第二阶段拒绝继续，已发布块**绝不能 scalar 重放**。此模块自身不证明共享注册表和生命周期已连到 game callsite。

## seq0 不是错误：原 FIFO index 从零开始

默认原 `m101_direct_writer.h` 在缺少 `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1` 时继续拒绝 `blockSequence=0`，保持原旧隔离协议行为；仅 M 正式试验宏开启后才允许**真实原队首 `blockSequence=0`、`firstSequence=0`、原第一 UID=0**。不偷加虚假的前置 Native，不将 0 改成 1，不更改 M100 头，拒绝 `UINT64_MAX` 回绕；Reset/重附着的新 epoch + session/lease 独立重新授权，任何旧资源 token 仍失效。

这与 M 的 staging 方案完全同义，但是本分支的 opt-in guard 供 S2 独立测试和将来可选择源内统一；M 已绿的临时产物不因此修改。

## 尚未完成（保持 fail-closed）

1. **真实 game D3D9 创建/替换/注销** → x86 可信 token → x64 S3 checked registry 的同源 ID/代次/设备同步尚未完成，测试中的 `sourceResolve` 是**假注册表**而不是生产来源。
2. **真实 D3D9 调用点替换和批处理选择**：当前组件尚未插到原 `client/d3d9_device.cpp` 或 `MessageQueue`；需要 M 先定其 resource identity 生命周期入口和保序方案。旧实际高压模型、纹理、shader 状态交错并不都是当前 6 类可处理，不能默认启用。
3. **原 Host `server/main.cpp` 自动派发与生命周期/Reset/兼容回复**、真实 CPU 锁等待、游戏 batch 分布、正式端到端 P99/FPS 尚未取得。
4. 本 S2 CI 只验输入映射、原值保真、UID gaps、兼容失败、首次 seq0 和重连 epoch，及原生 Windows x86/x64、Linux 的正确性；没有游戏实机、没有性能增益结论。所有 S2 外部回报均明确此界限。

本交付的下一步应是 M 统一挑选真实创建/销毁 Device 和 D3D9 VB/IB/Tex identity 转换位置，结合 S3 的 verified adapter，对相同 UID/lease 下的原生 x86→x64→official DXVK261 全像素做一次复验，然后才允许 S4 测原锁等待与完整关键路径成本。实验默认 OFF，无用户新增实机任务。

## M105 导入注意事项（避免既有原源码 fingerprint 意外失效）

本模块交付包同时包含研究分支的 `m101_direct_writer.h`，用于展示 S2 seq0 防护条件和本地回归。**M 不应直接覆盖其在 PR #72 已锁定的原 M101 文件**：M 的 `prepare_pscs_m105_original_upload_transport.py` 已基于原 blob `7f19b983a0332e611199b60f849703bcc5d275d2` 按独立源码锁完成同义 seq0 stage-only 修改并跑过 CI。建议 M 仅将 `m101_d3d9_typed_mapper.h` 作为新增头文件引入原准备树、保留既有 stage-only seq0 实现，并让导入审核对新文件另加源 SHA；如果决定统一使用本 S2 Writer 改进，应由 M 显式升级导入 manifest 并复验整条原 PSCS 原生链，而不能静默替换。

**真实创建/销毁身份仍是硬阻塞：** `resolveExisting` 必须由资源生命周期所属模块实现，并保持与 x64 S3 checked Registry 使用的 `slot/generation/epoch/kind` 同源。测试用 resolver 只是确定接口和失败语义；它不证明真实资源代次获取已经完成，也不能批准游戏启用。预检只检查非空 shader 指针和尺寸，真正的 caller 内存存活期必须由原 D3D9 调用约定保证；改变期间才失败的调用不可在 M100 发布之后退回旧标量路径。

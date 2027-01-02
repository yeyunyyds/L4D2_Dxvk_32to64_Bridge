# Host Extension V2 开发分支

目标组合为 x86 游戏 Client、x64 Host、x64 Remote DXVK 2.6.1。仅离线使用。此分支不提供 V1 加载或 x86 Host 插件入口。正式发布流程和历史 v2.0.0 包不代表 HEV2。

## 加载与协商

默认 server.plugins = False。仅为测试可信本地 DLL 时开启。Host 在加载后端并解析 Direct3DCreate9 之后、调用它之前读取 HostPlugins/plugins.txt。清单缺失或为空时不加载插件。修改清单后重启。示意清单如下，文件名仅为示例。

    Producer.dll +101
    Consumer.dll +101 @present
    Metrics.dll 102
    Other.dll *

每行一个直接位于该目录的 DLL。十进制数字独占 Channel，+ 前缀允许多个共享订阅，星号接收未分配消息。只有显式 @present 条目可申请一次 D3D9 Present 的调用权，冲突条目被拒绝。插件异常禁用后保留路由，避免错误转投。每个 DLL 可以任意访问 Host 进程，原生崩溃或阻塞仍可影响全部插件。

在包含 plugins/host/hev2.h 之前定义 LDB_BUILD_PLUGIN。导出 LDBHostExtensionGetApiV2。声明唯一非零 pluginId、requiredCaps、optionalCaps 和 eventMask。onStart 通过持久服务表检查 granted，返回 FALSE 时必须自行撤销已注册的请求。订阅事件按清单顺序执行，后置与销毁事件反序执行。事件、消息及其数据指针仅在回调内借用。不得阻塞、重入桥或把 D3D9 调用转移到其他线程。

- plugins/host/host_extension_client_api.h 定义 V2 Ordered Stream。Activate(2) 确认有接收者，Submit 成功仅代表发布。实时状态见 [Latest State](HEV2-LATEST.md)。
- plugins/sdk/v2/ldb_device.h 定义后端可选导出。onStart 注册，DeviceCreated 后按实际 VkDevice 查询。普通链的额外队列仅可使用自有资源。原图须使用下文独立的 BORROW 接口。无空闲队列时查询结果不含 COMPUTE。
- plugins/sdk/v2/ldb_gpu.h 定义 Host 服务。通过 queryInterface(LDB_GPU_V2, LDB_GPU_REVISION) 获取。只在 BeforePresent 中提交同队列只读命令。插件负责布局恢复、屏障及自有命令缓冲生命周期。最多 64 个在途提交。Reset 或销毁时一次排空限时一秒。超时后隔离该设备，保留在途引用直到后续轮询确认完成，最迟可能保留至进程结束。
- LDB_CAP_EXCHANGE 通过 queryInterface(LDB_EXCHANGE_V2, 1) 提供同一 BeforePresent 分发期间的 16 个资源槽。生产者先执行。消费者按生产者 ID 和 topic 读取本设备的只读 D3D9 资源。回调异常撤销本次发布。只接受同一 D3D9 流已排好序的工作。
- LDB_CAP_PRESENT_ONCE 提供一次性调用。插件未调用时 Host 补调，重复调用返回首次结果。后端导出存在时 repeatFrame 可请求 1 至 4 次 WSI 输出，复用同一颜色源。遇到延迟跟踪、GDI 回退或获取失败时实际次数可能减少。返回值仅表示 D3D9 调用结果。

## 呈现、命令和遥测

- 申请 LDB_CAP_PROVIDER 的插件必须同时声明 @present 和一次性 Present 回调。插件负责通过后端导出注册 WSI 函数表。详细协议见 plugins/sdk/v2/ldb_wsi.h。注册按进程独占，Create、GetImages、Acquire、QueuePresent、Destroy 同属一个 Provider，重建会重新协商。要求真实 Vulkan Swapchain 及原有信号语义。主动释放时保留代码和状态，直到所有交换链退役且 Release 返回 1。转发过的 Present 不能重试。
- 在设备主交换链的 onPresent 中可用 scheduleIdle 设置 1 至 1000 毫秒间隔。主交换链包括 `IDirect3DDevice9::Present`，以及经同一设备 `GetSwapChain(0)` 指针确认的 `IDirect3DSwapChain9::Present`（L4D2 的常见路径）；其他额外交换链不提供调度入口，确认失败时保留原生路径。仅当原生 Present 成功且下一条命令尚未到达时，Host 在 FIFO 等待期间调用插件。插件返回自己持有、格式和尺寸与后缓冲相同、非多采样的 D3D9 RT。后端直接显示这张图，不旋转游戏后缓冲。不支持部分窗口复制或开启 DXVK 延迟跟踪的交换链。回调返回空、输出失败或下一条命令到达即停止。操作在 Host 消费线程串行执行。需要在 FIFO 忙时继续输出的插件可选择下文的 scheduleWorker。空闲间隔不等于显示刷新周期。
- plugins/sdk/v2/ldb_pass.h 每设备允许一个 Pass 注册者，可选择 Draw 前后和最终 Blit 前的 secondary 命令缓冲入口。record 运行于 CS 线程，禁止调用 D3D9 或自行提交。只能按图像用途访问并恢复布局。retired(token,1) 表示 GPU 工作已完成。未完成的工作限制在 64 项。注册、卸载和终止语义见头文件。
- LDB_CAP_TELEMETRY 开启按设备的前一帧 CPU 耗时快照。通过 queryInterface(LDB_TELEMETRY_V2,1) 查询。时间单位为纳秒，排除回调中嵌套的原生 Present 耗时。Reset 成功后清除前一代数据。
- 两个诊断插件在 plugins/examples/hev2_field.cpp。它们测试资源发布、读取、遥测和透传。WSI 和 GPU Pass 验证由 tests/hev2_raster.cpp 通过软件 Vulkan 完成。

## 边界和验证

renderFrameId 表示 Host 的 Present 区间。presentId 表示插件处理的 D3D9 调用。两者都不能用于判断物理显示或 GPU 完成。FIFO Draw 事件不含 DirectSpan 批处理。插件自有快照支持跨队列交接和有界历史租约。原图跨族仅开放受限 RT 接口，完整 GPU 阶段事件和实际显示时间反馈仍未覆盖。插件不得根据预留常量假设能力可用。

运行 bash tests/hev2_offline.sh 可验证本地逻辑。传入完整生成目录 .deps/dxvk-remix/bridge/src 可同时验证源码接入。Windows 原生检查、匹配的 Client 和 Host 构建由 hev2.yml 执行。hev2-dxvk.yml 生成真实 Remote DXVK，检查导出及 DirectSpan 软件光栅结果。hev2-probe.yml 使用指定构建的后端做颜色像素、深度映射、队列、Fence、Present 和 Reset 验证。软件验证不能证明硬件性能或显示节奏。

## 已交付版本与验收证据

[下载固定版本 ZIP](https://raw.githubusercontent.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/da33fc977cf65a2b3e1dcec7a498ea80c828542f/LDB-HEV2-x64-validation.zip) · [实机操作说明](HEV2-FIELD.txt)

| 组件 | 验证来源 |
|---|---|
| x86 Client、x64 Host | [452d672b 构建](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52700446417) |
| x64 DXVK 2.6.1、诊断插件和 ZIP | [c8507fdb 联合验证](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52701467037) |
| 同版本 Host、Client、Windows DLL 和跨位宽测试 | [c8507fdb 离线检查](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52701467032) |

软件 Vulkan 验证使用独立测试进程加载实际后端和两枚插件。DirectSpan 测试核对了 5882 个着色像素。互操作测试获取深度资源并复制颜色像素，读回 0xff112233。早期探针的 4 次 WSI 呈现对应 4 次 GPU Pass 录制和退役。启用独立调度后次数随测试时序变化。两个诊断插件各报告一次资源共享、零次失败，Observer 报告一次路由。测试进程只在一次 Present 上使用 Host 回调，其他输出由后端测试直接调用。没有运行完整游戏，也没有得到帧时间分布。

### 本地复核

在本分支源码根目录用 Python 3 运行。第一条只读 ZIP，不解压或执行文件。第二条读取一次新启动生成的两份日志。测试前备份并移出旧的 HEV2-*.log，避免日志追加导致跨次混合。

```text
python scripts/hev2_verify.py --zip LDB-HEV2-x64-validation.zip
python scripts/hev2_verify.py --logs "游戏目录/bin/.l4d2bridge"
```

检查包括整包 SHA-256、CRC、BUILD.json 内各文件摘要、架构、插件顺序和默认配置。日志检查要求所有设备正常销毁，Reset 后代次前进，两个插件快照一致，资源共享数和路由数与回调数一致。timings 为零时不能推断性能。此检查不读取或发送任何游戏目录以外的用户信息。

后续 CI 仅做检查，已移除一次性分支上传步骤和构件上传。后端工作流在同一任务内验证生成的 DLL，不再下载历史 Client 和 Host 进行打包。验证包未承诺 LDGF 或 AsyncWarp 二进制兼容性。仍需在目标硬件上分别测量插件关闭、单插件和双插件场景，并完成长时运行、切图、窗口变化及真实插件联调。

## x64 快照交接和历史租约

在获得 GPU 能力的插件中同时查询 `queryInterface(LDB_GPU_CHAIN_V2,1)` 和 `queryInterface(LDB_GPU_V2,1)`。后者提供完成查询和释放。链提交只允许在 BeforePresent 的 Host 派发线程执行。不要并发使用授予本插件的计算队列，也不要把其他插件的 owner ID 用于提交。

1. 每个设备、交换链和内容流使用独立的 `ldb::History<4,16>` 实例，头文件为 `plugins/sdk/v2/ldb_history.h`。单线程调用。用 advance 设置正的单调代次。设备或交换链变化都递增代次。reserve 按严格递增的真实帧号预留槽，按槽号管理自有图像或缓冲。满时跳过本次采集，按保留窗口主动调用 retireThrough。
2. 在图形队列的 record 回调中将同帧输入复制到槽内，恢复原图布局。消费者只能读取插件自有快照。跨族时用 VK_SHARING_MODE_CONCURRENT 并列出两个族。消费者命令池必须匹配实际授权族。无授权时明确选 owner=0 并用图形族录制。插件提供一个新的未触发二进制信号量。Host 在生产提交中发信号，消费提交在 ALL_COMMANDS 等待。没有向插件转移 DXVK 独占图像的所有权。
3. 每次预留都调用一次 `commit(slot,epoch,frame,token,hr==S_OK)`。S_FALSE 表示仅生产提交成功，保留 token 并丢弃内容，等完成后销毁信号量。禁止用 SUCCEEDED 判断可发布性。没有提交时 token 为零。
4. 在派发线程调用 poll。生产完成判据只在 completion 返回 S_OK 且 release 成功后返回 true。此时两个提交均完成。acquire 按代次和帧号取得独立读者令牌。CPU 读取结束调用 release(lease,0)。异步读者返回唯一非零凭证，由插件维护凭证到最后一次 GPU 使用的 Fence 或 Timeline 值的映射，在 poll 的第二个判据内非阻塞检查。只有 recycle 回调允许销毁或复用槽内资源。结束使用前禁止重置 Fence。
5. 代次切换后旧读者仍须归还。BeforeReset 或 DeviceDestroy 回调到达时 Host 已排空或设备已丢失，先 advance 退役整代，再仅对该设备已被 Host 退役的生产凭证按已结束处理。设备丢失时丢弃内容。插件独立提交的读者仍需自己的最终完成证明。超时、未知状态和无效 token 不能当作完成。Host 排空超时将隔离设备并保留引用。容量固定，不保证未归还的槽能在固定时间内复用。

运行 `bash tests/hev2_offline.sh` 复现模拟双队列、部分提交、延迟终态和多读者回归。开发分支 hev2-dxvk.yml 中的 HEV2_HISTORY_PASS 输出 separate 和两个队列族。separate=0 只覆盖同队列回退。软件 Vulkan 结果不能代替硬件跨族及游戏验证。

## Remote DXVK 的 D3D9 渲染事件

使用 `plugins/sdk/v2/ldb_render.h`，从匹配的 d3d9vk_x64.dll 动态查找 `LdbHev2RegisterRenderV2` 和 `LdbHev2ReleaseRenderV2`。缺少导出时禁用该能力。注册键为非零插件 ID 和 DeviceCreated 提供的 D3D9 设备地址。整个后端最多同时注册 32 项。每项使用独立的事件掩码和调用方设备代次。没有订阅该类事件时跳过绑定采集和注册表锁。

- 在 DeviceCreated 后注册。BeforeReset 和 DeviceDestroy 时注销。注销返回 0 时检查注册键，有在途回调时保留模块与用户数据，稍后重试。成功重置后按新代次重新注册。回调抛异常会关闭该项，仍须注销。
- 每次调用的前后事件共用 operation，after=1 时 result 有效。失败调用也会报告。operation 是后端局部序号，不能直接当作 Host drawId、帧 ID 或 GPU 完成凭证。BeginScene 和 EndScene 表示场景边界，一帧可能包含多组。
- targets 为 4 个当前颜色目标，depth 为深度，textures 的 0 至 15 为像素纹理，16 为位移贴图，17 至 20 为顶点纹理。SetRenderTarget 的 index 为槽号，destination 为请求绑定对象。使用前后目标和返回值判断是否真正发生变更。
- StretchRect 报告源和目的表面。仅在其内部发出 Resolve 命令时嵌套 LDB_R_RESOLVE。index=1 表示中间图像，此时 destination 为空。普通拷贝不触发 Resolve。回调在 D3D9 前端同步执行，不能据此判断 GPU 已执行。最终输出前的 GPU 插入仍使用 ldb_pass.h。
- DrawPrimitive 和 DrawIndexedPrimitive 在 C50 共用绘制函数中配对。普通调用和通过 M107 到达该函数的 DirectSpan 绘制都能观察到。UP 绘制仍在 D3D9 入口配对。没有为批次解码或预检生成绘制事件，不能据此推断批次内全部状态变化、隐式绑定变化或所有内部 Resolve。回调在设备锁内运行，只可读取本次提供的元数据，不可调用 COM、保存借用对象、阻塞或重入。不同线程的回调可能并发。

运行 `bash tests/hev2_offline.sh` 检查订阅过滤、回调在途注销和异常隔离。开发分支的 HEV2 DXVK x64 software raster 使用 tests/hev2_render_probe.h 检查真实 D3D9 入口、绑定变化、无效目标、普通拷贝和四倍多采样 Resolve。

## DXVK 命令列表提交和完成

从匹配的 x64 Remote DXVK 查询 `LdbHev2WatchQueueV2`、`LdbHev2ReadQueueV2`、`LdbHev2StopQueueV2`。函数类型和事件见 `plugins/sdk/v2/ldb_submit.h`。缺少导出时关闭观测，继续原生提交。

- Watch 使用插件 ID、VkDevice 和非零订阅代次。每个插件在同一设备最多一项，整个模块最多 32 项。Reset 前和设备销毁前 Stop，重新注册使用新代次。停止订阅丢弃旧队列，旧提交的迟到结果不会写入复用槽。
- 调用 Read 批量拉取。每项最多 192 条记录。空间不足时跳过整次尝试并累计 missed，已接收的尝试预留结果与终态空间。使用 token 配对，允许多个提交交错。插件不会在提交线程上收到同步回调。
- BEGIN 表示提交线程准备处理命令列表，设备丢失时可能跳过实际提交。RESULT 报告 DXVK 命令列表的提交结果，非零时此序列终止，不能据此释放资源。成功时 graphics 和 transfer 对应 DXVK 内部两条时间线的目标值。
- FINISH 报告完成线程原有的双时间线等待结果。只有该阶段 result 为 0 才能确认这次命令列表已执行完成。非零状态、缺失事件或停止订阅都不能证明完成。帧提示 frameHint 可为零，不保证对应 Host 帧号。命令列表与 Vulkan 单次提交、Draw、Present 和物理显示均无一一映射。该服务不追踪插件自行提交的命令，也不替代快照提交凭证。
- 未订阅时不采集绑定和时间线事件，不追加 GPU 等待或 IPC。订阅使用有界内存和短临界区，实际性能需在游戏中测量。

离线复现使用 `bash tests/hev2_offline.sh`。开发分支软件 Vulkan 工作流通过 `HEV2_SPAN_PASS` 检查普通调用、真实 DirectSpan 绘制和被拒批次，通过 `HEV2_QUEUE_PASS` 核对提交结果、等待终态和时间线值。使用下文的关联表将实际录制的 Draw 对应到提交。

## 独立输出工作线程

适用于 x64 Remote DXVK 的设备主交换链，即 `IDirect3DDevice9::Present` 或经 `GetSwapChain(0)` 确认的同一设备 `IDirect3DSwapChain9::Present`。只有清单指定的唯一 `@present` 插件通过 onPresent 获得调度入口；额外交换链和确认失败路径仍为空指针。

1. 在 onStart 用 `LdbHev2RequestDeviceV2` 把 `LDB_DEVICE_WORKER` 与需要的其他标志合并申请。授权后 DXVK 在设备创建时开启 D3D9 多线程锁。未申请时沿用原始创建标志。已开启多线程保护的设备也可直接使用。设备锁有开销，默认不添加。
2. 通过 `call->size >= sizeof(LDBPresentCallV2)` 和非空函数指针检查匹配的 Host。仅在 onPresent 内调用 `call->scheduleWorker(call->scheduleContext, intervalMs, surfaces, count)`。参数为 1 至 1000 毫秒，以及 1 至 4 张同设备、与后缓冲同尺寸和格式、非多采样的独立默认池渲染目标。提交后视为只读。禁止传入游戏交换链图像。返回 1 表示 Host 接受并持有 COM 引用。返回 0 时保留原生路径。与 scheduleIdle 互斥。Host 仅在确认主交换链后填充这些调度函数指针，额外交换链不改变原生 Present 参数。
3. 仅当本次原生 Present 成功且插件正常返回后，Host 才启动定时输出。独立线程循环使用指定表面，错过周期时跳过追赶。它不依赖 FIFO 等待超时，不轮转游戏后缓冲，也不代表新的游戏帧。仍走 DXVK 原有 WSI 和 GPU Pass 路径，不另建交换链。工作线程没有调用游戏侧插件的入口。GPU Pass 和 WSI 回调仍须遵守各自的线程约定。
4. 下一次 Present、BeforeReset、DeviceDestroy 或呈现插件停用时，Host 先取消定时器，等待在途输出返回，再由 FIFO 线程释放表面。工作线程在空闲时休眠。准备阶段失败会回滚引用，运行时输出失败会停止调度，留到上述边界回收。Host 不补发已经执行过的原生 Present。COM 引用释放不表示 GPU 已完成，插件自有的 Vulkan 工作仍按最终凭证退役。
5. 不支持部分复制和延迟跟踪交换链。设备锁竞争、显卡驱动或 WSI 阻塞仍会推迟输出及交还控制权。两次原生 Present 之间可以异步发布新的表面列表。仍需一次成功的原生 Present 启动。

运行 `bash tests/hev2_offline.sh` 检查持续有序消息、失败回退、部分申请回滚、反复启动撤销及 Reset 隔离。Windows 软件 Vulkan 探针使用持续就绪的模拟 FIFO 和真实 DXVK 状态读取，再完全停止新输入，分别检查 WSI 成功计数，最后恢复一次原生调用。HEV2_WORKER_PASS 的计数反映队列呈现请求被接受，不能推断物理屏幕刷新或游戏帧时间。

## 输出源动态发布

匹配当前头文件的唯一呈现插件检查 `call->size >= sizeof(LDBPresentCallV2)`，只复制 `updateWorker` 函数指针和 `presentId`，其余上下文仍在回调返回时失效。首次 scheduleWorker 成功且对应原生 Present 完成后，生产线程可以调用 `updateWorker(presentId,revision,surfaces,count)`。不能在 GPU、WSI、后端回调或持有设备锁时发布。

- 提交 1 至 4 个已就绪且只读的独立 RT，要求同初次调度。以非零、严格递增的 revision 发布完整替换列表。重复、过期、并发、失效代次以及部分固定失败返回 0，保留原计划。返回 1 表示已经固定并排队，允许发布者释放自己的 COM 引用。
- 在下一次输出边界切换，待处理列表只保留最新版。工作线程不会释放最后一个 COM 引用。旧列表由下一次发布者或 FIFO 停止路径回收。取消时先关闭入口，等待在途更新和输出退出后释放。输出线程继续按原间隔运行。回收 COM 引用不能作为 GPU 最终完成证明。
- 列表发布不承诺每个版本都会显示。不能重写仍在使用的资源，停止插件前必须先结束自己的发布线程。后端失败会停止额外输出并保留下一次原生 Present。

## Draw 与 GPU 命令列表

同时启用渲染事件和队列订阅。通过 `LdbHev2ReadDrawLinksV2` 读取 `LdbDrawLink`，用 operation 匹配已观察到的渲染事件，再用 epoch 和 token 匹配同一队列订阅的 RESULT 和 FINISH。epoch 是队列订阅代次，渲染代次由渲染订阅单独提供。不要凭帧号、顺序或最近一次事件猜测关联。只有匹配的 FINISH 成功才表示该列表已完成。

支持共用 C50 绘制路径和两类 UP 直接绘制。实际发出单次 cmdDraw 或 cmdDrawIndexed 后才记录，零图元或未提交的调用不生成链接。未订阅时不为命令列表分配 ID 数组。每个录制列表和每个订阅读取队列各有 4096 条上限。独立读取两个游标，并检查各自的累计 missed。过载时可能缺失链接，不可把缺失解释为执行失败。取消订阅会丢弃积压，重新订阅后只匹配本次收到的 operation。

## 独占快照的双向交接

使用 `queryInterface(LDB_GPU_CHAIN_V2,2)` 获取 `LDBGpuRoundTripApi`。revision 1 的双提交接口仍可用于并发共享资源。revision 2 使用两个不同的全新二进制信号量和三个命令缓冲区。Host 核对实际授权队列族，在提交前创建三个 Fence，同一令牌覆盖已提交的全部工作。

1. 图形生产命令将 DXVK 同帧输入复制到插件私有的 VK_SHARING_MODE_EXCLUSIVE 图像，恢复原图，私有图像置于 GENERAL。用 `ldb::ImageHandoff` 记录图形端 release 和消费端 acquire。
2. 消费端等待第一个信号量，使用快照，恢复 GENERAL，反向记录 release 和图形端 acquire，发出第二个信号量。同族路径省略所有权屏障，保留两个信号量。交接范围必须相同。
3. 图形队列等待第二个信号量并执行归还命令。仅在提交返回 S_OK 且 completion 返回 S_OK 后允许按图形族所有权复用。S_FALSE 表示只提交了前缀，必须排空令牌并销毁私有快照和信号量，不得重新发布或复用。设备丢失和未知状态沿用设备退役约定。

CHAIN 各版本均禁止将 DXVK 借用原图直接传给消费队列。测试 HEV2_BARRIER_MOCK_PASS 检查模拟的双向族索引及范围，HEV2_EXCLUSIVE_PASS 记录实际使用的族和回读像素。同族结果不证明不同队列族硬件行为。

## 原图分配与失败恢复核对表

开发代码 8e73b1af，Reset 探针 583dc898。首期 ZIP 保持原版本。新接口要求匹配的 x64 Host 与 Remote DXVK。在 BeforePresent 使用事件中的 deviceGeneration，按设备查询 GPU 服务。旧后端缺少独立 Pin IID 时返回 E_NOINTERFACE，可选择原有图形队列读取路径。

- LDB_GPU_PIN_V2 第 1 版支持默认池单层单 mip Surface。Host 先让 DXVK 物化延迟清屏，再核对设备、图像句柄并保留 DxvkImage 及当时的 DxvkResourceAllocation。每次借用随提交令牌退役，调用方仍负责记录屏障和恢复布局。禁止跨回调保留原图句柄。固定分配不能防止后续写入，历史内容应使用快照。
- 身份由设备代次、图像序号和 DXVK 底层存储版本组成。版本源为 DXVK 的 32 位视图更新计数器，扩展到 64 位并加一。它不是内容版本，不能跨进程比较，也不能用于处理底层计数器回绕。Reset 成功后旧代请求在录制前拒绝。
- LDB_GPU_CHAIN_V2 第 3 版叠加上述固定分配与第 2 版私有快照协议。三个 Fence 预先创建，持有队列锁期间只对 Vulkan 保证无副作用的主机或设备内存不足重试。消费和归还各至多一次，生产命令不重放。无逐帧全局等待。

| 结果 | 调用方处理 |
|---|---|
| UNTOUCHED | 未启动交接，允许回退 |
| RETURN_QUEUED | 归还已排队，completion 返回 S_OK 后才能复用 |
| DISCARD | 排空已提交前缀，销毁私有快照和信号量 |
| UNKNOWN | 同时保留不确定提交的 Fence，禁止复用，完成后仅销毁。超时继续隔离，禁止推断已归还 |
| LOST | 停用该设备，走设备丢失清理，禁止重试 |

不论 HRESULT 如何，非零令牌均需退役。令牌释放只放弃查询权。Host 仅在确认完成或设备丢失后释放分配。插件自有命令和资源也必须保留至对应证明成立。上述 CHAIN 接口的原图没有离开图形族。原图转移的额外约束是消费提交失败后必须能独立执行空消费交还，归还无法确认时还必须阻断 DXVK 对原图的所有后续访问，包括已排队的工作。单独保留分配或禁用插件不足以实现此保证。

### 对照两份提案

| 范围 | 当前能使用 | 仍缺或需验证 |
|---|---|---|
| 加载与 IPC | 多插件、能力查询、有序流、最新状态 | 真实游戏中的并发与退出压力 |
| 设备协商 | 原生上下文、队列和预定义能力申请 | 通用实例扩展与设备特性链协商 |
| 原生资源 | 颜色、深度、同帧读取、Surface 固定分配、快照历史、分离存储 VB/IB 读取 | 原图跨族硬件验证、大型直接映射 Buffer、子资源和材质状态访问 |
| 渲染与命令 | D3D9、DirectSpan、批处理事件、Draw 关联、提交与完成、Draw 前后及最终 Blit 前 Pass | 任意阶段注入及完整绑定状态，跨 Client、Acquire、生成帧与显示的统一追踪 |
| 呈现 | 独占 Provider、重复输出、独立线程和动态源 | 真实窗口切换、异常回退和物理显示节奏 |
| 遥测与性能 | Host CPU 时间与提交事件 | 全帧 GPU Timestamp、实际显示反馈、原生与空插件及透传组的平均值和 P95/P99 |
| 后续扩展 | 可选模块 | 光追资源、几何和骨骼数据仍属预留 |

运行 bash tests/hev2_offline.sh 覆盖模拟故障和引用计数。Windows DXVK 软件光栅工作流验证实际图像、队列和 Reset。独立队列需看 separate，跨族需核对两个不同的 family 值。软件结果不覆盖物理 GPU 故障和游戏实机。

本轮 [桥接与离线回归](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52824440406) 四项通过。[Reset 集成日志](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52824594710/job/163518630765) 显示颜色与深度固定分配 81 次，80 次更新读回正确，Reset 后拒绝旧代并读回新图 ff789abc。私有快照 separate=1、families=0/0，归还后像素 ff468ace。故障注入来自模拟提交函数，没有在驱动中制造设备丢失。

## 受限原图交接与可选观测

以下能力仅在开发分支，首期验证 ZIP 不包含这些变更。加载可信插件，先查询所需接口并检查返回值。

### 原图交接

从 48a681c0 起，LDB_GPU_BORROW_V2 第 1 版要求匹配的 DXVK Guard IID、BeforePresent 当前代次、独立计算族授权和一个非共享单采样单层单 mip 颜色 RT，图像须允许传输源用途。缺少这些条件时应在提交前选择图形队列读取或私有快照。普通 GPU 与 CHAIN 的契约不变。

1. 使用两个全新二进制信号量和四个互异的主命令缓冲。插件在 record 中用本次返回的原图、真实布局和队列族构造 ldb::BorrowBarriers。调用 begin，在消费命令的 GENERAL 布局下只读，再调用 end。结束全部录制，返回图形释放命令。禁止直接提交。Host 无法检查不透明命令内的屏障，插件必须严格遵守协议。
2. Host 在同一队列锁内提交释放、消费、归还。若消费提交因 Vulkan 主机或设备内存不足且未生效，改交一次只含成对屏障的救援命令。若图形归还提交遇到同类错误，重试一次。无全局 GPU 等待。开始前失败且 UNTOUCHED 可原生回退。RETURN_QUEUED 需令牌完成才可使用结果。S_FALSE 且 RESCUED 只恢复所有权，消费没有执行，禁止发布结果。
3. 释放生效后仍不能安排归还时返回 ISOLATED。无法确定提交结果时为 UNKNOWN。实际设备丢失为 LOST。这些状态均终止本设备的后续使用，禁止同设备回退或 Reset，需重建设备。无论 HRESULT 如何，保留命令和引用并退役非零令牌。未知提交的 Fence 未确认时继续隔离。外层 D3D9 的 DEVICELOST 也可能表示软件隔离，不能作为物理设备丢失或 Fence 完成的证明。
4. 隔离在释放队列锁之前生效。后续 Host 提交、DXVK 队列待提交项及 D3D9 Present 和 Reset 受阻。被拒命令列表只清理和通知，不产生 GPU 完成事件。隔离以前已提交的列表仍等待实际时间线。

### 观测边界

- 从 1d5f877e 起，LdbRenderEvent 可选尾部包含 16 路流、偏移、步长、频率、索引、顶点声明和着色器绑定。检查 size。仅限同步观察，不保留指针，不代表 UP 顶点内容或底层 VkBuffer 访问权。
- ldb_timestamp.h 提供插件自有 TimestampPair。每个在途主命令一个查询对，在渲染通道外调用 begin 和 end，提交成功且令牌完成后 read。检查 timestampValidBits 和 timestampPeriod，不使用 WAIT 位。单次间隔短于计数器回绕周期。只测量被包围的图形队列工作，不是全帧或上屏耗时。
- 从 ab98aca7 起，ldb_display.h 的 DisplayTracker 由 WSI Provider 持有，最多同时跟踪 16 条交换链，每条 32 个图像索引。成功创建后 created，获取成功或 SUBOPTIMAL 后 acquired，转发前对每个图像 presenting，销毁前 retiring。零表示未知。可携带明确的设备代次、来源帧和输出帧。没有可靠映射时留零。呈现失败仍消耗此次身份，不能据此重放。尚未自动贯通 Client 和物理显示。

## 原生顶点与索引缓冲区

开发提交 53fc477b 增加 LDB_GPU_BUFFER_V2 第 1 版。要求同版 x64 Host 和 DXVK，首期 ZIP 不含此功能。现有图片读取与 CHAIN 接口不变。

1. 声明 GPU 能力。通过 queryInterface(LDB_GPU_BUFFER_V2,1) 获取 LDBGpuBufferApi。在 DeviceCreated 调用 enable(device)，检查 S_OK。仅在该设备之后创建的独立 GPU 存储默认池顶点和索引缓冲区上增加 VK_BUFFER_USAGE_TRANSFER_SRC_BIT。未开启时沿用原生用途。未开启、旧后端和不支持的资源允许降级。
2. 在 BeforePresent 使用该事件的 deviceGeneration，传入同一设备的有效 D3D9 资源数组和 record 回调。最多 8 项。回调须同步返回当前图形队列族的可执行主命令缓冲区。按 usage 只读，使用绝对字节范围 [offset,offset+length)。禁止假设 VkBuffer 起点就是 D3D9 资源起点。记录先前写入到读取、读取到后续写入的屏障。禁止自行提交、回调重入、跨队列移交和保存原生句柄。
3. 设备代次与 bufferId 标识逻辑缓冲区。storageGeneration 来自 DXVK 分配版本，使用底层 32 位计数，不能推断回绕。uploadSerial 仅跟踪 D3D9 暂存上传，不覆盖任意 GPU 写入。Host 固定 COM 引用、DxvkBuffer 和对应分配，直到提交完成或真实设备丢失。固定分配不冻结内容。若需历史数据，在该命令内复制到独立快照。
4. 通过 LDB_GPU_V2 的 completion 和 release 管理每个非零令牌。失败且返回非零令牌仍需安全退役，禁止发布结果。超时不代表 GPU 已完成。主动放弃令牌后插件仍负责自己的在途资源。
5. 第 1 版不接受未解锁、尚有脏区、直接映射、系统池、托管池和非 VB/IB 资源。直接映射时游戏可能继续通过 CPU 写入，同一分配上的异步读取没有可靠排他保证。事件中观察到的指针不得保留到 BeforePresent，调用者必须另有合法的资源引用。

复现入口为 tests/hev2_raster.cpp 的 probeBuffers。两轮读回使用相同的两个对象，每轮在偏移 16 处写入不同的 32 位值。第二次提交前不等待第一次令牌，释放调用者引用后再统一退役并检查四个值，同时核对上传序号和资源标识。测试不强制底层存储更换，也不证明不同队列族上的 GPU 行为。

[53fc477b 桥接与离线检查](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52844937155) 四项通过。[Windows DXVK 软件光栅](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52844937135/job/163587699992) 记录 HEV2_BUFFER_PASS、HEV2_NATIVE_RASTER_PASS。旧设备代次与锁定中的第二项均被拒绝。

## Draw 前后 GPU 注入

x64 开发分支沿用 LdbHev2RegisterPassV2 导出。以下版本号仅指 Pass 结构。原有 version=2 仅在最终 Blit 前执行。需要选择阶段时传入 LdbStagePassV2 的 base 地址，base.size 填整个扩展结构的大小，base.version 填 3，reserved 清零。stages 可组合 LDB_PASS_BEFORE_DRAW、LDB_PASS_AFTER_DRAW 和 LDB_PASS_FINAL。空掩码和未知位均被拒绝。

- 通过渲染事件接口订阅所需的 Draw 类别，保留观察者直到最后一次目标调用返回。没有渲染事件操作号的绘制不会触发 Draw Pass。订阅按设备共享，插件应在回调中核对目标操作号。跳过的零图元调用没有命令流边界。
- 按照 LdbStageFrameV2 的首成员取回扩展帧。两个绘制边界使用相同的 operation，各自有独立的 token。Draw 回调中 frameId 为零，最终 Blit 回调中 operation 为零。操作号表示绘制尝试。核验实际执行仍需关联命令列表及完成事件。
- Draw 入口借用当前 RT0，限非共享、单层、单 mip 且有已知布局的图像。按 usage 只读并恢复原布局。自有计算、复制或图形工作必须符合 Vulkan secondary 命令缓冲在渲染通道外执行的规则。不可重入 D3D9、直接提交或跨回调保存原图。回调返回空跳过本次工作。非空时必须按 token 等待独立退役证明。
- 选择 Draw 阶段会切断当前渲染通道并恢复 DXVK 状态，可能增加 GPU 开销。避免无选择订阅。无活动 Draw 注册者时不为该功能拆分通道。重新注册时，旧代命令不能转给新注册者。阶段分别判断容量和注册状态，不能假定两个回调必然成对到达。
- tests/hev2_pass_probe.h 和 tests/hev2_raster.cpp 在 Draw 前写两个相同的字，Draw 后只覆盖第二个字。读回同时核验顺序、两个退役令牌和渲染事件的操作号。该探针覆盖 DrawPrimitiveUP，不能代替对所有游戏着色器、MSAA 目标和实际硬件性能的验证。

开发代码 c80b7a44 的 [桥接与离线检查](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52856667995) 四项通过。[Windows 软件 Vulkan 集成](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52856667903/job/163627572371) 记录 operation=8 对应 list=6，两个阶段标记和两次退役均通过，原有最终 Blit 路径录制与退役均为 19 次。具体序号和次数仅代表这次运行。

## Host 至 WSI 的输出身份

在同版 x64 Host 和 Remote DXVK 上，Pass 结构版本 4 起可以从最终 Blit 回调读取 LdbOutputFrameV2。原有结构版本 2 和 3 仍按各自的长度读取。设备号、Client 命令 UID、Host 设备代次、渲染帧号和调度 Present ID 在 Host 调用时确定，按值传入 CS 线程。mode 为 1 表示原生或重复呈现，2 表示空闲输出，3 表示独立工作线程输出。动态源 revision 随实际消费的计划切换，初始值为零。commandUid 可以回绕，不可独立用作长期标识。

使用版本 5 的 LdbStagePassV2 注册时，将最终回调参数视为 LdbLinkedFrameV2 的首成员。只允许用 target 核对图像身份，不得录制访问该交换链图像的命令。需要 WSI 关联的插件在同一个 DisplayTracker 上依次调用以下方法。

1. 创建成功后调用 created，GetImages 返回完整图像数组后调用 images。
2. 成功 Acquire 或 SUBOPTIMAL 时调用 acquired，最终 Blit 录制回调中同步调用 link。关联以设备和真实目标 VkImage 为键，不匹配、重复、歧义或缺失时不推断来源。
3. 转发 QueuePresent 前逐图调用 presenting。每次关联只消耗一次。销毁前 retiring，下一次获取清除旧关联。

这些字段描述调度来源。mode 1 现覆盖 `IDirect3DDevice9::Present` 和经确认的主交换链 `IDirect3DSwapChain9::Present`；空闲与工作线程输出仍分别使用 mode 2 和 3。独立生成图像的内容来源需生产者自行标记。未经过 Host 路由的直接 D3D9 调用没有 Host 身份。未引入新的 Client 端 64 位帧计数器，也未提供物理扫描输出时间。使用原有命令流，无额外逐 Draw IPC。

## 动态 Buffer 快照

查询 LDB_GPU_BUFFER_V2 第 2 版并在资源创建前调用 enable。分离存储资源复用第 1 版路径。对于直接映射且已解锁的默认池动态顶点和索引缓冲区，Host 在帧边界复制内容到独立的主机可见、一致性内存，提供只读传输源。flags 中的 LDB_GPU_BUFFER_SNAPSHOT 表示快照。回调只可访问初始化过的字节范围。原始存储代次与缓冲区 ID 不代表该快照的原生句柄。直接映射的 uploadSerial 统计被接受的写锁，不能视为完成时间。

单次快照最多 1 MiB，进程内在途快照逻辑数据总计最多 16 MiB，不含分配对齐等开销。拒绝锁定中、未记录写入、待回读或仍有 GPU 写入在途的直接映射输入。调用者必须保证没有并发 CPU 写入。此路径有 CPU 复制开销。失败时按未获得资源处理，不得改读原映射地址。快照与提交令牌一起退役。

开发验证入口包括 tests/hev2_dynamic.cpp 的计划切换、tests/hev2_wsi.cpp 的乱序获取与重用、tests/hev2_raster.cpp 的两次 DISCARD、快照上限与归还，以及 tests/hev2_wsi_probe.h 的独立输出关联。具体通过状态以相应提交的 CI 结果为准。

## 有序 Client 标记与筛选式注入

### 按需关联 Client 帧号

生产者与 WSI 插件约定独占的有序消息 channel 和 type。生产者在激活 IStream 后，在相应的 Present 之前调用 ldb_extension::SubmitFrame(stream, channel, type, clientFrameId)。使用非零 64 位编号，每个 Host 渲染帧发布一次。该助手使用现有有序消息通道，未开启时不产生流量。成功只代表发送端接受了消息。

接收者在 onMessage 里把 LDBMessageV2 传给同一 DisplayTracker 的 clientMessage(message, channel, type)。按设备、代次和 Host 渲染帧号索引，保留最近 64 个标记，每个跟踪器对应一个生产者。重复相同标记可接受。相同键下冲突的编号被标为未知。最终 Blit 调用 link 时冻结当前关联，presenting 返回的 source.clientFrameId 为零时表示未知。已冻结的数据不受后续淘汰影响。先前标记被淘汰后不为新的输出猜测编号。独立工作线程的编号描述调度来源，无法推断生成图像本身由哪些游戏帧合成。

### 在拆分通道前筛选 Draw

LdbFilteredPassV2 的 stages.base.version 填 6，size 填完整结构大小，stages.stages 至少包含一个绘制阶段。传入 stages.base 地址注册。select(context, operation) 在 D3D9 前端锁内同步调用，位于前置观察事件之后和绘制命令进入 CS 之前。只做快速判定，禁止阻塞、重入或保留借用对象。返回零同时跳过两个 Draw 注入点，原绘制与提交关联仍保留。非零沿用第 5 版的录制帧布局与独立退役规则。选择回调期间注册槽保持存活。回调异常使注册进入排空状态。

### 验证范围

- [42dfac8b](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52897802953) 修复直接映射顶点缓冲区的误拒绝。DXVK 支持软件顶点处理时可能预留存储写用途，读取前同步命令流并检查实际在途写入、锁定与回读状态。
- [cdba511c](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/52897944780) 在软件 Vulkan 下验证了两次原始绘制和一次选中注入、DISCARD 换代、16 MiB 快照上限与归还。该次日志匹配 3 次原生输出及 14 次工作线程输出，包含 7 次更新源。次数随运行时序变化。
- 后续测试按进程拆分动态与显示探针，共用同一构建。动态探针另测 NOOVERWRITE 保持原分配。Client 标记联合探针复用相同 UID，采用进程内 IStream 适配器接入 Host 分发，不覆盖真实双进程传输。独立结果以对应提交 CI 为准。


## 主交换链显式 Present 的独立输出调度（研究分支）

研究分支 `research/hev2-swapchain-output` 处理 L4D2 通过 `IDirect3DSwapChain9::Present` 呈现时，旧路由因 `chain != nullptr` 一律隐藏调度入口的问题。本分支不改变 `LDBPresentCallV2` 的布局、大小或版本，也不改变原有 Present 参数、返回值和 `call->swapchain`。

### 确认与路由

- `IDirect3DDevice9::Present` 的 `chain` 为空，仍视为设备主交换链。
- 显式 `IDirect3DSwapChain9::Present` 仅在 Host 对同一设备调用 `GetSwapChain(0)` 并确认 COM 指针相等后，才在 onPresent 中暴露 `scheduleIdle`、`scheduleWorker` 和 `updateWorker`。
- 额外交换链、确认失败、确认回调未安装或后端没有输出函数时，三个函数指针均为空，照常执行原生 Present。不能简单删除 `!chain` 门槛。
- 确认只使用 Host 进程内已有的 D3D9 对象，不新增 Client/Host IPC，不查询后缓冲描述，不等待 GPU 或 Fence。显式路径每次 Present 多一次 `GetSwapChain(0)` 指针确认；它与随后的 D3D9 Present 使用同一设备锁，锁竞争和逐帧开销必须在实机测量。
- 不在 Host 缓存主交换链指针，避免 Reset 或交换链重建后误用旧对象。每次显式 Present 重新确认，Reset 后自然跟随新主链。

### 后端复用

现有 `LdbHev2OutputSurfaceV2` 已固定通过 `device->GetSwapChain(0)` 调用 `D3D9SwapChainEx::Hev2Output`，因此确认后的主交换链可直接复用现有 WSI、最终 Blit 和 GPU Pass 路径，不需要新建交换链或增加导出。`Hev2Output` 继续拒绝游戏后缓冲、非默认池、非渲染目标、多重采样、尺寸或格式不符、部分窗口复制和延迟跟踪交换链。

### 生命周期

- 每次 Present 进入路由时先取消现有空闲请求并停止已启动的工作线程，再执行原生 Present；BeforePresent、BeforeReset、DeviceDestroy 和呈现插件停用也会取消调度。
- OutputWorker 的启动只在原生 Present 成功后发生。取消时先关闭入口，等待在途 pin、update 和 output 返回，再由 FIFO 线程释放 COM 引用。
- 动态 `updateWorker` 仍只接受已启动计划的所有者、递增 revision 和完整固定成功的表面集合。Reset 或销毁前不会开始新的 pin，也不会在设备释放后继续使用旧计划。
- 额外交换链 Present 会取消已有主链调度，但不会获得调度入口，因此不会把输出导向非主链。
- GPU Pass v5 的 origin 仍按 Host 调度来源填写：原生或重复呈现为 mode 1，空闲输出为 mode 2，工作线程输出为 mode 3。最终 Blit 的目标仍来自 DXVK 当前主交换链。

### 离线与 CI 验证

本地执行 `bash tests/hev2_offline.sh` 全部通过，覆盖变化如下。

- `tests/hev2_present.cpp`：验证无 chain 时不调用确认回调；显式非主链、确认抛异常、确认回调缺失时三个调度指针为空；确认主链后 scheduleIdle 正常计时输出；确认主链后 scheduleWorker 启停和 pin 释放正常；下一次非主链 Present 会停止已启动的工作线程。
- `tests/hev2_host.cpp`：验证真实 Host 的 `isPrimarySwapchain` 对 `GetSwapChain(0)` 失败、空指针、同一指针和不同指针的行为及 AddRef/Release 平衡；验证 `routePresent` 只在确认主链时暴露三个函数指针。Linux 测试命令行补充 `-pthread`，使包含 OutputWorker 的 Host 单元测试可链接。
- `tests/hev2_dynamic.cpp`：验证显式主链上的 scheduleWorker/updateWorker、revision 切换、origin source 和 mode 3 保持。
- `tests/test_m129_plugins.py`：静态检查确认不再使用 `outputSurface && !chain` 作为调度条件，且 Host 安装主链确认函数。
- `tests/hev2_raster.cpp`、`tests/hev2_worker_probe.h` 和 `tests/hev2_wsi_probe.h`：增加通过真实主交换链执行显式 Present 的工作线程和动态源探针；WSI 探针按每个工作线程 plan 的 presentId 跟踪 revision 2 替换，允许下一个 plan 从 revision 0 重新开始。

在 Linux 上用 MinGW 交叉编译和 Wine 做了补充验证（不是 MSVC，也不是实机）：

- x64 MinGW 编译 `tests/hev2_present.cpp`、`tests/hev2_host.cpp`、`tests/hev2_wsi.cpp`、`tests/hev2_ownership.cpp` 和 `plugins/examples/hev2_field.cpp` 通过；`hev2_present.exe`、`hev2_host.exe`、`hev2_wsi.exe`、`hev2_ownership.exe` 在 Wine 下运行通过。`tests/hev2_raster.cpp` 用 MinGW 加 Vulkan 头文件可完成编译链接，但未运行。
- x86 MinGW 编译 `tests/hev2_present.cpp`、`tests/hev2_host.cpp`、`tests/hev2_latest.cpp` 通过；本机 Wine 缺少 32 位运行库，未运行 x86 可执行文件。
- 按固定版本 `2b1a284f8453baa2bd193709b67e5183074c74ba` 准备 DXVK v2.6.1 后，依次执行 `hev2_dxvk.py` 与 output、idle、wsi、pass、read、render、submit overlay，全部通过。该步骤只验证源码 staging，未编译 DXVK。

推送分支 `research/hev2-swapchain-output` 后，Windows GitHub Actions 在提交 `b8fc41fa707a8a03a6754cc70c0da5f66b02a331` 上全部通过：

- [HEV2 离线检查](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/53288464286)：Linux portable 与 Windows offline 测试通过，包括 MSVC x86/x64 编译与 `hev2_present`/`hev2_host` 运行。
- [HEV2 DXVK x64 软件光栅](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/53288464224)：编译固定 DXVK v2.6.1 与 Host/Client 插件后，在 Windows 软件 Vulkan 上运行 `hev2_raster`，`dynamic=0 integration=0`，日志包含 `HEV2_PRIMARY_SWAPCHAIN_OUTPUT_PASS`、`HEV2_WORKER_ORIGIN_PASS`，并通过成对插件日志与路由校验。
- [HEV2 x64 field kit](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/53288464229)：重新构建匹配的 x64 Host、x86 Client、DXVK 后端与诊断插件，通过同一 raster 探针并打包。产物 `LDB-HEV2-x64-swapchain-b8fc41fa.zip` 已追加到 `downloads/hev2-zip` 分支（提交 `281d02c67d48d7ab6e9675261d9e9480c2beca6f`），可通过 [raw 链接](https://raw.githubusercontent.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/downloads/hev2-zip/LDB-HEV2-x64-swapchain-b8fc41fa.zip) 下载。

### 未验证项与风险

Windows 软件 Vulkan CI 已覆盖显式主链探针与真实 DXVK 构建，但仍未在真实 L4D2 与真实 GPU 上验证，不能据 CI 结果推断已完成实机支持。

- L4D2 实际 `IDirect3DSwapChain9::Present` 路径中的主链确认、窗口切换和长时间运行。
- 工作线程输出期间发生 Reset、设备丢失、插件停用和进程退出时的真实锁顺序与回收时序；当前 raster 探针在 Reset 前先由下一次 Present 取消工作线程。
- 多线程设备锁下 `GetSwapChain(0)`、工作线程输出和 FIFO 原生 Present 的竞争及帧时间开销。
- 真实额外交换链、部分窗口复制、延迟跟踪和 GDI 回退组合。
- 真实显卡驱动下的输出结果、延迟与性能回归。

分支 `research/hev2-swapchain-output` 已推送远端并触发上述 CI，未合并到 `feature/host-extension-v2` 或 `main`。后续应在匹配的 x64 Host、Remote DXVK 和 Windows 实机上运行 field kit，并单独记录显式主链的帧时间、Reset 和退出压力结果。

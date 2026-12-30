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
- plugins/sdk/v2/ldb_device.h 定义后端可选导出。onStart 注册，DeviceCreated 后按实际 VkDevice 查询。额外队列仅可使用自有资源。无空闲队列时查询结果不含 COMPUTE。
- plugins/sdk/v2/ldb_gpu.h 定义 Host 服务。通过 queryInterface(LDB_GPU_V2, LDB_GPU_REVISION) 获取。只在 BeforePresent 中提交同队列只读命令。插件负责布局恢复、屏障及自有命令缓冲生命周期。最多 64 个在途提交。Reset 或销毁时一次排空限时一秒。超时后隔离该设备，保留在途引用直到后续轮询确认完成，最迟可能保留至进程结束。
- LDB_CAP_EXCHANGE 通过 queryInterface(LDB_EXCHANGE_V2, 1) 提供同一 BeforePresent 分发期间的 16 个资源槽。生产者先执行。消费者按生产者 ID 和 topic 读取本设备的只读 D3D9 资源。回调异常撤销本次发布。只接受同一 D3D9 流已排好序的工作。
- LDB_CAP_PRESENT_ONCE 提供一次性调用。插件未调用时 Host 补调，重复调用返回首次结果。后端导出存在时 repeatFrame 可请求 1 至 4 次 WSI 输出，复用同一颜色源。遇到延迟跟踪、GDI 回退或获取失败时实际次数可能减少。返回值仅表示 D3D9 调用结果。

## 边界和验证

renderFrameId 表示 Host 的 Present 区间。presentId 表示插件处理的 D3D9 调用。两者都不能用于判断物理显示或 GPU 完成。FIFO Draw 事件不含 DirectSpan 批处理。当前没有独立无输入帧调度、完整 WSI Provider、跨队列租约、历史帧保留、完整 GPU 阶段事件和实际显示时间反馈。插件不得根据预留常量假设能力可用。

运行 bash tests/hev2_offline.sh 可验证本地逻辑。传入完整生成目录 .deps/dxvk-remix/bridge/src 可同时验证源码接入。Windows 原生检查、匹配的 Client 和 Host 构建由 hev2.yml 执行。hev2-dxvk.yml 生成真实 Remote DXVK，检查导出及 DirectSpan 软件光栅结果。hev2-probe.yml 使用指定构建的后端做颜色像素、深度映射、队列、Fence、Present 和 Reset 验证。软件验证不能证明硬件性能或显示节奏。

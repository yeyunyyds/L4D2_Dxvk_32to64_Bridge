# LDB v2.0.0 · Host Extension V1

M129 移植自 LDB 84784fa。两个公开头文件与 LDGF 的 research/ldgf-c19-steam-logs 分支一致。仅提供通用扩展接口，帧生成、捕获及生产者插件由 LDGF 提供。

## 启用

使用经过 M126、M129 源码阶段的配套 Client 和 Host，Host32 还需要 M127 阶段。旧版 M126 包和 M127 补丁均不包含此接口。修改 bin/.l4d2bridge/bridge.conf 后完全重启游戏与 Host。

```ini
server.plugins = True
```

默认 False。仅加载一个用户信任的本机插件，执行权限与 Host 相同，无沙盒、无热卸载。相对于 Host 所在目录，Host64 使用 HostPlugins/LDBHostExtension.dll，Host32 使用 HostPlugins/x86/LDBHostExtension.dll。需要对应位宽的 DLL。x86 请用 .def 导出无名称修饰的 WINAPI 入口。

## Host 接口

参见 plugins/host/host_extension_api.h。导出 LDBHostExtensionGetApiV1，检查版本、结构尺寸并填充 onEvent。消息插件还须导出 LDBHostExtensionOnMessageV1。事件覆盖设备创建与销毁、设备及交换链 Present 前后、Reset 与 ResetEx 前后。回调在 Host 命令线程同步执行，禁止重入桥、长期阻塞、跨回调保存借用指针。Reset 前释放相关资源，失败时不可继续使用旧对象。C++ 回调异常会关闭分发，原生访问违规仍可能导致进程退出。

## 生产者与 IPC

参见 plugins/host/host_extension_client_api.h。x86 生产者在真实 D3D9 代理设备上用 StreamGuid 调用 QueryInterface，取得 ldb_extension::IStream。仅在原渲染生产线程的 API 调用之间操作，禁止在 DllMain、工作线程、未完成的命令或 Reset 内调用。RAW 模式仍有跨线程终止风险。

1. 调用 Activate(1)，使用 0xff01 等待相同 UID 的响应，最长 5 秒。缺少消息导出会拒绝激活。设备销毁前 Release 流引用。
2. 成功后调用 Submit(channel,type,data,size)。channel、type 必须非零，载荷允许 1 至 16384 字节。消息只传值，禁止传递指针或进程句柄。使用固定宽度字段，双方自行约定消息格式和版本。
3. 0xff02 使用现有 Device FIFO，普通命令在 Writer 锁内先提交已积累的 Remote-DXVK 批次，再发布消息。Host 在消费到该 UID 时借用载荷并同步回调。返回 S_OK 只表示发布成功，不证明插件处理完成、GPU 执行完成或帧号对应。传输失败不要自动重发。

## 验证

对两套生成目录运行 python -B tests/test_m129_plugins.py <bridge/src>。源码检查无法替代 Windows 运行测试。后续应验证插件缺失、错误 ABI、仅生命周期、激活拒绝、1 字节与 16 KiB 消息、越界拒绝、跨线程提交、两种 Writer 的前后 Draw 顺序、Reset 重建与关闭插件时的高压性能。

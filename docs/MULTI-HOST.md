# LDB 多插件 Host 实验版

基于 v2.0.0，使用正式版 Client、双位宽 Remote DXVK 2.6.1 和重新编译的 Host32 / Host64。仅供离线验证。该包预设 server.plugins = True，client.m125Raw = False。主线在正式版之后增加的退出弹窗选项未合入本实验。

## 安装和回退

退出游戏和 Host，备份启动参数并移走原 bin/dxvk_d3d9.dll 和 bin/.l4d2bridge。将本包 bin 合并到游戏目录。使用 -vulkan -insecure -windowed 离线测试，该参数会关闭 VAC 安全模式。回退时恢复整组备份和启动参数。仅使用可信插件，DLL 与 Host 权限相同。

## 清单

相对于 bin/.l4d2bridge，64 位使用 HostPlugins，32 位使用 HostPlugins/x86。每个目录独立配置，使用与 Host 位宽相符的插件。每次修改后完全重启。

- server.plugins = False 时跳过加载。
- 缺少 plugins.txt 时按 V1 约定加载 LDBHostExtension.dll。只安装原有 LDGF 插件的用户可以沿用原目录。
- 多插件时将 plugins.example.txt 复制为 plugins.txt。清单存在时仅按其内容加载，空清单关闭所有插件。示例中的插件需自行安装。

```text
LDBHostExtension.dll *
Capture.dll
Metrics.dll 101 102
```

一行一个 DLL，文件名可用英文字母、数字、下划线、连字符和点，须直接位于插件目录。空白分隔，# 开始注释。文件名后留空表示仅接收生命周期事件。数字表示独占消息 Channel，范围为 1 至 4294967295，按十进制填写。星号接收未分配的 Channel，最多一个。请先向插件作者核实实际通道，避免占用旧插件的消息。重复文件、无效通道、与已加载插件冲突的条目整行跳过。加载失败请查看 Host 日志 LDB_HOST_EXTENSION。

## 接口和审查结论

- 继续使用现有 V1 头文件和 Device FIFO。Activate(1) 确认设备可使用消息流，Submit 成功只表示已发布。插件如需确认目标在线，应通过另行约定的应用层机制确认。没有匹配接收者的消息会被丢弃。
- 初始化后固定插件列表，数量受进程资源限制。设备创建、Present 前和 Reset 前按清单正序调用，销毁及对应的后置事件逆序调用。适用于成对保存和恢复状态。每个插件须自行恢复渲染状态，并在 Reset 前释放相关资源。
- 已启用的单插件直接调用，多个插件同步串行执行。消息按 Channel 查表，最多投递一次。已禁用插件原来占用的显式通道保持保留，防止错误转投。事件分发成本随插件数增加，回调耗时直接计入 Host 工作量。
- 每个 DLL 必须导出 LDBHostExtensionGetApiV1。声明消息路由还需 LDBHostExtensionOnMessageV1。回调抛 C++ 异常会禁用对应插件，模块保留到进程结束。原生崩溃、死锁、状态污染仍可影响整个 Host。禁止重入桥、跨回调保留借用指针或执行阻塞操作。
- 实机验收依次对照关闭插件、原单插件、清单单插件、多插件。记录三档帧率、切图、Reset、退出和消息归属。32 位与 64 位分别验证，先核对各插件独立运行结果。

LDB v2.0.0  |  求生之路 2 使用指南

一、安装或升级
  1. 在 Steam 中右键游戏，选择「管理」→「浏览本地文件」。
     找到 left4dead2.exe 所在目录，以下称为游戏目录。
  2. 退出游戏和渲染进程（Host），记下原来的 Steam 启动选项。
     将以下文件和目录移到游戏目录外备份（没有就跳过）。
       bin\dxvk_d3d9.dll
       bin\.l4d2bridge
     如果以前单独装过 DXVK，也请备份并移走游戏目录下的 d3d9.dll。
  3. 将完整包中的 bin 合并到游戏目录，保留游戏原有的其他文件。
     检查 bin\dxvk_d3d9.dll 和 bin\.l4d2bridge\bridge.conf 是否存在。
  4. 在 Steam 游戏属性中设置启动选项
       -vulkan -insecure -windowed
     从 Steam 启动游戏，Host 会自动运行。-insecure 会关闭 VAC 安全模式，
     请先离线验证。升级后先用新配置，再逐项恢复个人设置。

二、常用设置
  退出游戏和 Host，用记事本编辑 bin\.l4d2bridge\bridge.conf。
  找到已有设置并修改等号右侧的值，不要重复添加。保存后重新启动。

  切换渲染进程    client.testX86Server = False
    False 使用 64 位，True 使用 32 位。forceX64Server 始终保留 True。
  高性能命令写入  client.m125Raw = False
    True 可减少同步开销。跨线程写入可能导致游戏退出，出现异常请改回 False。
  设备锁          threadSafetyPolicy = 2
    0 跟随游戏，1 强制加锁，2 关闭设备锁。该项与高性能写入分别控制。
  本地插件        server.plugins = False
    只在安装可信插件后改为 True。插件与 Host 权限相同。
    64 位插件放在 bin\.l4d2bridge\HostPlugins\
    32 位插件放在 bin\.l4d2bridge\HostPlugins\x86\
    插件文件名为 LDBHostExtension.dll。

三、替换渲染后端（可选）
  完整包已含 Remote DXVK 2.6.1。需要测试其他版本时，退出游戏和 Host，
  选择配套后端包中的一个版本，把其中的 bin 合并到游戏目录。
  同时替换 d3d9vk_x86.dll 和 d3d9vk_x64.dll，切勿混用上游原版 DLL。
  要恢复默认后端，从完整包中重新复制这两个文件即可。

四、常见问题
  无法启动    检查是否误装到 bin\bin，再核对启动选项。先用完整包的默认配置和后端。
  游戏闪退    先关闭高性能命令写入，再关闭插件，逐项复测。仍有问题可尝试设备锁 1。
  邀请无响应  先按 Shift + Tab（默认快捷键）检查 Steam 游戏内界面。
              若打不开，检查 Steam 客户端和游戏属性中的界面开关。
              若能打开但邀请仍无响应，反馈时请注明 Steam 版本和 Host 位宽。
  反馈问题    请附上复现步骤、后端版本及同一次运行的游戏端和 Host 日志。
              https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues

五、卸载
  退出游戏和 Host，先保存个人配置和插件。移走本包的 bin\dxvk_d3d9.dll
  和 bin\.l4d2bridge，恢复备份文件与原启动选项。切勿删除整个 bin 目录。

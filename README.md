# LDB v2.0.1-test.2 · M126 双路径测试

基于 v2.0.0-rc.3。保留 UID 回绕修复、DXVK 2.6.1 和精简版命令格式。仅供离线实机验证。

## 安装

退出游戏及 Bridge，备份游戏目录中的 `bin/dxvk_d3d9.dll`、整个 `bin/.l4d2bridge` 和 Steam 启动选项。解开内层压缩包，将 bin 合并到游戏目录，四个二进制和配置一起覆盖。用 Steam 启动选项 `-vulkan -insecure -windowed` 离线测试，注意该选项会关闭 VAC 安全模式。回退时退出游戏和 Host，移走测试文件并还原备份和启动选项。

## 配置

修改 `bin/.l4d2bridge/bridge.conf` 后完全重启游戏和 Host。旧的三模式配置已移除。随包配置如下。

```ini
client.m125Raw = False
threadSafetyPolicy = 2
```

默认 False 使用普通 Writer 互斥锁同步追加。True 使用原始 M125 RAW，外线程接管活跃批次可能主动终止游戏。进程启动后固定策略，不自动切换。

两条路径均保留资源缓存、高频 Set 和固定格式写入。threadSafetyPolicy 独立控制设备锁，0 遵循游戏，1 强制开启，2 强制关闭。Writer 同步无法替代设备同步。

先测默认配置，原 RAW 稳定的用户可仅切换 client.m125Raw 为 True 做对照。保持场景与录制条件一致，记录空屏、尸潮和尸潮加手电三档帧率。另测多人进出、切图与重置，异常时保留同一会话的 Client 和 Host 日志。

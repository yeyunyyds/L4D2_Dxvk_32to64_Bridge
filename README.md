# LDB v2.0.1-test.1 · Writer 三模式测试

基于 v2.0.0-rc.3。保留 UID 回绕修复、DXVK 2.6.1 和精简版命令格式。仅供离线实机验证。

## 安装

退出游戏及 Bridge，备份游戏目录中的 `bin/dxvk_d3d9.dll`、整个 `bin/.l4d2bridge` 和 Steam 启动选项。解开内层压缩包，将 bin 合并到游戏目录，四个二进制和配置一起覆盖。用 Steam 启动选项 `-vulkan -insecure -windowed` 离线测试，注意该选项会关闭 VAC 安全模式。回退时退出游戏和 Host，移走测试文件并还原备份和启动选项。

## 配置

修改 `bin/.l4d2bridge/bridge.conf` 后完全重启游戏和 Host。旧布尔键不再读取。随包配置如下。

```ini
client.m125RawMode = 1
threadSafetyPolicy = 2
```

| 模式 | Writer 行为 |
|---|---|
| 0 | 在普通 Writer 互斥锁内追加命令 |
| 1 | 默认使用独占写入。外线程接管活跃批次时等待在途追加完成，当前进程后续使用模式 0。Client 日志记录一次 M125_WRITER |
| 2 | 原始单线程 RAW。外线程接管活跃批次时可能主动终止游戏 |

三种模式均使用资源缓存、高频 Set 和固定格式写入。设备同步单独由 threadSafetyPolicy 控制，1 开锁，2 关锁。Writer 同步无法替代设备同步。测试 Writer 时保持设备设置一致。

先用模式 1 测试多人进出、切图及手电，再用模式 0 对照。模式 2 供此前 RAW 稳定的用户对照。请使用外部工具记录同一视角帧率，保留同一会话的 Client 和 Host 日志。

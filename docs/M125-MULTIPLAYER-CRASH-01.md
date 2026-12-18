# M125 RAW 多人游戏加入阶段崩溃记录 01

用户报告进入多人游戏时崩溃一次。发生于游戏加载期间，与此前退出时的 necola.dll 异常分开跟踪。复现率及根因待确认。

## 样本归属

2026-12-18 07:46:49 UTC，原始附件 cc490372-1536-4933-b191-91990c2940b1.zip。配置为 threadSafetyPolicy = 2、client.m125Raw = True。Client 含 134 条 M125_RAW，Host 含 M111_HOST。两端均符合 M125 原版诊断特征，精简版及 RC2 已移除这两项输出。未取得二进制哈希，暂不计入 RC2 确认复现。

## 事件顺序

| UTC | 日志事实 |
|---|---|
| 07:46:49.019 | x64 Host 发生 0xc0000005 执行访问冲突，地址 0x180071150，模块未知。下一栈帧为 winmm.dll+0x21fb。故障线程无活动 Bridge 命令。 |
| 07:46:49.123 | Client 检测到 Host 退出，退出码 0xe04c3441。 |
| 07:46:49.132 | Client 等待队列失败，CreateTexture 的 UID 为 8098522，返回 0x88760868，server_responded=0。 |
| 07:46:50.622 | Client 开始记录 M106_COMMAND_ABORT，healthy=0，writer_ok=0。 |
| 07:46:50.805 | Client 在 engine.dll+0xea7ec 读取空地址，发生 0xc0000005。 |

首个已知故障在 Host。现有记录无法确定异常执行地址所属模块，也不足以将根因归于 winmm、纹理创建或 Writer 跨线程接管。仅记录事件，未改动运行代码或配置。

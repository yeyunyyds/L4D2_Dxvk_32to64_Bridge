# S2 M90 — FR6 Client 源端统计离线模块（可直接放入 M 的测量包）

完整复制整个 `measurement/s2_source/` 目录，不要只拿其中一个
.py 文件。**不包含任何 Client、Host、DXVK 二进制，也不会启动游戏**。
需使用真实 M87 已经完整采集的 Client 原始日志；如果 M90 本身
尚未集成 FR6，缺失日志必须标记 unknown，不允许写成 0。

运行（在任意 Python 3.11+ Windows/Linux 环境中）：

```powershell
py -3 .\measurement\s2_source\s2_m90_source_reduction.py --fr6-log "bridge-client.log" --build-info "M87-BUILD-INFO.json" --out "s2-source-report.json"
```

不用新驱动、新 DLL 或新游戏实机。原始日志必须与来源 x86 Client
PID、M87 官方 DXVK 2.6.1 编译身份对应；不要拿 M79 旧 3.2.1
或不同游戏进程的 Host 日志冒充 Client。可省略 `--build-info`
读取未署名的纯计数，但此时 provenance 不完整，不得合并游戏结论。

输出字段 `raw_original_api` 为原始 Setter 调用；
`existing_client_filtered` 是真正原有提前返回；
`generic_queued` 仅表示原始 DeviceBridge Generic 成功提交；
`native_queued` 和 per-family 物理发布量在 FR6 累计日志中
**未知（null）**。物理 PSCS 总量跨所有 Client writer，
不能把 Generic queued 当作 GPU 执行/屏幕帧数。
`additional_provably_elidable=0` 表示**没有新增删除的完整语义证明**，
绝不表示没有未来优化空间。

对于仅在实验室离线构造的有序 source event JSONL，
可以改用 `--source-events source-events.jsonl`。
仅将相同纹理身份/资源代次、或相同完整 Shader 寄存器范围与
数据摘要，标记为 **conditional state candidate**；
StateBlock、Get*、UID/回复、Reset、部分覆盖、资源生命周期、
未知调用都会中断候选窗口。结构候选绝不授权实际省略命令。

完整版本边界、旧 M87 原始七方法真实计数与 CPU-only OFF/ON
验证结论见项目文档
`docs/IPC-3.0-S2-M90-SOURCE-REDUCTION.md`。
所有实机 P99/FPS 只能用 M/S4 同进程/同场景真实显示帧数据。

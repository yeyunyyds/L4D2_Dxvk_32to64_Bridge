# M119 Writer 连续性验证

以 M113 DIRECT 配置为对照，M118、M117 和 M115 Ticket 均关闭。PROBE 保留 Writer 的普通锁与原有提交路径，只统计顺序。测试时每段稳定保持 20 秒以上。游戏运行和退出阶段分开评估。

## 读取结果

运行 `python scripts/analyze_m119.py session.zip`。先检查窗口时间和 draws，再按本次实际负载筛选，例如 `--draws 4000 4300`。draws 只包含索引绘制。每 120 次 Present 准入时输出 M119_RUN，配对同一计数周期的 M116_DELTA。缺项、记录数不匹配和含 Reset 的窗口单列。首尾和场景切换窗口需按时间复核。

- gates 是 Writer 普通锁获取次数，handoffs 包括普通命令和控制操作引起的线程变化。switches 只比较相邻成功的 typed 提交，others 是与该窗口第一个 typed 提交线程不同的调用次数。
- calls 是成功的 typed 提交次数，records 是提交输入记录数。breaks 统计相邻成功提交之间存在其他锁获取的间隔。commands 为进入普通命令准入检查的次数。
- rollover 和 external 分别为 typed 提交内部和其他边界触发的非空块发布次数。
- eligible 只包含单条、非上传、提交后仍有未发布数据且无借用的调用。同线程、同 Epoch、同块、无中间锁操作的连续 eligible 调用组成一段。每段首条以外计入 reuse。shortCalls / longCalls 分别统计长度不超过 4 / 至少 32 的段内调用数。窗口之间断开。
- reuse/calls 衡量这种分段策略可覆盖的提交比例。未测得锁竞争、锁独占成本或真实可节省时间。线程 ID 仅作诊断，不能授权并发写入。

## 后续决策

若两个高压场景都以长段为主，优先验证同一块内可撤销的生产权。必须通过外部写入、Reset、析构、线程退出和跨线程抢占的顺序及生命周期测试。若长段占比低，先定位断点来源。禁止跨 API 长持互斥锁。性能结论须来自关闭探针的同包对照。

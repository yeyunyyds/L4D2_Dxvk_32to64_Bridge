# S2 M93 · Source/Host 2.6.1 诊断与无损紧凑原型

**注意：不是游戏可替换 DLL / EXE，不能直接放进 L4D2 游戏目录。**

此 M93 独立模块包含可直接 include 的两个 C++17 header：
- include/s2_m93_lossless_compact.h：所有原始命令 UID、回复、Reset、payload 均保留的 bounded 编解码；自定义实验 envelope，不是实际 PSCS 原有 ABI。
- include/s2_m93_diagnostic_seam.h：默认 OFF，x86 Client 与 x64 Host 同源、只记录纯标量的多生产者有界采集，写 JSONL 必须在原始所有 Writer 停止后；溢出视为诊断失败。

还附有 real Windows x86/x64 两个独立 PE fixture、实际序列化字节及 x86 CPU 原始样本、Python 原始 Client→Host UID/HRESULT 归因工具、Shader partial overwrite/Texture generation 结构候选分析器与原先 FR6 总量分析器。每个文件都有 manifest SHA-256。使用 Python 3.11+：

    py -3 scripts/s2_m93_provenance.py --client YOUR-REAL-CLIENT-EVENTS.jsonl --host YOUR-REAL-HOST-EVENTS.jsonl --out source-host-correlated.json

    py -3 scripts/s2_m93_counterfactual.py --source-events ORDERED-ORIGINAL-SOURCE.jsonl --out no-elision-counterfactual.json

上面的 Client/Host JSONL **必须由实际 M96 分支按原始 code seam 捕获**，本 ZIP 中的 x86/x64 JSONL 只是跨架构 ABI/解析 **fixture**，绝不能当作已发生的 L4D2 场景。单独的 M87 FR6 累计日志不能推出 Native 成功发布、UID→回复或 Host 真实消费。

接入：由 M 在新的官方 DXVK2.6.1 同源 Client/Host 构建中 include header，并在原始 API、真正完成的 Native/Generic publication、真实 Client reply 与 Host 完成消费处调用 POD 采集。原有 Setter、UID、Wire 和 HRESULT 完全不改变；两个采集器默认 OFF。**不要移植到旧 DXVK3.2.1，也不替换冻结的 M90/M91 包。**

序列化测试若高复用可能省候选字节，但高 churn 可以完全没有字节收益且 CPU 增加。额外可证明合法删除的原始 IPC 命令目前为 0，原始 Bridge PSCS 物理字节和真实游戏 FPS/P99 仍未测。所有详情见仓库 docs/IPC-3.0-S2-M93-ORDERED-COMPACT.md。

# Remote DXVK 性能基线 · M120 LEASE

研究分支 `research/remote-dxvk-strict` 以 `baseline-m120-lease` 为当前性能基线，保留 `baseline-m113-direct` 作为早期对照。稳定版和默认配置不变。

## 复现 M120

- DXVK 2.6.1，构建提交 `57c883663a008548a7b2220e758fbb21c18812de`。[构建记录](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/50027750891) · [实机包](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/50027750891/artifacts/17103551364)（Actions 有保留期限）。
- 内层 M120-FIELD.zip SHA-256 为 `f72b49d90815559b92f89ddf769787dc0f2b7e49f060cd4d731ca16a458296ee`。
- 使用同包四个二进制及 M120-LEASE.bridge.conf。确认 client.m120Lease=True、M118_CLIENT fast=0 和 M120_LEASE。沿用 DIRECT 关闭载荷 FNV 校验的设置，存在漏检损坏风险。
- 原始实机日志包 SHA-256 为 `90f078428225ce6f45bfd1806c679b5afb9518a68de43d80bea59973231e7a34`。只保存汇总。

## M120 实机观测

全部 318 组记录满足 hits + slow = records。以下选用稳定区间，每个窗口包含 120 次 Present，按时间戳计算提交速率。该速率不直接反映显示器实际呈现时间。

| 指标 | 空屏 | 尸潮 | 尸潮加手电 |
|---|---:|---:|---:|
| 目测 FPS | 247 | 59 | 43 |
| 提交速率（帧/秒） | 247.11 | 58.43 | 43.38 |
| 窗口数 | 42 | 18 | 17 |
| 采样时长（秒） | 20.396 | 36.965 | 47.031 |
| 每帧索引绘制 | 337 | 2312 | 3963 |
| 每帧协议记录 | 2466 | 28879 | 46504 |
| 连续追加命中率 | 70.83% | 93.49% | 94.38% |

单次实机结果用作后续比较基准。不同版本的绘制负载有差异，尚未通过同场景交替测试分离全部收益。退出阶段记录到客户端异常。

## 验收 M121

同包 INLINE 启用资源令牌缓存和专用绑定、索引绘制入口，LEASE 关闭本轮改动，DIRECT 保留 M113 配置。优先比较高压场景，按每帧索引绘制和协议记录数核对负载。M121_INLINE 中 cached / binds 为直写绑定的缓存命中率，draws / 同窗口 M116_DELTA.draws 为直写绘制覆盖率。单次几帧波动不足以确认收益。高精度多人场景独立报告。

## 历史对照 M113 DIRECT

### 复现

- DXVK 2.6.1，构建提交 `4d62e075727a6e5e3f9006db7f1f82340fa1f3f9`。[构建记录](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49952651714) · [实机包](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49952651714/artifacts/17070349173)（Actions 有保留期限）。
- 内层 M113-FIELD.zip SHA-256 为 `d0ad827eb525f6d98047a831c192ac2f8e7d8ec2866bf83d04a5379a8f23ca72`。
- 使用同包四个二进制和 M113-DIRECT.bridge.conf。确认 M109_SOURCE 记录 mask=71、mode111=2、mode112=4。DIRECT 关闭载荷 FNV 校验，存在漏检损坏风险。
- 原始实机日志包 SHA-256 为 `d74e98182623b97e2a4bac3140cd8ada81416ec322a2a1b330e15873d6b98562`。仅保存汇总。

### 实机观测

| 场景 | 空屏 | 尸潮 | 尸潮加手电 |
|---|---:|---:|---:|
| 目测 FPS | 240 | 54 | 40 |

本次会话 294 秒。Host 采样 53 组，每组 512 块，平均每块 37 条记录、4737 字节。各阶段为全场景均值，无法单独归因到尸潮场景。

| 每块耗时（μs） | 入口 | 解码及 UID | 资源解析 | 执行 | 释放 | 总计 |
|---|---:|---:|---:|---:|---:|---:|
| Host | 0.333 | 0.860 | 2.648 | 3.076 | 0.940 | 7.856 |

每块平均使用固定槽 7.89 次，索引命中 5.26 次。Client 每次采样提交平均等锁 49 ns、写入 171 ns，开块平均 189 ns（计入写入）。

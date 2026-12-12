# M96 · S2 / S3 / S4 / M91 离线证据统一模块

中枢任务：[M91 基线 / M92 单变量 / M96 条件集成](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20#issuecomment-7650516061)。

本轮 **M96 不合入任何游戏运行时代码**。M89 在 M92 实测的预检成本呈双向变化：没有 Shader 常量的 v4 前缀减少重复资源查找（六组均节省），真 v5 前缀却因额外预扫而六组全部变慢；还没有真实游戏前缀分布、完整 Host CPU 或呈现 P99。按中枢准入条件，**M89 暂不得合入 M90 或正式版**。

## 可直接使用的四节点离线测量交付

源锁只接受以下已经通过独立 CI 的完整模块，避免重复构建或分别要求用户安装：

| 交付 | 原始通过 CI / SHA | M96 纳入内容 |
|---|---|---|
| S2 源端统计 | [#48966300856](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48966300856) / ZIP `f55bd1faf17cfd04b1b03f888905c92bb4bedf9a13b9b13db6955343f4562e30` | `measurement/s2_source/` 原始 FR6 日志解析及安全减量判定；只有实际 FR6 记录才有值 |
| S3 Host + DXVK | [#48965363229](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48965363229) / 原始分支 `research/ipc3-s3-m90-path-attribution` | `measurement/s3_paths/s3_review_m90_paths.py` 原始单会话 Host 路径、C63 和 S3 V8/V9 查看器 |
| S4 独立实机证据 | [#48965954610](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48965954610) / ZIP `37fd534f16f47a844eaf0dcaeb931996cc154fd85da1aa05b09126844a1aedb1` | `measurement/s4_m90.py` 和原始独立工具、C-v4-evidence 诊断配置、S4 M91/M97 分析文件 |
| M91 用户已上传日志冻结 | [#48968073844](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48968073844) / [PR #60](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/60) | `measurement/m91/` 六会话索引、原始 ZIP SHA 审查、三项稳定性问题 |

**M96 仅增加一个新的测量文件夹**，不会触碰你已经安装的 M90 Client、Host、DXVK 2.6.1 或 `bridge.conf`。S4 的专用 `C-v4-evidence.conf` 只用来核对接收器类型，不能用它的诊断开销当作正常 C 模式的 FPS。

## 构建、验收与使用限制

构建脚本 `scripts/package_m96_offline_evidence.py` 从两个经完整 SHA 检验的原始 S2/S4 源 ZIP 和固定的 S3/M91 代码封装所有工具；所有打包的文件都是 Python、Markdown、JSON、TXT 或配置，严格不允许 DLL、EXE 或隐藏嵌套 ZIP。输出有完整每文件 SHA256 清单；篡改一个脚本或多放一个文件即验收失败。

S3 Host 查看器只读取原始日志，不采集不存在的阶段时间；S2 原始 M90 并**未**启用 FR6，缺失的源端计数只能记为 `null`，不是零；S4 没有原始 PresentMon 显示帧 CSV 就不能计算 P99/1% Low；M91 原始 A 基线属于 M86，不能误标为 M90 同版本 A。

已有用户游戏日志不需重跑；稳定性故障（进图 KERNELBASE 报错、x86 退出 execute AV、1×1 DXT1 创建失败）仍由独立 M91 工作流跟踪。不要上传原始用户文件或用合成 CPU 结果宣称游戏提速。

后续如有 **完整 Host CPU、真 M89 命中率、相同游戏场景实际显示 P99** 等证据，才进入 M96 运行时改动的另一次单变量验收。没有净收益即停止，不合并到 M90。

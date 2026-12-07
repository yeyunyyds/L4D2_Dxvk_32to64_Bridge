# v1.3.6 — 发布候选 / Release candidate

状态：准备发布，尚未正式发布。main 与 GitHub 正式 Release 仍为 v1.3.5。仅经项目维护者后续明确授权，才合并、打 Tag 或发布 Release。

## 拟定更新说明 / Proposed release notes

- 优化 learned-aggressive (LG) 的资源身份捕获及 Parent 分配：仅在现有能力条件满足时执行，会话 fallback 后跳过不必要的新建记录；保持旧数据库格式、KEEP 决策、回收和恢复安全约束。
- 精简 Host Query GetData 临时缓冲分配、六类 Shader Constant 和 Query Issue/GetData 的 IPC 封包；保留原调用、返回值及同步语义。
- 优化 VB/IB Lock 元数据：常见单次 Lock 使用内联记录，多重 Lock 才按需分配 FIFO；保持 FULL_SHADOW、Lock/Unlock、上传内容及后端行为。
- 减少冗余 SetIndices、SetStreamSource、VS float constant 命令；仅符合安全条件时启用，各自可独立回退。
- 小型内联 VS/PS float constant 可参与现有 IPC C8 批量发布，保持指令、数据及顺序；外部上传与同步边界仍立即发布。
- 增加默认关闭的高频渲染指令归因诊断，并更新默认关闭的 StudioRender 模型诊断的已核验身份支持。
- 保留官方 DXVK 2.6.1 双架构参考后端及可替换后端设计、原有 Steam/ReShade 兼容路径、独立 L4N 插件。无新的必需插件、运行时线程或引擎 Hook；不改变默认 x64 Host、LG 策略或 IPC 协议。

English: Core bridge overhead refinements, conditional redundant-state elimination, and safe inline shader-float command batching. Existing resource recovery, ordering, backend selection, and optional plugin behavior are retained. No universal FPS or memory improvement is claimed.

## 安装与回退

完全退出游戏及所有 Bridge Host，备份 `bin/dxvk_d3d9.dll`、`bin/.l4d2bridge/` 及可选插件。

| 拟发布附件 | 用途 |
|---|---|
| `l4d2-bridge-v1.3.6.zip` | 首次安装，包含配套 Client / x86 Host / x64 Host、官方 DXVK 2.6.1 和默认配置 |
| `l4d2-bridge-patch-v1.3.6.zip` | 已有安装，优先选择；只更新配套三件套，保留运行配置、自选 DXVK、ReShade 和 retention DB |
| `l4d2-bridge-l4n-v1.3.6.zip` | 可选独立 L4N 插件，非本体依赖 |
| `SHA256SUMS.txt` | 正式发布时校验附件；候选包已有内部 SHA256.json / BUILD-INFO.json |

将包内 bin 合入游戏根目录。三个桥二进制必须同批更新。不要直接启动 Host EXE；沿用项目 README 的 Steam 启动与使用条件。已有用户不需更换 DXVK 或删除 retention DB。

新增默认开启的四个独立启动开关（旧 conf 缺省也启用，完整退出后修改）：

```ini
client.dedupIndices = True
client.dedupStreamSource = True
client.dedupVertexConstants = True
client.batchInlineShaderConstants = True
```

默认 C8、learned-aggressive、x64 Host、FULL_SHADOW；mapped shadow、额外诊断和 experimental drop 不作为新增默认策略。遇到异常先将相关开关设为 False 并完整重启。仅将 R4 开关设为 False 恢复 R3 发布策略；四项全部关闭只撤销 R3/R4，不等于完整 v1.3.5 回滚。完整回滚恢复同批旧三件套及必要备份。未知 Steam Renderer 身份仍按原有安全门处理。

## 证据与限制

- 已认可运行时基线：`15dad9c50ab4907c67c30c727e4f1f7c392a966c`；认可记录 `22ea0fa039348f5e427dbf8c4f95ac553ea68830`。参见 [开发记录](CORE-OPTIMIZATION-V140.md)。
- [CI 47733133543](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/47733133543) 七项全部通过，三种候选包存在；此证据属于该提交，不自动替代最终候选提交的校验。
- R3 实机记录显示 call-to-wire 差值；R4 实机与不匹配负载的 R3 比较显示平均独占 Shader 提交 span 成本约低 28%。均为诊断口径，不能当作 FPS 增幅或受控因果证明。R4 短会话正常结束，非长期或全硬件兼容保证。
- 纹理 hash/provider/row-copy Stage 3A/B 仍撤回。R5、直接动态 Lease、DXVK 策略修改、Host extension 和引擎模型修复均不纳入本次发布。64 位后端内存成本不作本版本已解决声明。

## 发布门槛（尚未执行正式发布）

1. 确认最终候选 commit 的完整 CI、配套包、版本/构建标识、source_commit、哈希和正式包说明一致。已有候选包不因文档更新而自动变成最终包。
2. 实机关闭诊断检查连续换图、动画、手电筒、Alt-Tab、常用插件与正常退出；如未进行对照 FPS/长期测试，发布说明不宣称该结果。
3. 获得维护者明确发布授权后，更新 README/LDBREADME/CHANGELOG 的正式版标记及链接，完成最终构建校验；保持现行默认后端与独立插件分发。
4. 使用仓库正式发布校验流程，确保 draft/tag 指向已通过验证的准确提交，生成 SHA256SUMS，核验附件后发布。当前不创建 draft、Tag、Release，不合并 main。

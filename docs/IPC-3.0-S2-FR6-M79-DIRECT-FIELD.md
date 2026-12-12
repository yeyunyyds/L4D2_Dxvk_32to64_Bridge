# S2 FR6 · M79 配对实机交付包（旧 DXVK 3.2.1 研究基线）

**用途**：无需再让 M 手动整合源码。一个 ZIP 同时包含 *此构建自身* 的
`bin/dxvk_d3d9.dll`（x86 Client）、`L4D2Bridge64.exe`、
`L4D2Bridge32.exe`、`d3d9vk_x64.dll`（对应的定制 x64 DXVK）、
默认关闭的 `bridge.conf`、采集工具以及每个文件的 SHA-256 清单。

这是 **M79 旧版定制 DXVK 3.2.1 配对组合**，**不是**未来的新官方
DXVK 2.6.1 版本。不要只取其中一个 DLL 来替换新版 LDB；不要将它与
其他 M79/M80、S1/S3 或正式版的 Host/DXVK 拼接。该构建只用于完成
这套匹配实现的实机链路验证，**绝不是正式发布包**。

## 安装与恢复（仅在关掉游戏和全部 Bridge Host 后）

1. 将完整 `S2-FR6-M79-READY-NOT-GAME-TESTED.zip` 解压到独立文件夹；
   不要直接从压缩包内执行脚本。
2. 打开 PowerShell，切换至**解压后的根目录**，运行：

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\measurement\Install-S2FR6.ps1 -GameRoot "D:\Steam\steamapps\common\Left 4 Dead 2" -Install
   ```

   安装器在修改游戏文件前核对 **所有** ZIP 文件的 SHA-256，检查
   实机测试文件确实属于同一编译身份，备份原有 4 个二进制和配置，
   然后一次性安装整套匹配文件。脚本不会启动 Steam/游戏，不修改
   任何其他插件，不会开启采集，更不会禁用超时或修复 M79 AppHang。
3. 安装器会输出 `S2-FR6-backup-...` 的完整备份路径；必须保留。
   需要回退时，先完整退出游戏/Host，然后执行：

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\measurement\Install-S2FR6.ps1 -GameRoot "D:\Steam\steamapps\common\Left 4 Dead 2" -RestoreBackup "D:\Steam\steamapps\common\Left 4 Dead 2\S2-FR6-backup-YYYYMMDD-HHMMSS-fff"
   ```

## 一次统一实机检查（原游戏直接启动，不强制用 launch 脚本）

所有运行使用**同一套安装二进制、相同地图、人物 MOD、游戏设置和
bridge.conf 中其他参数**。与 M 的高压采集整合，不额外重复测试其他
节点的实验包。保留原始日志而不是复制、重写日志中的 PID/时间。

**A（采集关闭）**：确认
`bin/.l4d2bridge/bridge.conf` 中

```text
experimental.m78Profile = A
client.s2Fr6Counters = False
```

运行已有 M 场景；正常进入地图、切换地图、退出游戏，记录实际游戏
PID、Host PID、构建来源、客户端/Host 原日志以及 Displayed-frame
PresentMon 原数据。默认关闭时没有 FR6 计数行是**正确现象**，不表示
未安装。

**A+FR6（同二进制采集开启）**：完全退出游戏和 Host，仅把

```text
client.s2Fr6Counters = True
```

再启动游戏，用与 A 一致的测试场景。新生成的真实 Client
`LDB S2 FR3 counts` 记录必须包含
`client_pid`、`checkpoint_uid`、`checkpoint_device`、
`checkpoint_reason`、`reset_commands_queued`、
`present_commands_queued`，以及 7 类 Shader/纹理原始、
真正已经去重、成功排队计数与**全 Client PSCS**物理块字节。
前 256 次之后每隔 256 个 **已排队** Present 输出一次检查点；
真正显示帧率必须使用 M/S4 原始 Presented/displayed 时间数据。

解析器（日志文件路径需替换为真实路径）：

```powershell
py -3 .\measurement\analyze_s2_fr3_client_log.py "D:\Steam\steamapps\common\Left 4 Dead 2\L4D2BridgeLogs\<实际日志>.log" --build-info .\measurement\S2-FR6-COMPILED-CLIENT-RECEIPT.json
```

实际游戏 Client PID 必须匹配现场进程；同一个游戏进程不要切换采集
配置，改动后完整重启。**Source 已排队 Present ≠ 屏幕实际呈现**，
`raw - skip - queued` 不等于可安全删除命令。需要对比实际
Host 执行路由、UID/Reset、呈现帧 P99/长帧和采集自身开销。若无法
保证两个测试具有同场景、同进程身份的可比性，输出 unknown，
而非 FPS 提升。

**异常优先**：若再次出现 M79 先前的 AppHangB1，
不要继续运行后续 A/B；保留完整日志、Windows WER 和
无响应时的真实线程栈/转储（若可获得），交由 M 判断。已知旧
M79 WER 只有应用无响应事件，没有原因堆栈；FR6 不是修复承诺。

## M 接入的已完成工作

- 完整 M79 配对源工作流在子分支编译 x86 Client、x64/x86 Host 和
  同一个定制 DXVK；通过现有 **7 种真实跨进程 DXVK 像素/UID/Reset**
  离线验证后，才能把 ZIP 标为 `READY-NOT-GAME-TESTED`。
- S2 低频观察器直接集成至 x86 Client 原始 Setter、Generic
  Command 结束和 PSCS 物理发布位置；默认完全关闭；
  `client.s2Fr6Counters` 由原始游戏 `bridge.conf` 初始化，只读取
  一次。观察器格式化/日志发生在**原始 Device writer lock 释放之后**。
- 新的 `S2-FR6-FULL-PAYLOAD.json` 针对包含
  `measurement/*.py` 在内的**每一个实际分发文件**计算哈希，
  使旧 M79 `BUILD-INFO.json` 没覆盖的采集脚本也被完整保护。
- 成功构建 ≠ 实机验证；实际运行、真实 FPS/P99 与观察器偏差，
  都必须从下一次统一实机数据判断。

**如果还没有整包 CI 全绿，不允许拿任何中间 DLL 安装。**

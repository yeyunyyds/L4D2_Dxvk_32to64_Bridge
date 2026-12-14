# LDB v1.3.8 上游 IPC1 高压对照实验

阶段为基线锁定，运行时代码仍为原 v1.3.8。唯一目标是评估原始 IPC 在高模群怪开灯时的实际成本。此分支独立于 M105，不改正式发布配置。

- LDB 基线为 [v1.3.8](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/tree/939bf4f102d5339fca0360f2f55a7267a64e2091)，提交 `939bf4f102d5339fca0360f2f55a7267a64e2091`。
- IPC1 直接取自 [NVIDIA dxvk-remix 的 Bridge](https://github.com/NVIDIAGameWorks/dxvk-remix/tree/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util)，提交 `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`，与本版 scripts/prepare_bridge.py 一致。
- 排除 LDB PR #6 及其后续修补版。v1.2.1 也不能代替上游原文。只移植 IPC，保留 LDB 的游戏适配与现有 DXVK 后端。

## 上游源码基准

以下为 bridge/src/util 下的 Git blob SHA，供构建前核对。核查最终编译输入，避免准备脚本再次覆盖上游文件。

| 上游文件 | Git blob SHA |
|---|---|
| [util_ipcchannel.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_ipcchannel.h) | `462334e4ff77762bab0aaf8c5841a3191bae3821` |
| [util_atomiccircularqueue.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_atomiccircularqueue.h) | `4be48dacb9e519919f7fe823e411584b656c52b5` |
| [util_blockingcircularqueue.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_blockingcircularqueue.h) | `3ed228a9889d109c7d867830406cfdc79ed0c542` |
| [util_circularqueue.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_circularqueue.h) | `e4a513ffb4c15e75cddcbeddaa5c3375474205c6` |
| [util_circularbuffer.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_circularbuffer.h) | `79310b6cf624e11fb6974999622a545280fe2dd4` |
| [util_bridgecommand.cpp](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_bridgecommand.cpp) | `a3bed63a88cbff78b5db8b7213b4373ea50bc8ec` |
| [util_bridgecommand.h](https://github.com/NVIDIAGameWorks/dxvk-remix/blob/9aa74f8dfad2188efbd0f717c64d9f8fa909787e/bridge/src/util/util_bridgecommand.h) | `a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38` |

## 移植边界及验收

1. 从独立的上游工作树准备实验构建。沿用原版命令队列和数据队列、发布及唤醒策略、回绕、同步和上传行为。隔离 LDB 补丁中的 IPC v2、UploadPool 与 C19 Native 覆盖。适配尽量放在外层，逐项说明不可避免的差异，保持原始 IPC 对照可追溯。
2. 双端同步构建。八项 Native 调用恢复到普通命令路径，核对 UID、HRESULT、回复顺序、Lock/Unlock、大块上传及释放。保留 v1.3.8 的非传输优化、画质及配置，列出无法独立保留的项。用独立构建标识避免与现版二进制混用。
3. 先验证 Windows Client32→Host64 的命令与数据对应、满队列、回绕、混合上传、切图、Reset、退出及连续画面。发生丢指令、花屏、卡死或数据错误时单列失败，不以错误帧计入性能。
4. 以未改动 v1.3.8 为对照，固定 DXVK 2.6.1、场景、模组与画质，分别比较空场景、群怪关灯和开灯。记录 FPS、实际显示帧时间 P99、每分钟超过 50 ms 的长帧、Client/Host CPU 与等待。关闭 Native 快路径也会影响结果，若需区分原因，再增加关闭 Native 的同版对照。小批损失和高压改善独立留档。

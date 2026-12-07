# v1.3.6 — 核心性能优化 / Core bridge optimization

- 精简 LG 资源身份捕获与 Parent 分配，保留现有回收、恢复及 V1 数据库格式。
- 优化 Query 临时缓冲与 Query / Shader Constant IPC 封包，减少不必要的堆分配和序列化开销。
- 优化 VB/IB Lock 元数据，保留 FULL_SHADOW、原数据内容及锁定语义。
- 有条件地去除冗余 SetIndices、SetStreamSource、VS float constant 命令；小型内联 VS/PS float constant 参与已有 IPC 批量发布，保留顺序与同步边界。
- 新增默认关闭的高频渲染归因诊断；更新已有可选 StudioRender 诊断的已核验 DLL 身份，不新增 Hook 入口。
- 保持默认 C8、x64 Host、learned-aggressive、官方 DXVK 2.6.1 双架构后端及独立 L4N 插件。四项新增优化可独立关闭并重启回退。

R3/R4 通过内部原生回归与短时实机验证。诊断记录呈现正向信号，但尚无严格同场景 FPS 对照或全硬件长期稳定性证明。未修改 DXVK 内存策略，不承诺固定性能或内存收益。

[安装与回滚](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/main/docs/RELEASE-V1.3.6.md)

已有安装优先使用三件套升级包，保留配置、DXVK、ReShade 和 retention DB。完整包、配套升级包、独立 L4N 插件及 SHA256SUMS.txt 分开提供。

English: Core bridge hot-path refinements, conditional state deduplication and inline shader-float batching. Existing resource recovery, IPC ordering, backend choice and optional plugin behavior are retained. No new hook entry points or fixed FPS improvement claim. Update all three Bridge binaries together.

# LDB v1.3.6 — internal core-optimization experiment

Status: frozen internal experiment, not a release candidate or public release. Main remains v1.3.5. The historical branch/file name refers to the original v1.4.0 plan, not the current version.

## Current baseline and scope

- Runtime baseline: `c0c3fb8036f1854c017ef0cbe840a4b5ae6c784c` (Stage 2 + isolated Stage 4A, including Stage 1). The v1.3.6 designation changes version/build identity and documentation only; production patch and tests are unchanged.
- Retained: descriptor-gated LG identity capture and Parent allocation, session-fallback fast path, aligned Host Query scratch, six known shader-constant packets, fixed Query Issue/GetData packets with submission failure handling, inline first VB/IB Lock record and lazy overflow FIFO, existing default-off Query timing attribution.
- Retain FULL_SHADOW, default optimizedDynamicLock=false, existing retention DB and recovery semantics, IPC ordering and protocol. No new hooks, workers or runtime options.
- Stage 3A/B texture hash/provider/row-copy changes remain withdrawn following suspected field regressions. Cause unproven. No S1 texture/retention redesign, Stage 4B, or further source-driven optimization is authorized for this frozen baseline.
- Prior isolated baseline parallel CI completed successfully. Stage 2 repeated field checks were normal; user reported no perceptible difference or new observed issue with initial Stage 4A testing. The available log did not establish the exact source commit or quantify performance. No FPS/loading gain or broad stability claim. Long-duration and repeated-map tests remain outstanding.
- Rebuild matching x86 Client and both Hosts and require the existing all-jobs gate for the new version identity. Keep the branch's candidate-only CI and all original checks. Do not merge main, tag, publish a Release, or update public distribution. Internal build artifacts are not a public release (repository visibility and Actions permissions still govern access).
- Resume only on explicit direction or a demonstrated problem. No additional S1 implementation in this version.

## StudioRender diagnostic follow-up (2026-12-06; paused)

- Commit `5aa717a445e8e1f06d31fd3d317e63eeecb50cce` adds the audited newer StudioRender identity to the existing opt-in diagnostic and updates inspection/test entry points. This is the only subsequent production patch change to the frozen Stage 2 + 4A baseline; no build/native/field validation yet.
- Source-guided model validation and a future standalone L4N ModelFix plugin are research directions, not implemented features. Source version equivalence and the historical crash root cause are unproven. LDB should remain a D3D9 bridge; migration is deferred, not completed. See [StudioRender research archive](STUDIO-MODEL-DIAGNOSTICS.md#2026-12-06-研究归档源码对照与职责分离暂停).
- User requested suspension. Documentation only; do not initiate further work or compilation. No main merge or public release.

## High-frequency rendering experiment R1 (2026-12-06)

Resume only the high-frequency IPC investigation requested by the user. R1 classifies existing Client submit and Host handler timing for ten rendering command groups. No new hooks, threads, wire changes, state filtering or runtime options. Existing Data Diagnostics provides opcode counts and bytes when separately enabled. C8 remains the default; R2 C16/C32 is configuration-only field comparison. R3 fixed packets, R4 state filtering and R5 buffer changes remain deferred until measured. R1 is a diagnostic baseline, not a performance claim. No StudioRender work resumed. See [API wait diagnostics](API-WAIT-DIAGNOSTICS.md#v136-r1--高频渲染指令归因实验).

## Historical development record

The following sections record the original experimental sequence; they are not a list of all active changes.

### Stage 1
Base: 399fa3d04d67b1534bd782cf5f7a2347127d7deb (v1.3.5). Experimental branch, no release or main merge.

- Gate LG creation-site capture and Parent creation with the same existing descriptor eligibility predicate. Ineligible resources cannot acquire a learned eviction decision; existing generic residency still owns them. No change to eligible fingerprint inputs, DB schema, recovery or wire protocol. Ineligible parent diagnostics may no longer be emitted.
- Replace bounded Host Query GetData heap scratch with aligned local scratch; preserve null data for zero-size polling, validation, HRESULT, S_FALSE and copied response. Existing extracted production query test checks all SDK result layouts and pending/error handling, with added alignment assertion.
- Enable existing Windows CI on this branch; production preparation, native correctness, PageBlock and normal build gates remain in place. Keep VERSION unchanged for this initial experiment; no publication requested.
- Deferred: module identity caching (module lifetime), per-mip recovery (KEEP missing-state contract), dynamic upload changes (measure first), query result caching (ordering semantics). No new hooks, threads, or leaked source code incorporated.

Acceptance: build matching x86 Client and both Hosts, pass native tests, compare against frozen v1.3.5 for map loading and gameplay; no claim of FPS gain before actual measurements.

## Stage 2 — production hot-path refinement

Source already suppresses many unchanged shader constants; do not add a second state cache. Use the existing known-packet constructor for all six shader constant setters, retaining field order, payload and reply contract; report failed publication. LG session fallback is monotonic, so skip new identity captures and Parent allocations after fallback (existing Parents remain responsible for recovery). Query Issue/GetData attribution uses existing default-off API wait diagnostics, including actual Host backend time; no new worker or protocol. No claim of game FPS benefit until paired field measurements. Dynamic direct upload and lazy mip restoration remain gated on semantic tests. Known 1x1 DXT1 and outdated Steam renderer hash are not this stage's scope.

## Stage 3A — packed texture hash

Replace per-row SHA-256 calls and heap Hasher allocation in eligible full surface uploads with one hashBytes call over the already packed logical IPC bytes, before blob publication. A packed-size mismatch leaves the hash failed, triggering existing conservative KEEP. Preserve row copy, color diagnostic behavior, shared-heap behavior and digest domain; no retained copy, provider caching or new configuration. Native retention tests compare incremental vs packed digest across compressed/uncompressed formats, padding and sizes, plus existing DB/recovery cases. Stage 2 field report: 369-second normal session, no new observed anomalies; diagnostics off, no performance conclusion.

## Stage 3B — provider and contiguous row fast paths

Prefer the SDK CNG SHA-256 algorithm pseudo-handle when available, falling back to the previous explicit provider on failure; every hash still owns an independent hash object. Share Hasher between streaming and one-shot paths. For full, positive-pitch tightly packed ordinary surface uploads with color diagnostics off, use one memcpy; retain the original row path for padded, partial or diagnostic transfers. ATI special upload branch remains untouched. Readback packRows shares the same tight-copy helper. Tests compare the old explicit-provider SHA-256 with both current digest paths and verify tight/padded/invalid row cases. No change to protocol, default configuration, persistent identity or recovery policy. Stage 3A CI passed, but latest crash session used Stage 2 and is not Stage 3 field validation.

## Parallel development CI

Experimental branch pushes use core-optimization.yml: preflight, five independent Windows jobs (candidate build, correctness, IPC, resources, compatibility), and an explicit all-jobs gate. All 32 original build/test steps remain present, and frozen fixtures/plugin/backend dependencies are preserved. Candidate artifacts are labelled candidate and can be inspected while tests run; they are not approved until full-gate succeeds. The normal release/main workflow and manual full build remain available and unchanged apart from removing the experimental push trigger. Before each push run python scripts/check_core_ci.py and review production/test extraction and warning-as-error boundaries. Fix Stage 3B native readback test std::fill value to uint8_t{0} (MSVC C4244 under /WX). Parallel runner availability and elapsed savings still require CI measurement.

## Stage 4A — buffer lock metadata and frame-query submission

The Source mesh path advances offsets by actual written vertex/index counts, so direct Lease uploads cannot safely infer complete overwrite from requested Lock size. Keep FULL_SHADOW, existing default optimizedDynamicLock=false and all Host ordering. Use an inline first Lock record for VB/IB with a lazily allocated FIFO for multiple outstanding locks; destroy overflow queue when drained. This removes eager std::deque allocations from ordinary buffer creation and repeated single-Lock metadata operations, without changing data pointers or content. Query Issue/GetData now use fixed-field known-packet serialization with explicit publication failure, preserving flags, reply shape, GPU sync and S_FALSE semantics. Tests extend FIFO/drain/reuse, overlapping pointers, fixed Query fields and failed submission. No new hook, worker, option or protocol. Stage 3 A/B full parallel CI passed; real-game validation still pending (development assumption only).

## Stage 2 + Stage 4A isolation candidate (Stage 3 withdrawn)

Field reports: Stage 2 returned to normal on repeated user checks; Stage 3A and Stage 3A+B are suspected regressions during map loading, including system-wide application freezes and a DWM crash (0xC00001AD). No definitive cause or allocation mechanism established. Restore the exact Stage 2 production patch sections for d3d9_surface.cpp, readback_hash.h and readback_layout.h, and the exact Stage 2 readback test files. Keep Stage 4A's d3d9_query.cpp and lockable_buffer.h sections and tests unchanged. The resulting production patch differs from Stage 2 in exactly those two Stage 4A sections. Keep the parallel workflow and all 32 original checks. Stage 3 entries above describe historical experiments, not active production behavior. Stage 4A previously passed CI on the cumulative branch, but has not been field-validated in this isolated combination. Stage 4B remains deferred until this candidate is validated. No new runtime option or other rendering changes.

## R3 combined state dedup experiment (v1.3.6)

Three independent startup switches default true in this experimental branch: `client.dedupIndices`, `client.dedupStreamSource`, `client.dedupVertexConstants`. Set all three False for the same-binary baseline. Hardware vertex processing, vanilla DXVK and normal asynchronous-response policy only; a multithreaded device requires the existing device synchronization support. No new engine hooks or protocol changes. Device-local validity tracks only successfully enqueued commands, not Host execution acknowledgments; this inherits the normal asynchronous setter success assumption, and is not proof of backend success. StateBlock recording/Apply, Reset/release, software-processing transition and DrawUP invalidate relevant validity; stream dedup only compares non-null bindings with exact stream, buffer, offset and stride. VS float ranges require full bitwise equality, nonzero validated range and every register known. No PS/int/bool/texture filtering. Original API entry timing and diagnostics preserved; skipped calls do not transmit. Existing state observation is not used as correctness evidence. Startup log reports effective eligibility and switches. Test with diagnostics off for performance, fixed view/scene, same executable, all-off vs all-on and individual fallbacks; inspect animations, flex, third-person, flashlight, UI, state blocks, map transition and window reset. No measured performance claim yet.

## R3 field validation and retention decision (2026-12-06)

**Retain all three R3 optimizations in the internal v1.3.6 branch.** No main merge, version bump or public release. This decision supersedes the earlier deferral of state filtering for the frozen Stage 2 + 4A baseline, not the withdrawal of Stage 3A/B or suspension of StudioRender work.

- Implementation: `f0f66f787bc57e31a73c30e67d5370f6d0be5b26`; native fixture corrections: `9e30abd3577bc18453d390962cb0aa8acb45d228`. [CI run 47725674262](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/47725674262): all seven jobs passed, including candidate build, correctness, resources, IPC, compatibility and full gate.
- Field evidence: uploaded session archive `c20a76ef-1555-4741-af20-bb7deb0a417b.zip`, Client and Host build identity `l4d2-1.3.6+0904bbbe1eea3b13` as reported in session-info.txt (not independently mapped to a source commit). Startup reports `eligible=1 indices=1 streams=1 vertex_constants=1`. Both API Wait and Data Diagnostics enabled.
- Rechecked cumulative Client data log snapshots 180–280 (100.344 seconds), summing STATE total_calls across recording categories and subtracting corresponding COMMAND tx deltas. This measures call-to-wire differences, not CPU time or FPS. Other no-op paths may contribute; it is not an independent dedup-only counter.

| API | Calls | Sent | Difference | Difference / calls |
|---|---:|---:|---:|---:|
| SetIndices | 5,616,476 | 3,030,642 | 2,585,834 | 46.04% |
| SetStreamSource | 9,578,385 | 6,625,399 | 2,952,986 | 30.83% |
| SetVertexShaderConstantF | 6,517,041 | 5,517,617 | 999,424 | 15.34% |

Total difference 6,538,244 against 54,196,956 actual Client command transmissions, or 10.765% of reconstructed no-filter command count (actual + difference). Whole-session snapshots 1–290 (290.047 seconds): 19,042,923 difference, 93,159,429 actual transmissions, 16.972% reconstructed reduction; includes menu/loading. No serialization/publication failure in cumulative Client counters; both bridge logs report successful shutdown cleanup, no exception report in archive. Host module-loop exit message precedes normal cleanup, so this is not a guarantee of general stability.

- Performance expectation retained as a working engineering estimate: ordinary average FPS +2–5%, CPU/IPC-limited cases potentially +5–8%, GPU-limited cases small or zero. Not a measured effect or statistical confidence interval. Diagnostic-enabled paired A/B is acceptable provided configurations and scene are matched; final ordinary-use performance should preferably also be measured with diagnostics disabled. No paired FPS benchmark yet.
- Keep three independent startup switches default True in this experiment. Do not expand to PixelShaderConstant or SetTexture filtering without new evidence. Continue field validation (animations/flex, flashlight, map transitions, Alt-Tab, overlays); future regression may require independent switch fallback. No additional runtime changes authorized by this record.

## R4 — inline shader float constant publication experiment (2026-12-06)

R3 remains the accepted baseline. Reopened pinned Source mirror meshdx8.cpp (stream/index and written-count contracts), shaderapidx8.cpp (SetSkinningMatrices / forced per-bone float constants and frame sync), and cmaterialsystem.cpp (queued material rendering). Mirror version equivalence to current retail remains unverified; no mirror code is incorporated. In the same R3 field archive, snapshots 180–280: 5,517,617 VS float and 7,667,861 PS float commands, respectively 1,235,896,704 and 274,254,160 blob bytes. Nearest API timing window 101.063 seconds, 8,966 Presents: ShaderConstant 13,328,184 submissions / 5.541 seconds exclusive submit time; VB+IB Unlock 2.906 s, VertexInput 2.517 s. Timing is cumulative thread time, diagnostic-enabled and not measured frame-path savings. Source forces per-bone updates; many remaining values are necessary. Existing full IPC forces all shader constants to publish immediately despite C8; copied bodies <=256 bytes can safely use existing FIFO batches. With UID, two fields and blob length, max float payload 240 bytes (15 float4 registers). Larger/borrowed/external records continue to force publish. R4 permits only inline VS/PS float setters, on Client Device channel, when configured C2–C32 and full replies disabled. The original asynchronous list, all wire bytes, UIDs, ordering, Host handling, explicit waits/flush, 1ms lazy API-entry deadline, Present/Reset/StateBlock/Unlock/Query boundaries remain intact. No extra workers or hooks. Startup switch `client.batchInlineShaderConstants=True`; False restores R3 policy on the same binary, restart. Cross-process tests exercise both switch values, C1–C32, inline threshold and external boundaries, UID/payload/order and reply flush. No reduction in actual command count claimed, no FPS estimate validated. Do not expand to external lease deferral, constant register merging, direct dynamic buffer leases or forced sync changes in this experiment.

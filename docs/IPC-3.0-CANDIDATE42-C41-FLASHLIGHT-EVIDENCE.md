# C42 real-game evidence — C41 diagnostic flashlight off → on (2026-12-10)

**Status:** Archived **in-game evidence only**; not a new release, FPS improvement claim, safe command-suppression proof or a source-level attribution of the observed crash. Stable main and rollback branches remain unchanged.

## Provenance

- Supplied archive SHA-256: `587723bba0aa6b44a4b494251c851b0cd6d51c282e53f86f739ed9734de60b2c`.
- Supplied files: `api-wait-client.log`, `api-wait-host-x64.log`, `bridge-client.log`, `bridge-host-x64.log`, `exception-client.txt`, `session-info.txt`. The raw archive is **not** checked into this repository; this report deliberately omits local paths/PIDs/addresses.
- Matching build ID confirmed from Client + Host session: `ldb-pscs-c41diag+5d253f0c7c86ccd8`.
- User reports **first flashlight off, then flashlight on**, each held at least 10 s. There is no explicit input/flashlight-toggle event in these logs. The clear Present-rate step near **18:42:47–18:42:49** is consistent with their order; the assignment is inferred, not independently timestamped.
- Analyze *two clean 30-second windows* away from the transition: OFF **18:42:15–18:42:45**, ON **18:42:55–18:43:25** (log-local time). Every time-rate is a difference of adjacent **cumulative** API-wait snapshots divided by the observed clock interval; each window has 30 approximately one-second samples. Summed per-thread wall timings are not GPU times.

## Observed stable windows

| Metric | First (flashlight OFF) | Second (flashlight ON) | Relative difference |
|---|---:|---:|---:|
| Client Present calls/s (FPS **proxy**) | 32.345 | 22.982 | **−28.95%** |
| Present-rate median | 32.000 | 22.977 | — |
| Approx. reciprocal frame period | 30.92 ms | 43.51 ms | **+40.71%** |
| Total Client commands/s | 1,010,702 | 1,152,238 | **+14.00%** |
| Client commands per Present | 31,247 | 50,136 | **+60.45%** |
| DrawIndexedPrimitive submissions/s | 83,130 | 99,237 | **+19.38%** |
| DrawIndexedPrimitive submissions per Present | 2,570 | 4,318 | **+68.01%** |
| RenderState submissions/s | 68,935 | 70,854 | +2.78% |

The opening of the flashlight coincides with a substantial and sustained increase in Bridge render work **per frame**. This is stronger evidence than varying IPC packet-size or receiver-spin benchmarks that the workload itself changes. It is **not**, by itself, evidence of double GPU rendering or proof of a specific CPU/GPU bottleneck.

## C39 diagnostic observation — same windows

The C39 observer records only syntactic consecutive-native-command state-key repetition, with aggressive UID gap, Draw and other-command barriers. It does **not** include all generic setters, local-only getters/StateBlocks, or the broad prior state cache.

| C39 observation | OFF / second | ON / second |
|---|---:|---:|
| All Native attempts | ~493,900 | ~612,527 |
| Native RenderState | ~68,943 | ~70,888 |
| Repeated **same** value | **0** | **0** |
| Repeated **changed** value | ~64.7 | ~45.9 |
| Changed-value syntactic candidate fraction of Native RenderState | **0.094%** | **0.065%** |

All observed C39 attempts in this session were submitted successfully (`failed=0` through 109,051,904 attempts at 18:43:52.609). The runtime options were `all_responses=0` and `redundant_switch=0`. Even so, the observed fraction of changing-value repeats within the conservative UID-bounded window is only ~0.1% of RenderState calls. **None of these are proven safe to omit**, and the C39 counters are not a global semantic or cost estimate. Native draw-boundary RenderState compaction is therefore **not a promising high-leverage next step on this evidence**.

## Host-side corroboration (approx. calls/s)

| Host class | OFF | ON |
|---|---:|---:|
| DrawIndexedPrimitive | 83,095 | 99,361 |
| VertexInput | 207,819 | 263,310 |
| TextureBinding | 141,121 | 182,738 |
| SamplerState | 88,449 | 126,743 |
| ShaderConstant | 336,900 | 327,945 |
| VertexUnlock | 10,396 | 8,482 |
| IndexUnlock | 10,202 | 8,373 |

These point to more intense draw/vertex-input/texture/sampler workloads after the inferred toggle. No GPU timing is recorded and host `backend_call` spans measure D3D9 entry-call wall time rather than GPU completion. Therefore do not convert the frame-time difference into “Bridge CPU overhead” or claim the C41 diagnostic overhead is zero.

## Separate crash and unusual errors

At **18:43:58.656** (after both stable comparison windows), the game Client crashed with write access violation `0xC0000005`, `client.dll+0x5210FC`. The exception report says no active Bridge command on the faulting thread. Host then observed Client exit; this is **not** evidence that the Host crashed first. Neither the crashing function nor root cause is established from this exception text alone; an earlier Bridge-related corruption remains possible but is unproven. A Host-side `CreateTexture` error `0x8876086C` for 1×1 DXT1 was logged earlier around 18:40:11, outside the compared windows. Do not merge it into the crash cause without further evidence.

## Decision and follow-up

1. **Stop investing in last-write-wins RenderState suppression** until an actually worthwhile admissible volume is demonstrated. The existing `eliminateRedundantSetterCalls` option also deserves separate controlled evaluation rather than silently enabling it.
2. Prioritize source-backed handling of **DrawIndexedPrimitive, VertexInput, TextureBinding and SamplerState** overhead and CPU-vs-GPU attribution under a matched workload; the user should not need to repeat this stress test solely to conclude that C39 has low observed opportunity.
3. Keep the `client.dll+0x5210FC` exception a separate crash triage item; do not treat it as a diagnostic-package regression without a comparable default-off run.
4. No new DLL or gameplay test is required by this archival commit; preserve the frozen C41 evidence, normal fallback and main.

This report is based solely on the user-provided C41 archive. It does **not** imply a verified ON/OFF toggle marker or exact per-frame frametimes.

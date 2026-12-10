# Candidate 27 — use the foreground capture to choose the next optimization

**Purpose:** turn the collected Candidate 23 empty-scene telemetry into a measured, narrowly scoped optimization target. This is not an FPS A/B comparison, not a game performance patch and not a new release. No runtime/binary changes have been made by this record.

## What the user actually measured

The game stayed in a stationary empty view for over ten minutes before switching windows. Client and Host runtime logs from the same session and matched Candidate 23 build `ldb-pscs-native-dev+d70291d9db94a2b4` include API-wait cumulative snapshots over that foreground interval. The later external 40-second CPU CSV mostly covers window-inactive time, and **does not tell us foreground process CPU utilization**. The on-screen ~194 average FPS is only a sanity check that this recording was active; no claim is made comparing it with a different day's stable-build FPS.

Both API-wait observers were **enabled** at 1000 ms cadence, so all timings below are diagnostic-ON, accumulated **thread wall durations**. They are not pure CPU cycles, GPU times or the amount by which FPS can improve. API and phase intervals can overlap, Client and Host numbers cannot be added, and incomplete API coverage must not be called full-process cost.

## Foreground evidence: three complete five-minute windows

Counters are deltas of the *same PID*'s complete snapshots, selected close to the stated local clock boundaries. Approximate roundings do not affect prioritization.

| Client measure | 14:30–14:35 | 14:35–14:40 | 14:40–14:45 |
| --- | ---: | ---: | ---: |
| Native Present/s | 193.6 | 195.8 | 194.8 |
| Queued commands/s | 527k | 533k | 530k |
| `ipc_submit` total wall seconds per 300 s | 49.30 | 49.68 | 49.81 |
| `server_response_wait` wall seconds per 300 s | 7.84 | 7.87 | 7.81 |
| `command_mutex_wait` wall seconds per 300 s | 6.03 | 6.06 | 6.07 |
| `api` measured wall seconds per 300 s | 39.68 | 39.84 | 39.87 |
| VertexUnlock calls, million | 18.93 | 19.05 | 19.00 |
| IndexUnlock calls, million | 19.33 | 19.46 | 19.41 |
| QueryGetData calls, thousand | 523.5 | 528.0 | 527.0 |

| Host measure | 14:30–14:35 | 14:35–14:40 | 14:40–14:45 |
| --- | ---: | ---: | ---: |
| Host reply pushes/s | 1744 | 1765 | 1756 |
| `api` cumulative handler wall seconds | 37.75 | 37.98 | 37.61 |
| `backend_call` cumulative D3D9 call wall seconds | 11.80 | 11.86 | 11.73 |
| `unattributed` cumulative handler wall seconds | 24.90 | 25.06 | 24.84 |

These per-five-minute totals were computed from the uploaded `api-wait-client.log` and `api-wait-host-x64.log`; they cannot be treated as exact synchronous joint-frame measurements.

## Strongest hotspot candidates within measured coverage

1. **Client high-frequency command submission and buffer unlock paths.** Around 527–533k outgoing commands/sec even in this unloaded scene. VertexUnlock and IndexUnlock together account for roughly 127–129k completed calls/sec; in the 14:30–14:35 window they represent **25.74 s** measured top-level API wall time, with **17.93 s** of nested `ipc_submit` wall time over the five minutes. Do not add top-level API to nested submit. Inspect the existing buffer unlock serialization, state/shadow handling and multiple-lock FIFO without altering uploaded byte contents, lock order, exceptions, ownership or valid release behavior. Candidate 23's eight Native scalar API handlers do **not** cover buffer unlock's data/lease path.
2. **Other high-volume generic/Native transport calls.** In the same first five minutes `RenderTargetBinding` submit scopes accumulated 7.14 s, `DrawIndexedPrimitive` 4.30 s, `ShaderConstant` 4.17 s, `TextureBinding` 3.99 s. These are high-frequency but not automatically safe to coalesce or elide: preserve order, every external call and state-block behavior. Optimize local dispatch/encoding overhead only where matching commands and data can be verified byte-for-byte.
3. **Query response wait.** About 523.5k `QueryGetData` calls in the first five minutes; **7.84 s** accumulated Client `server_response_wait` within these API scopes. This is a real instrumented round trip, but delaying, caching or forcing a query reply would change D3D9 correctness. Treat as a distinct, higher-risk optimization and do not optimize it first merely because the wait has a measurable total.
4. **Host backend CPU-call wall time** was only ~11.8 s per five-minute window across all measured handlers; many handler paths are `unattributed`, and measurements cannot prove that DXVK GPU execution is cheap. Avoid speculative Host spin escalation or GPU backend changes solely on these logs.

## Candidate 27 acceptance before touching game behavior

- Reuse the existing matched x86 Client / x64 Host `ipc_full` fixtures and production patch, then add a **representative VB/IB Lock/Unlock sequence** benchmark that preserves actual byte layout, DISCARD/NOOVERWRITE semantics, multi-lock FIFO, partial updates, buffer content and failures. Include the current generic protocol and any new optimized code **in the same run**, with an invariant total packet count/bytes and an unoptimized reference arm.
- Keep the pending policy, flush boundaries, reader ownership, ordered reply behavior, upload leases, exception diagnostics and recovery/retention rules unchanged; no silent drop of API calls, data hash or resource identities.
- Benchmark the time split of buffer lock/unlock shadow bookkeeping, generic command construction, serialization, upload reservation and Host consume. Only promote a source edit after a *paired*, same-compiler performance improvement and full cross-process Release regression, including x86 pointer/address-space checks.
- If a reliable optimization is not found, do **not** claim a gain or switch defaults. A future game test should compare diagnostic-OFF settings on the same machine before any official release decision.

The first candidate to investigate is therefore **VB/IB Unlock and local Client submit overhead**, not background window scheduling, a mismatched FPS comparison, or another blanket C32/spin adjustment.

Known existing issues (client exit access violation and 1×1 DXT1 HRESULT) remain independent and unresolved.

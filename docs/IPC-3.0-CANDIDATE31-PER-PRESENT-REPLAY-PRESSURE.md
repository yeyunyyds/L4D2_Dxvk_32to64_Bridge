# Candidate 31 — Host replay pressure per completed Present (offline, diagnostic-only)

**Status:** Offline analyzer and unit tests passed on Windows and Linux. No game/Host binary or baseline IPC/Native protocol changed by Candidate 31. This document does not claim an FPS improvement or identify the cause of native DXVK x86 vs LDB x64 heavy-load performance differences.

## Motivation

The user's native DXVK screenshots were reported at 257 FPS empty / 70 flashlight-off many infected / 54 flashlight-on many infected, while earlier LDB historical screenshots were around 208 / 46 / 31 FPS. These are **different sessions/environments**, not matched A/B. The ratio alone does not demonstrate that IPC encoding, the Host command replay or DXVK GPU work is to blame.

The Candidate 29/30 question was: the Bridge adds x86 Client D3D9 proxy + IPC + x64 Host D3D9 dispatch before its single DXVK renderer. Can we quantify the CPU-visible *work amplification* without claiming GPU double-rendering?

## Existing long-idle session: per-Host-Present normalized evidence

The uploaded paired diagnostic logs are from the earlier experimental Candidate 23 build `ldb-pscs-native-dev+d70291d9db94a2b4`, **not** the Candidate 30 probe build. The following interval is before the first Alt-Tab, with complete Host snapshots at **14:29:59.694** and **14:35:00.363** (approximately 300.669 seconds) and Client snapshots at **14:29:59.753** and **14:34:59.916**. These are not matched frame-boundary snapshots.

Host completed **58,183 SwapChainPresent** handlers (about **193.5/s**).

| Host API | Completed calls in window | Calls per Host Present | Total measured Host API wall µs per Host Present | Backend scoped wall µs per Host Present | Residual unattributed µs per Host Present |
| --- | ---: | ---: | ---: | ---: | ---: |
| DrawIndexedPrimitive | 21,458,468 | 368.81 | 99.06 | 66.79 | 32.27 |
| VertexUnlock | 18,956,526 | 325.81 | 114.42 | 21.84 | 92.58 |
| IndexUnlock | 19,363,818 | 332.81 | 116.67 | 19.88 | 96.79 |
| RenderTargetBinding | 19,607,993 | 337.01 | 34.52 | unknown | 34.52 |
| TextureBinding | 16,265,421 | 279.56 | 57.85 | unknown | 57.85 |
| ShaderConstant | 15,328,417 | 263.45 | 21.64 | unknown | 21.64 |
| QueryGetData | 524,330 | 9.01 | 65.76 | 42.02 | 5.60 |

The **VB+IB Unlock subtotal** is approximately **231.09 µs of cumulative Host handler wall per Host Present**, of which **189.37 µs** was not attributed to the DXVK `Lock/Unlock` scopes. The **DrawIndexedPrimitive Host subtotal** is approximately **99.06 µs per Present**. These are *sums of completed handler durations normalized by completed Host Presents*, NOT wall time spent between two individual Present calls, NOT GPU time, NOT display frame time, and NOT a provable maximum recoverable FPS latency.

In particular, the ~7–14 ms/frame gap derived from **unmatched heavy-scene screenshot averages** cannot be explained by simply declaring the idle-scene Host Unlock residual to be a 7–14 ms copy tax. The high-load stream may differ sharply in vertex bytes, buffer count, shader work, queue stalls or GPU residency. This dataset does not observe any of those under heavy load.

**Coverage limitations:** RenderTargetBinding, TextureBinding and ShaderConstant Host `backend_call` scopes are absent from this capture; their `unattributed` time is not proof of pure Host dispatch. Candidate 30's `host_buffer_prepare`, `host_buffer_copy` and successful upload histogram are also **absent** from this older session and must remain **unknown**, not zeros.

## New Candidate 31 offline program

`scripts/analyze_bridge_replay_pressure.py` reads the paired existing `L4D2_API_WAIT` logs through `analyze_api_wait.report` and the previous `analyze_bridge_replay_costs.split`, and normalizes selected Host categories to the number of completed Host SwapChainPresent calls **in the same approximate snapshot window**. It also sums new Candidate 30 successful buffer-upload histogram buckets per kind, reporting declared MiB/sec and declared bytes per Present; old logs produce `host_buffer_histogram_available=false`, **not** zero bytes.

Example (use actual observed tick bounds; omitting tick parameters uses the first/last complete snapshots for each log):

```powershell
python scripts/analyze_bridge_replay_pressure.py --client api-wait-client.log --host api-wait-host-x64.log > replay-pressure.json
```

The analyzer now preserves the Host complete-snapshot `schema=3 host_buffer_probe=1` capability marker: a new-probe window with **zero successful buffer uploads** is reported as `host_buffer_histogram_status=measured_zero`, whereas old schema=1/2 logs without histogram instrumentation are reported as `unavailable`. This avoids confusing absent evidence with true zero cost. If counters are present, status is `measured_nonzero`; histogram bin reads are still approximately atomic.

The analyzer refuses windows with no completed Host Present. It provides no API-level frame timestamps, no Host queue delay, no GPU timestamp, no critical-path computation and no cross-version FPS equivalence. Host completed Presents may not equal displayed frames.

Unit tests cover measured Host buffer phases, absence of legacy histogram, missing backend scope, successful-upload aggregation, non-atomic histogram snapshots, invalid roles and no Present windows. Both Windows and Linux test matrix passed in [CI 48685739369](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48685739369).

## Decision: what should be measured next, and what should NOT be changed

1. Candidate 30 already supplies **Host prepare vs copy vs backend** and upload-byte histograms if a single diagnostic-on heavy scene is eventually captured. No new test suite or arbitrary C8/C32 switching is needed to decide whether buffer-copy optimization warrants work.
2. The **same high-pressure window** must be considered when interpreting the data; the current long empty-scene sample is a valid baseline but not a heavy-load attribution.
3. If Host copy bytes/phase remain low, optimizing IPC 3.0's packet-construction microbenchmarks will not explain the apparently large FPS gap. Prioritize rendered-work parity, CPU scheduling/queue depth, GPU utilization/residency and DXVK D3D9 frontend behavior **before** making an expensive new protocol.
4. Candidate 31 changes only offline tooling. Stable `main`, compatibility backup and experimental Candidate 23 runtime package are unchanged. Candidate 30's distinct experimental diagnostics build remains the only runtime probe under investigation.

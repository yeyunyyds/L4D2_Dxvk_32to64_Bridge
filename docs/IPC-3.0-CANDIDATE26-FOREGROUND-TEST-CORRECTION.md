# Candidate 26 — foreground-aware scene evidence and first real-world capture diagnosis

Status: experimental external-measurement correction and **redacted metrics summary**. No game/Host binaries, Native transport, IPC, batching, DXVK backend or stable/backup branches changed. Original user-submitted evidence remains in its upload context; this documentation does not commit private local paths, session GUIDs, raw logs or screenshots.

## Current session identity and verification

One user-supplied empty-scene screenshot, the matching PSCS session logs and a 40-second external CPU CSV were inspected. Client and x64 Host session/build identities matched exactly. Build ID: `ldb-pscs-native-dev+d70291d9db94a2b4`; `client.ipcBatchSize=8`; x64 Host, vanilla DXVK, API Wait Diagnostics enabled on both sides at 1000 ms snapshots. No per-command log spam.

Screenshot monitoring: approximately **194 average FPS**, 125 1% Low and 63 0.1% Low. Its on-screen FPS statistics do **not** describe the same 40-second interval as the external CPU CSV, and cannot be used as the frame rate for that CPU sample.

### Confirmed foreground transition

Both archived Bridge text logs independently record the same activity events (local machine time):

| Time | Game window activity | Interpretation |
| --- | --- | --- |
| 14:47:09.049 | inactive | First observable drop from roughly 190–197 regular Presents/s to around 55–80 |
| 14:47:14.137 | active | Brief recovery |
| 14:47:15.943 | inactive | Another background interval |
| 14:47:24.096 | active | Brief recovery toward ~167–180 Presents/s |
| **14:47:27.828** | **inactive** | Game lost focus before the CPU capture |
| 14:47:43.023 | active | ~0.33-second temporary focus |
| 14:47:43.357 | inactive | Lost focus again |
| **14:48:23.982** | **active** | Focus recovered after the CPU capture |

The external CPU CSV covers **14:47:33.999–14:48:13.987**, approximately **39.985 seconds**. It falls almost entirely within the two inactive windows, except for ~0.334 seconds of activity. This is direct evidence of background/unfocused measurement; it should not be relabeled as a normal 194 FPS foreground run.

### Data from the background capture (not an FPS optimization result)

- CSV same-session Client PID and Host PID checks matched both API-wait logs; all 58 CSV role rows reported `status=ok`. Total captured elapsed time ~39.985 s, 29 samples/role.
- Client CPU total increased by **7.015625 CPU-seconds**, or **0.1755 logical cores** averaged over capture; Host CPU total increased by **0.90625 CPU-seconds**, or **0.0227 logical cores**. These are CPU-time averages, not Task Manager system CPU percentages.
- Snapshot-only aligned 39.016-second Client interval contained **2,496** completed `Present` API calls: **63.97 original Presents/s**, while the screenshot showed ~194 output FPS in a **different** interval. Display/overlay FPS must not be equated with this API count; no interpolation factor is proven by this observation.
- In the same Client interval, **7,308,366 commands** (187,317/s) were queued. Cumulative timing: `ipc_submit` **2.263 s**, `api` **1.989 s**, `server_response_wait` **0.489 s**, `command_mutex_wait` **0.273 s**. These metric spans are not necessarily disjoint and cannot be summed into frame cost.
- In the Host's approximately aligned 39.390-second snapshot interval: API handler thread-wall time **2.097 s**, `backend_call` **0.723 s**, `unattributed` **1.324 s**. Backend calls measure CPU-side wall time inside D3D9/DXVK, **not** GPU rendering. Per-process CPU time is a separate, non-additive metric.
- Per-second Client Present increments fell near the background transition: 193–197/s around 14:46:58–14:47:05, then ~55–80/s while inactive. The 14:47:24 focus recovery reached ~167–180/s; the subsequent focus loss left the entire external sample near ~64/s.
- Two files reported a **single** earlier 1×1 DXT1 CreateTexture failure (`HRESULT 0x8876086c` at 14:25:23). It predates this scene capture and appears in historical stable-branch records as well; not evidence of an IPC Native regression in this window. Host emitted resource map entries during the **clean Client-initiated shutdown** at 14:48:29. This alone does not prove a live-session leak, new crash or timeout failure.

**Decision:** reject the externally sampled interval as evidence for the foreground empty-scene performance comparison. Preserve the observed numbers as background behavior. No automatic gear/spin/runtime optimization is warranted.

## Correction after reviewing the full pre-Alt-Tab session

The 40-second external CPU CSV was indeed captured in the background, but this **does not invalidate the preceding long idle-scene test**. A subsequent full scan of both original API-wait logs shows approximately **21 minutes of high-frequency foreground Present activity** between ~14:26 and the first explicit `Client window became inactive` event at **14:47:09.049**. The operator confirms the scene was kept idle/empty during that period.

Cumulative snapshots, with adjacent `tick_ms` normalization and no extrapolation across the focus transition:

| Foreground interval | Client Present/s | Host SwapChainPresent/s | Client commands/s (approx.) | Host responses/s (approx.) |
| --- | ---: | ---: | ---: | ---: |
| 14:30–14:35 | 193.6 | 193.5 | 527,031 | 1,744 |
| 14:35–14:40 | 195.8 | 195.8 | 532,615 | 1,765 |
| 14:40–14:45 | 194.8 | 194.8 | 529,688 | 1,756 |
| 14:45–14:47:08 | 195.1 | 195.0 | 530,571 | 1,757 |

The 14:46 minute alone averaged ~193.9 Presents/s, and the last ~35 seconds through 14:47:08 were predominantly ~190–198 Presents/s. These figures are **native API Present counts**, not independently captured GPU/displayed-frame timings or frametime percentiles. They agree with the submitted screenshot's approximately 194 FPS but do not establish a perfect one-to-one relationship to displayed frames.

The full 17-minute table shows **no monotonic degradation across the pre-focus period**. Broad minute-to-minute variation (e.g., 14:32 and 14:38 ~202; 14:34 ~186) existed, but the later intervals returned to ~194–202. It is incorrect to interpret the subsequent focus-loss drop as a ten-minute progressive regression.

The Client instrumented `ipc_submit` exclusive thread-wall time averaged approximately 0.164–0.166 seconds per wall-second in these foreground windows, and `server_response_wait` about 0.025–0.026 seconds per wall-second. Host `backend_call` accumulated approximately 0.039 seconds per wall-second. These wall-duration sums overlap other phases and threads, so they cannot be subtracted from frame budget or mistaken for actual process CPU demand. **There was no external CPU capture while the game remained in foreground**; its CPU usage in the earlier interval therefore remains unknown.

Interpretation revision:

1. **Valid evidence**: prolonged stable foreground empty-scene performance around 194–196 Native Presents/s, Client and Host matched; no progressive long-idle fade seen in this session.
2. **Invalid for foreground attribution**: the later 40-second external CPU CSV (~64 Presents/s), because focus was lost before sampling began.
3. **Still unresolved**: the absolute difference between this Candidate 23 experimental empty-scene result and the historical stable v1.3.7 screenshot (~208 average FPS). A screenshot-to-log cross-version comparison with diagnostics ON in one build is not a controlled matched A/B and is not proof of a code regression or improvement.
4. **Follow-up priority**: no need to repeat the ten-minute idle test to prove long-term stability; if further attribution is required, capture *foreground* CPU alongside an identical stable/experimental comparison, with diagnostic perturbation controlled.

## Candidate 26 code correction

External PowerShell sampler now:

1. Optionally defers the first sample via `-StartDelaySeconds 10`, giving the operator time to restore game focus.
2. Calls only Windows `GetForegroundWindow` and `GetWindowThreadProcessId` to record `foreground_pid` and `foreground_role` per timestamp. Game foreground may be owned by either the x86 Client **or x64 Host presenter window**. Other/unknown owners are recorded without treating CPU samples as missing.
3. Keeps legacy CPU/memory/handle columns and PID identity validation unchanged. There is no new Bridge instrumentation.
4. Offline `analyze_pscs_scene.py` now reports approximate Client/Host game-foreground sample fraction, warns when it is below 80%, accepts older CSVs while explicitly indicating that they have no focus evidence.
5. Windows live-sampler CI and Windows/Linux offline tests validate the new columns, host-presenter ownership, legacy CSV support and focus warning.

References:
- [Windows live-process sampler regression](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48666769006)
- [Windows/Linux analyzer regression](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48666747386)

## One clean follow-up

Keep the same qualified Candidate 23 binaries and C8 config. Do not re-install them. Refresh **only the two external scripts** `scripts/measure_pscs_processes.ps1` and `scripts/analyze_pscs_scene.py` to Candidate 26, retaining the shared existing `analyze_api_wait.py`.

At the same stationary empty scene, start the external sampler **as a PowerShell background job** with `-StartDelaySeconds 10 -DurationSeconds 40`. Immediately switch back to game, keep it foreground for the whole scene, and avoid taking screenshots or opening other windows during the capture. After the job finishes, save CSV and matching Client/Host API-wait logs. If the analyzer warns that the foreground fraction is below 80%, treat that interval as unsuitable for foreground FPS diagnosis and repeat, rather than optimizing from it.

Do a separate diagnostics-OFF FPS/frame-time baseline to avoid interpreting instrumentation overhead as a regression. Comparison to the historical v1.3.7 208 FPS is not yet a controlled A/B.

Known unresolved issues remain: historical 1×1 DXT1 backend HRESULT and Native-experiment-only Client exit `0xc0000005` evidence. No safety or release claims.

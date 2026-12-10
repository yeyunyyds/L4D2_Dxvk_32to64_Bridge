# Candidate 24 — external CPU/VA-aware scene attribution without permanent game probes

Status: experimental measurement tools only. No game binary changes, no release, no change to the PSCS protocol, native command allowlist, automatic batch selection, or Host spin policy.

## Existing verified baseline

- Candidate 23's exact Native Host backend diagnostic parity overlay at commit `d86a4c7bf1c1b9a6760cd4863db77bed1901793b` passed the [matched experimental package CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388844) and the [native hotpath CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388884). Release x86 Client / x86+x64 Host binaries and required startup/IPC checks passed, including 468 cross-process case markers.
- [Candidate 23 offline analyzer CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644717792) passed on Windows and Linux after correcting the metric name `backend_call`.
- Existing observed empty-scene results are stable v1.3.7/C8 208 average FPS, C19/C8 170 and C19/C32 167 (single screenshot windows, not controlled repeated frametime traces). The high-load flashlight-on scene recorded 31/35/36 respectively. **No measured root cause** yet.

## New Candidate 24 capture path

Use `scripts/measure_pscs_processes.ps1` with **explicit** Client and Host PIDs. It runs externally in Windows PowerShell 5, reads only those two processes, and does not hook the game or touch Bridge memory. Each low-frequency CSV record contains:

- `tick_ms`: Win32 `GetTickCount64`, the same clock basis as the existing API-wait `tick_ms` header;
- UTC date, role, PID, process identity/status;
- process CPU time in seconds, per-interval `cpu_cores` (1.0 = one logical CPU fully occupied), private bytes, working-set bytes, handle and thread counts.

The first CPU interval has no valid delta. Subsequent values are time-normalized process CPU seconds, **not CPU percentage of the entire machine**, GPU time, or a process's time blocked waiting. PID reuse and disappearance are marked instead of silently attributing a different process. The sampler has no persistent runtime footprint when it is not launched. It writes only its explicitly requested CSV.

Independent [Windows PowerShell 5 self-test CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48647379888) started two live dummy processes, ran a timed capture and checked both roles, CPU deltas, PID stability, tick validity and output count. It does **not** simulate L4D2/DXVK rendering.

The existing `scripts/analyze_pscs_scene.py` now accepts `--process-csv` and joins these samples to the actual *overlapping complete snapshot range* of both Client/Host API-wait logs. It excludes CPU deltas that straddle the start boundary, checks monotonic timestamps and stable PIDs, and reports each process's time-weighted average CPU cores, median CPU cores, approximate memory at the end and the fraction of requested scene time actually covered. Any insufficient or invalid coverage is flagged. This is report-only and does not change or extend the Bridge diagnostic schema. Offline Python regression tests run on both Windows and Linux.

## Use during a real-game scene capture

First perform a diagnostic-OFF baseline comparison with **independent frametime captures** (e.g. an existing PresentMon/CapFrameX CSV). Keep the previous field-test conditions matched: map, viewpoint, monster density, flashlight, resolution, mods, ReShade, graphics settings, FPS cap and Host/DXVK choice. Restart Client and Host between build variants. Record at least three matched windows each of stable v1.3.7/C8 and Candidate 23/C8; C32 is a separate variable. The old screenshots do not give p95/p99 frame time.

For separate **diagnostics-ON** runs, enable both existing `client/server.apiWaitDiagnostics=True` and 1000 ms snapshots. Use the two *current* process IDs and run the following from a directory containing the sampler:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\measure_pscs_processes.ps1 -ClientProcessId 1234 -HostProcessId 5678 -DurationSeconds 45 -IntervalMs 1000 -OutputPath .\empty-cpu.csv
```

The PIDs `1234` and `5678` are illustrative placeholders, not measured process IDs. Do not change the bridge batch or ReShade settings between comparison conditions. Capture a stationary empty view for the measurement interval and save the actual process logs for the same session:

- `bin/l4d2-api-wait-client-<PID>.log`
- `bin/.l4d2bridge/l4d2-api-wait-host64-<PID>.log` (or host32 when appropriate)
- `empty-cpu.csv`, `bridge32.log`, the Host bridge log and independent frametime capture.

Run offline analysis using **real tick values** that fall inside both API-wait logs and the CSV:

```powershell
python scripts/analyze_pscs_scene.py --client "client.log" --host "host.log" --process-csv "empty-cpu.csv" --scene empty --begin-tick-ms 100000 --end-tick-ms 130000 > empty-attribution.json
```

The example tick bounds are **placeholders only**. Use the actual `tick_ms` values printed in the two completed API-wait snapshots and the external CSV.

**Simpler and safer (Candidate 25):** once the external capture and both logs are available, run:

```powershell
python scripts/analyze_pscs_scene.py --client "client.log" --host "host.log" --process-csv "empty-cpu.csv" --window-from-process-csv --scene empty > empty-attribution.json
```

This mode selects overlapping complete snapshots **within** the valid CSV capture and rejects mismatched Client/Host process identities. Capture only a stationary stabilized scene; automatic tick selection cannot detect game-level loading or camera movement. See [Candidate 25 verification and limitations](IPC-3.0-CANDIDATE25-RELIABLE-SCENE-WINDOWS.md). The report aligns with the overlapping snapshot boundary; a 30-second window and its `process_cpu` samples must not accidentally include the preceding load/menu period. Close diagnostic logs only after a complete snapshot interval. Always retain the original CSV/logs and exact package build identity.

## How to interpret findings

1. If Native Client CPU cores or Client response/submit thread-wall duration increases with a similar command rate while Host backend time stays stable, focus follow-up investigation on Client/transport, not DXVK GPU.
2. If Host CPU cores and measured D3D9 backend wall durations rise, examine Host dispatch and backend interaction separately. A high Host backend `backend_call` wall duration **does not prove** the GPU itself is saturated.
3. If game FPS falls but neither instrumented wait nor sampled Client/Host CPU explains it, the measurement is incomplete: investigate GPU load, driver/Vulkan presentation, resource state or other game threads with an external frame/GPU capture. No IPC architecture change is justified solely by this absence.
4. Never sum Client and Host API durations into frame time or subtract wall backend time from CPU process usage. Process metrics and API-wait logs overlap in time but use different dimensions, and diagnostic ON may perturb FPS.
5. Compare separate diagnostic-OFF frame tests for actual FPS/p95/p99 and 1% lows. A synthetic transport speedup is not an in-game speedup.

Pending: real gameplay repeated A/B, x86 virtual address-space fragmentation if applicable, original PSCS Client exit `0xc0000005` evidence and shared 1×1 DXT1 create failure. Candidate 24 makes no claim to fix any of them.

Rollback: stop the external sampler, leave Bridge settings unchanged or disable the two API wait switches and restart. No game DLL/Host replacement is required to remove Candidate 24 tools.

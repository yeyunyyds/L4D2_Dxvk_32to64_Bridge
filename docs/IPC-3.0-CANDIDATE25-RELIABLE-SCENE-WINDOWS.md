# Candidate 25 — reliable scene windows and process-identity correlation

Status: **offline-analysis-only**, experimental branch. Does not modify production/game/Host binaries, protocol, Native API list, batch policy or build IDs.

## Why this follow-up is necessary

Candidate 24 introduced two independent evidence types:

1. Existing opt-in API wait diagnostics from Client and Host, based on each process's complete cumulative snapshots.
2. External `measure_pscs_processes.ps1` CSV samples for the two process IDs, with `GetTickCount64` and low-frequency CPU/memory counters.

The first analyzer iteration did **not** enforce that the external CSV PID pair matched the PID pair stored in API-wait logs. Because scene sessions reuse the same filesystem locations, an old log could accidentally be mixed into a current capture. It also required manually supplying `--begin-tick-ms` and `--end-tick-ms`, which creates unnecessary operator error.

## Scope and safety

- Both data sources are read-only; no new DLL, runtime hook, memory scanner, per-command timing, background task or source modification.
- `--window-from-process-csv` is explicitly opt-in. When selected, the tool reads the external CSV, checks monotonic per-role `tick_ms`, positive stable and distinct PIDs, and finds the intersection of valid `status=ok` timestamps for Client and Host. It then selects only **complete API-wait snapshots** inside that capture, requiring at least 5 seconds of shared snapshot coverage. It rejects missing windows, wrong log roles and mismatched CSV/log PIDs.
- The original manual tick mode still works, and also checks CSV/log PID equality **when a process CSV is supplied**. Existing log-only analysis remains available.
- The output records the selected request bounds, per-role snapshot times, external capture bounds, PID match, and any boundary misalignment warning. The two processes cannot produce perfectly synchronized snapshots; their own API-call wall totals still come from their respective periods, not from an imaginary atomic joint snapshot.
- CSV CPU deltas crossing the selected scene begin/end are excluded. Incomplete/invalid samples and coverage under 80% are flagged, not concealed.
- Current report limitations remain: external process CPU is a low-frequency approximation; summed API/Host wall times are not frame times; no direct GPU execution, queue transit latency or per-frame FPS percentiles are measured.

## Easy invocation

First start the game in the target stationary scene and enable both existing API wait diagnostics in a *separate* diagnostic run. Start a 40-second external capture with the actual Client and Host process IDs:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\measure_pscs_processes.ps1 -ClientProcessId 1234 -HostProcessId 5678 -DurationSeconds 40 -IntervalMs 1000 -OutputPath .\empty-cpu.csv
```

These process IDs are examples, **not actual game IDs**. Use the corresponding two `l4d2-api-wait-*.log` files from this exact session. Then run:

```powershell
python scripts/analyze_pscs_scene.py --client ".\client.log" --host ".\host.log" --process-csv ".\empty-cpu.csv" --window-from-process-csv --scene empty > empty-attribution.json
```

No manual tick lookup is required. The tool chooses the **completed snapshot interval within the recorded sampling window**. If the capture includes menu/loading/scene transitions, it cannot infer the game scene and will analyze that mixed interval; keep the camera stationary and begin sampling *after* the scene has stabilized. The output's `window_selection` field is the auditable record of its actual chosen timestamps.

If no external CSV is available, or a precisely marked subwindow is desired, use the original `--begin-tick-ms` and `--end-tick-ms` pair. Do not mix manual tick flags with `--window-from-process-csv`.

## Verification

- [Auto-window plus PID mismatch CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48651396365) succeeded on Windows and Linux at `3dfaf3ac180f2675f3da71ea58aabb25925600b1`. It exercises real snapshot parsing, JSON CLI output, mismatched CSV/log PIDs, missing overlap, mixed CSV sessions and incompatible flag combinations.
- [External Windows PowerShell 5 sampler CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48647379888) already verified live process sampling. No full game/renderer validation is implied by either run.
- The [Candidate 23 experimental Native three-binary build](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388844), build identity `ldb-pscs-native-dev+d70291d9db94a2b4`, remains the previously qualified game-test package. C25 changes no runtime binaries.

## Outstanding performance question

Existing single-window screenshots show stable v1.3.7/C8 empty 208 FPS versus Candidate 19/C8 170 and C32 167; heavy flashlight-on 31 versus 35/36 FPS. They remain **observations, not statistically controlled conclusions**. The old logs did not capture the newly needed API-wait or process CPU evidence. A new matched in-game run is required to identify whether Client submission, Host backend time, OS scheduling, or another rendering path contributes to the empty-scene regression.

Do not promote to main, alter game defaults, or infer any fixes to the existing PSCS Client access violation and shared 1x1 DXT1 allocation errors.

# Candidate 23 — measure Native Host backend time before changing empty-scene performance

Status: experimental diagnostic parity and offline analysis. **Not** a gameplay FPS optimization or an approved release. Stable main and frozen compatibility backup remain unchanged.

## Why this change is necessary

The [2026-12-10 real-game field test](field-tests/2026-12-10-pscs-c8-c32-v137/README.md) observed 208 FPS for stable v1.3.7/C8 in the empty scene versus 170 for Candidate 19/C8 and 167 for Candidate 19/C32. Heavy flashlight-on averages improved from 31 to 35/36. Each configuration was measured once, without exportable complete frame-time samples or Client/Host wait diagnostics. No reliable root cause was established.

Existing optional `l4d2_api_wait` metrics are emitted by both sides when explicitly enabled. The original generic Host dispatch already instruments the D3D9 backend call via `l4d2_api_wait::backend`, under its handler `ApiScope`. The experimental eight Native Host handlers created an `ApiScope` but called the backend directly without this inner span. An enabled diagnostic therefore could incorrectly assign Native backend time to `unattributed`, making old/new comparisons misleading.

## Change in Candidate 23

Only the isolated `scripts/prepare_pscs_native_hotpath.py` Native Host overlay is changed:

- Wrap the actual `device->...` call for each of the eight existing Native commands with the **same existing** `l4d2_api_wait::backend([&] { return ...; })` span used by generic Host handlers.
- Keep the checked wire payload, dispatch ordering, exact Native opcode allowlist, COM/resource lookup, color-state observation and optional reply **outside** or around this span as before. Do not move snapshots or change any D3D9 arguments/returns.
- Reuse `client/server.apiWaitDiagnostics`, default `False`; no new diagnostic thread, file format, IPC header, timer, worker, map, persistent allocation or per-call file I/O is introduced. When disabled, the existing `Span` implementation returns before QPC, statistics and file work. There can still be a small compiler-dependent call/check cost; do not claim it is exactly zero without measuring.
- The overlay generator checks **exactly one** backend span within each of the eight Host Native handler branches, in addition to its existing wire-width/initialized-read checks.
- The offline `scripts/analyze_pscs_scene.py` summarizes windows using the already present `scripts/analyze_api_wait.py`. It refuses mismatched roles or non-overlapping windows, requires complete snapshots, and does not infer GPU time, true Client/Host CPU use, frame latency or queue delay from thread-wall durations.
- All edits are confined to the Bridge experiment and its local diagnostic tools.

This does not alter the successful Candidate 22 Host wait policy: C8/C16 Host 128, C32 Host 512; Client response receiver 128. No automatic gear switch.

## Build and correctness gate

Require the normal experimental Native release workflow and Native hotpath workflow to pass: 468 cross-process full IPC cases, 32 startup cases, x86 Client / x86 and x64 Host Release build, matching protocol identity/package SHA checks, and native/generic/lease/reply interleaving.

The [new offline analyzer workflow](../.github/workflows/ipc-3-scene-attribution.yml) runs pure Python regression cases on Windows and Linux, including an actual complete-snapshot parser and role/window/backend-missing assertions. None of those CI paths execute real L4D2 rendering, so **no in-game improvement is claimed**.

## Verified Candidate 23 build and external continuation

The Native diagnostic parity edit was verified in the following **passing** Windows CI runs at `d86a4c7bf1c1b9a6760cd4863db77bed1901793b`:

- [Native full IPC regression, x86/x64 Release build and matched three-binary package](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388844); build identity `ldb-pscs-native-dev+d70291d9db94a2b4`. [Experimental package artifact](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388844/artifacts/16454912203).
- [Matched Native/compat and interleaved hotpath regression](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644388884); this scalar fixture does not run the actual game's Host renderer.
- [Offline scene analyzer Windows/Linux checks](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48644717792).

[Candidate 24](IPC-3.0-CANDIDATE24-EXTERNAL-CPU-SCENES.md) adds an independently tested, opt-in external Windows process CPU sampler and matching offline CPU/Host/API-wait interval analysis; it makes **no changes to the qualified Candidate 23 game binaries**.

No game performance claim was established by the CI runs. The artifact is experimental only and must not be mixed with any other Client/Host build identities.

## Minimal matched empty-scene measurement, only if game test is desired

Run two independent comparisons, with identical map/viewpoint/resolution/model setup, ReShade/plugins and DXVK version:

1. **Primary performance (diagnostics OFF):** stable v1.3.7/C8 and the matched Candidate 23/C8 three-binary package, then Candidate 23/C32 as a separate variable. Alternate A/B order, restart Client and Host between packages, and record >=3 windows of at least 30 seconds per condition. Export real per-frame frametimes (for p95/p99, 1%/0.1% Low) and record game + Host process CPU and GPU load externally. Keep the monitor curve's historical tail out of the new window. The historical 208/170/167 FPS numbers are references, not substitutes for new baselines.
2. **Attribution (diagnostics ON, separate runs):** set the following in `bin/.l4d2bridge/bridge.conf` for each matched build:

   ```ini
   client.apiWaitDiagnostics = True
   server.apiWaitDiagnostics = True
   client.apiWaitSnapshotMs = 1000
   server.apiWaitSnapshotMs = 1000
   ```

   Restart both processes. Collect `bin/l4d2-api-wait-client-<PID>.log` and `bin/.l4d2bridge/l4d2-api-wait-host64-<PID>.log` (or `host32` in x86 mode). The logs contain `L4D2_API_WAIT_SUMMARY` rows with GetTickCount64 `tick_ms`; choose actual **same-machine** start/end tick boundaries for the scene, inside both logs' complete-snapshot ranges. Avoid opening per-API verbose logging or other tracing at the same time.

   ```powershell
   python scripts/analyze_pscs_scene.py --client "client.log" --host "host.log" --scene empty --begin-tick-ms 100000 --end-tick-ms 130000 > empty-attribution.json
   ```

   Those tick values and paths are **illustrative placeholders**, not measured data. Keep exact build IDs and both original logs; the new analyzer needs a corresponding log pair from each distinct process session. It cannot reconstruct the old field-test ZIPs' missing API-wait metrics.

To switch diagnostics off, change both toggles back to `False` and restart. Do not use the diagnostics-enabled FPS as the main performance comparison without first checking perturbation.

## Interpretation and acceptance

- Client `server_response_wait`, `command_mutex_wait`, `ipc_submit` and queue waits are **thread-wall durations** within instrumented scopes. Client wait and Host work may overlap. A wait path may return immediately.
- Host `backend_call` now includes the eight Native calls when diagnostics is on. It measures wall time in D3D9/DXVK calls; it is **not GPU execution**. The rest of a Host `api` scope, including resource lookup, record handling and optional responses, can still be `unattributed`.
- The offline analyzer groups completed API calls and shows per-window command rate. Summed durations across threads are not frame cost; `commands` on Client and Host are different directions and cannot be added together.
- Analyze C8/C32 empty first. Do **not** interpret a missing `backend_call` as zero backend activity or conclude that a Native CPU decrease must increase FPS.
- Do not merge or promote without a repeated, matched, diagnostics-off game test showing no material empty-scene regression and acceptable heavy-load gain, plus startup/scene changes, crash/exit, shader visual and x86 VA checks.
- The archived PSCS `0xc0000005` exit fault and shared 1x1 DXT1 allocation failure remain unresolved.

Rollback: restore the entire matched Candidate 21 trio or stable v1.3.7 trio, never mix build IDs. No VAC safety claims.

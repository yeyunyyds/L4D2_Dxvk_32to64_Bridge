# Candidate 34 — close the blind triage loop; stop adding probes

**Status:** Conservative offline interpretation layer. No game runtime changes, IPC changes, new sampling thread, extra per-command instrumentation, renderer behavior changes, DXVK replacement, package promotion, default configuration changes, or modification of stable main/compatibility backup.

## Purpose

C30 isolates Host VB/IB buffer preparation, actual CPU copy and the wrapped DXVK Lock/Unlock calls, and records declared successful-upload size histograms. C32 wraps nine previously uninstrumented Host RenderTarget/Texture/ShaderConstant state calls with the existing default-off backend scope. C33 wraps the single original Host `waitForCommand` call in a default-off Host receive-path wall timer.

The original 257/70/54 native DXVK x86 screenshots and the earlier 208/46/31 LDB x64 screenshots were not an identical, repeated head-to-head capture; they **cannot establish any one root cause** for the apparent several-millisecond high-load difference. The long paired API-wait log is only an **empty-view foreground** trace from an earlier build without C30–33 scopes.

**Engineering stop rule:** With no new high-pressure diagnostics, yet another micro-optimization or new IPC protocol has no justified evidence base. Make the existing analysis easier to interpret without attributing GPU work, pure CPU usage, queue delay or extra milliseconds to the Bridge by assumption.

## New consolidated, conservative offline tool

`scripts/triage_bridge_replay.py` takes the same paired complete-snapshot log files as the earlier analyzers:

```powershell
python scripts/triage_bridge_replay.py --client "l4d2-api-wait-client-1234.log" --host "l4d2-api-wait-host64-5678.log" > replay-triage.json
```

The PID-style filenames are examples, not measured files. Optional `--begin-tick-ms` / `--end-tick-ms` select a known stable scene interval; without them the analyzer uses each file's first/last complete snapshot, **not** an automatically identified level or render scene. Each source must have at least two complete snapshots, matching process identities and a common time interval.

The result provides:
- Actual Host completed Present count and rate, which are **only normalization denominators**.
- Separate Client `command_queue_full_wait`, `data_queue_full_wait`, `server_response_wait`, `present_semaphore_wait`, `command_mutex_wait` measurements; these wait-path spans may complete instantly and do not directly measure sleeping or processor utilization.
- C33 Host `host_receive_wait` wall-scope time separately, or `unavailable` in legacy logs; never describe it as Host CPU-busy time or pure idle time.
- C30 VB/IB phase coverage and measured successful-upload sizes, distinguishing schema=3 known zero uploads from older recordings with no histogram.
- C32 Host RenderTargetBinding, TextureBinding and ShaderConstant `backend_call` **coverage**, which is `observed` only when a corresponding span completed; absence is never a claim of zero DXVK state work.
- Positive evidence *signals*, missing-coverage warnings, and `causal_root_cause=unproven` and `fps_gain_prediction=unavailable` **by design**. The script intentionally does not create a numerical performance claim from a diagnostic-on trace.

## Interpretation guidance for future one-window capture

| Observed signal in a matched foreground high-pressure interval | What it may justify investigating | What it cannot prove |
| --- | --- | --- |
| Client command/data full-wait scopes | Host drain/credits or producer-consumer scheduling | Host CPU is the bottleneck |
| Host receive-wait durations, little observed Client full-wait | Client work or producer-demand limits | Host really slept / GPU was idle |
| Host C30 buffer-copy cost and declared bytes rise sharply | Duplicate CPU copy path under correct Lock/Unlock ownership | A copy can safely be removed or costs equal GPU upload time |
| C32 Host state backend time dominates measured Host categories | DXVK frontend/state call processing | GPU processing time or x86 vs x64 parity |
| Query response-wait high | D3D9 Query/GetData correctness path | Replies can be cached, dropped or made asynchronous without semantic changes |
| No signal | Current evidence is insufficient | IPC is already optimal or a GPU root cause has been found |

The script cannot tell whether native DXVK actually rendered the same content. Host and Client phase wall times overlap between processes and may be summed across threads; dividing by Present count **does not** produce real per-frame latency. Slow-scene FPS differences require separate diagnostic-OFF captures with equivalent render content and no focus changes.

## Validation and decision

The original C33 experimental Host probe CI remains an independent x86/x64 matched game binary/IPC suite. C34 changes **only offline Python tooling and the Windows/Linux analyzer CI**, and has synthetic tests for legacy missing scopes, observed bounded-queue and response waiting, zero C30 histogram, no Host Present, and disjoint log windows. It must never invent a root-cause verdict.

Do **not** merge the diagnostics onto `main` or deploy as an FPS optimization. The next meaningful optimization decision requires some new representative high-load evidence; until then, C34 closes the current attribution tooling phase.

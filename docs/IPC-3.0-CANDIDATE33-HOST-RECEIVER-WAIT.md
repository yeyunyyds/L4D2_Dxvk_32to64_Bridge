# Candidate 33 — Host receive-wait wall time vs Client pressure waits

**Scope:** Diagnostic-only experiment on `experimental/ipc-3.0-pscs`. No official `main`, v1.3.7 or frozen fallback modification; no change to any D3D9 rendering, IPC message/reply layout, batch size, spin policy, Host semaphore, timeout, data ownership or Command behavior. Runtime performance and in-game rendering have not been validated by this probe.

## Previous evidence and motivation

Candidate 29–31 found a stable ~194–196 Host Presents/s during the long **foreground empty-scene** sample, roughly 527–533k Client Commands/s, and many VB/IB updates. Host VB/IB handler and state-backend timing was subsequently split by the C30 and C32 **default-off** diagnostic probes. C32 built successfully in [CI 48686483813](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48686483813).

The remaining architectural question is not whether LDB performs two GPU draws (it does not), but whether the Host x64 reader is starved waiting for more Client commands, whether Client is blocked on bounded queue credit/replies/Present, or whether both are working concurrently with the GPU/DXVK.

The old `queue_drain` and Client `server_response_wait` phases do **not** time the Host's principal `DeviceBridge::waitForCommand()` receive call. High Host `unattributed` handler wall time does not mean reader idle, and a Host empty receive wait does not mean the GPU is idle.

## Implementation

`scripts/prepare_pscs_host_rx_wait_probe.py` is applied to the generated matched experimental Native tree after Candidate30 and Candidate32 overlays, before source-dependent build identity is calculated. Exact-string match checks are fail closed.

- One new `l4d2_api_wait::Metric::HostReceiveWait` with log name `host_receive_wait`.
- The **single existing** Host `while (!done && DeviceBridge::waitForCommand() == Result::Success)` condition is rewritten to call that exact function once inside the established default-off `Span` helper. The return condition, original wait function, parameters, timeout, spin and wake semantics are unchanged.
- Adds `host_rx_wait_probe=1` to the existing diagnostic snapshot header (keeps schema=3 and the Host buffer histogram intact). When diagnostics are off, no QPC/readout/logging is performed by the added scope; one enabled-flag check and the lambda call boundary may remain.
- Host `waitForCommand` executes outside an API-handler scope; its timing is reported under `api=Other, metric=host_receive_wait`, not under any Draw/Present handler, and is **not** to be combined with Host backend or Client wait totals as a serial frame budget.
- Existing `scripts/analyze_api_wait.py` recognizes the new Host capability field and prevents combining snapshots with different probe flags. `scripts/analyze_bridge_replay_pressure.py` reports Host receiver waiting separately from Client command-full/data-full, response, Present semaphore and mutex wait paths, normalized only as approximate accumulated wall time per Host Present.

No state modifications, duplicate command dequeue, extra thread, IPC field, wire timestamp, GPU query or forced synchronization are introduced.

## Interpretation limits

`host_receive_wait` includes a mix of **genuine producer-idle waiting**, active spin, OS descheduling/wake and actual receiver-side command retrieval. It cannot isolate time in a Windows kernel wait or measure CPU cycles, and the **presence of a long wait is not necessarily a bottleneck**: if Client work is slow, idle Host time is expected.

- Large Host receiver waiting + low Client bounded queue fullness **suggests** Client/GPU/other upstream work may limit demand; it does not prove Client is CPU-bound.
- Low Host waiting + high Client `command_queue_full_wait` **suggests** Host may be unable to drain the queue fast enough or there is scheduling/credit pressure; it does not prove pure Host CPU saturation.
- High Client response-wait can reflect correctness-required D3D9 query replies and asynchronous Host/GPU state. It must not be eliminated by speculation.
- Both Client and Host diagnostic wall totals can overlap in real time; each measurement is aggregate, not the critical path or actual GPU frame time.
- Old Candidate23 logs have no C33 Host span: mark receiver timing **unavailable**, not zero.

The historical native x86 DXVK versus LDB x64 FPS screenshots from different sessions must not be treated as controlled A/B; the ~7–14ms apparent heavy-scene difference has **not** been assigned to Host recv, Client waits, IPC or GPU.

## Validation gate

CI `ipc-3-host-rx-wait-probe.yml` compiles matched experimental x86 Client and x86/x64 Hosts after the C30/C32/C33 overlays, checks default-off diagnostics, buffer Lock/Unlock semantics, Native/compat ordering and startup. Its output is diagnostic-only, not a release. The separate Windows/Linux Python analyzer CI validates old-log absence and new phase separation.

**Next decision:** If available, a single matching diagnostic-on high-pressure window can test whether Client backpressure coincides with Host busy receiving / DXVK working. Do not restart IPC architecture changes or claim an FPS gain from source-only CI.

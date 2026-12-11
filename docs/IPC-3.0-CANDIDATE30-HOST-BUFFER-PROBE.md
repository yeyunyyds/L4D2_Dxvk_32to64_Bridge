# Candidate 30 — Host VB/IB replay-cost separation (diagnostic only)

**Status:** Opt-in diagnostic overlay for the experimental PSCS Native build. No change to shipping main / frozen backup or v1.3.7. No optimization, GPU duplicate render, high-load FPS gain, crash fix, VAC guarantee or performance conclusion is claimed.

## Why

Candidate 29's existing foreground, **empty-scene** Client/Host logs measured Host VertexUnlock and IndexUnlock ~0.351 μs per call, with only ~0.060–0.067 μs per call inside the instrumented DXVK `Lock/Unlock` scopes. **80–83% was previously unattributed**, not shown to be copying. A similarly timed Host DrawIndexedPrimitive handler had a smaller unattributed fraction (~33%). The experiment isolates Host buffer stages before deciding where any further work is justified.

The native x86 DXVK and LDB x64 screenshots were from different test windows, so their FPS deltas are hypotheses about potential high-load overhead, not a controlled causal trace. This Candidate cannot infer GPU workload, actual frame critical path or source-model parity.

## Instrumentation design

`scripts/prepare_pscs_host_buffer_probe.py` runs in a *prepared* matching native branch dependency tree after `scripts/prepare_pscs_native_hotpath.py overlay`, before native build identity generation, and injects only the following **Host-side** diagnostics into the two VB/IB Unlock handlers:

1. `host_buffer_prepare`: scope begins before the existing buffer-handle decoding and ends immediately before calling DXVK `Lock`. Includes command parameter decoding, resource mapping, source pointer selection and validation. Early returns retain the original failure semantics and finalize the scope via RAII. It is not pure cache lookup time.
2. Existing `backend_call` spans still wrap each underlying DXVK buffer `Lock` and `Unlock`, unchanged.
3. `host_buffer_copy`: new nested scope **only** around the original `l4d2_upload::copyBuffer(pbData, data, SizeToLock)`. No extra copy, memset, hash of payload, or change in upload bytes, flags, buffer pointers or allocation occurs.
4. An **opt-in successful Host upload size histogram** increments *after* original copy, DXVK Unlock and error checks succeed. Counts both VB and IB separately; groups declared `SizeToLock` in 0, 1–64, 65–256, 257–1024, 1025–4096, 4097–65536 and >65536 bytes; includes total declared bytes. A recorded 0 means the parameter was 0, **not that an effective no-op or zero-byte Vulkan transfer was proven**. Declared bytes are not GPU uploaded bytes or actual RAM bandwidth.

No new IPC record, channel, reply, synchronization primitive, resource operation, allocator, worker, logging call or per-update payload inspection. When both original `apiWaitDiagnostics` toggles remain off, the injected span constructors only check the global enabled flag and histogram hook returns immediately. The existing diagnostic snapshot worker logs additional cumulative rows **only when explicitly enabled**. Even then per-API QPC/atomic updates affect measured cost, and short individual-call measurements must be treated as perturbed.

`L4D2_API_WAIT_SUMMARY` advertises additive `schema=3 host_buffer_probe=1`. New `L4D2_API_WAIT` metrics are `host_buffer_prepare` and `host_buffer_copy`; new `L4D2_API_WAIT_BUFFER` rows are keyed by snapshot / TID / kind, with declared-byte buckets, all cumulative. The existing schema=2 analyzer accepts these extra lines and remains compatible with older logs. `scripts/analyze_api_wait.py` now computes per-window histogram deltas, while `scripts/analyze_bridge_replay_costs.py` displays the two new phase times and the histograms. Missing scopes in old recordings are reported as **unknown**, never zero CPU/DXVK cost.

## Safety/build gates

- Restore the unchanged experimental native prepared Client+Host, then inject the candidate overlay **only** in that generated dependency checkout. The native source identity includes both modified server dispatch and the opt-in diagnostics header, so a new matched build is never presented as Candidate23 or v1.3.7.
- Check Python parsing for old/new/truncated snapshots and for decreasing counters. Build and run the original API-wait test for both MSVC x86/x64, the Candidate30 disabled-default/attribution histogram C++ test, and existing real VB/IB Shadow, DISCARD, partial/overlap, failure and lease regression suites.
- Compile matched x86 Client, x86 Host and x64 Host, verify protocol identity, run existing startup/IPC full regressions, then package only if all pass. `main` and frozen stable backup remain untouched.
- Distinguish instrumentation's effect from game behavior. An optional future real-game sample should run with both `client.apiWaitDiagnostics=True` and `server.apiWaitDiagnostics=True` to get per-API paired logs; disabled is still the required FPS measurement mode.

## Interpretation / possible next steps

If `host_buffer_copy` dominates the ~80% residual, evaluate elimination of an *actual* copy using existing lease ownership safeguards, not skipping an Unlock. If `host_buffer_prepare` dominates, examine decoded-buffer lookup and source-resolution overhead. If neither does, the residual can include handler bookkeeping, uninstrumented stages and scheduler overhead; changing IPC structure is unjustified on these measurements alone.

Even a large *fractional* reduction of a Host buffer handler is not automatically a similar FPS improvement: the critical path depends on producer, consumer, DXVK frontend, driver and GPU.

**Candidate30 is an instrumented diagnostic build, not a performance release.**

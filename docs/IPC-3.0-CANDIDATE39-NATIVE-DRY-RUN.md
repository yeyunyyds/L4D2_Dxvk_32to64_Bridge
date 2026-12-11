# Candidate 39 — compile-time OFF, no-suppression Client Native render-state dry run

**Status:** Experimental branch integration and portable tests; **not** a shipping FPS optimization. Main, compatibility backup, settings defaults, Host dispatch, packet format, DXVK, UID allocation and replies are untouched.

## Integration

A new bounded, header-only observer in `experiments/ipc-3.0/core/c39_native_observer.h` is copied to the prepared experimental source as `src/util/ipc_full/c39_native_observer.h`. The experimental `scripts/prepare_pscs_native_hotpath.py` injects a hook into the existing native Client `submitNativeScalar` only when **`LDB_PSCS_C39_DRY_RUN=1` is explicitly defined at compile time**. The macro is **not** defined by the normal build or distribution config. A normal build does not include or execute the observer.

The hook runs after `q->submitNative` reports success/failure, under the original shared Client writer lock, before the existing owner release and `s_cmdUID` increment. There are **no new commands, UIDs, waits, reply records, code paths that skip a call, or state changes to the renderer**. There is no runtime toggle in this version.

Only native `SetRenderState` is recorded. DrawPrimitive/DrawIndexedPrimitive and every other tracked native operation are conservative barriers. An unobserved generic/upload/query command will ordinarily create a UID gap; any gap, device change, failed submission or 64-distinct-key capacity limit flushes the candidate window. A local state getter that sends no command may remain invisible; a StateBlock may have special semantics. Consequently **same-value and changed-value counters are only syntactic possible repetitions, not proven safely removable calls**. They can be strict undercounts of the true state-rewrite volume.

With the compile-time flag on, one summary log line is attempted per 1,048,576 native submissions. No logging is performed in a normal build. The observer is invoked only for the existing eight native opcodes, not every D3D9 setter. The observed output is not an FPS measurement and can perturb the diagnostic build.

## Contract and CI

- `tests/ipc-3.0/c39_native_observer.cpp`: read-only output counts, same vs changed writes, draw/other barriers, UID gaps, failure, device changes, bounded 64-key window and UID wrap; explicit checks stay active in Release.
- Portable Windows/Linux CMake/CTests include the new C39 observer.
- C38 static seam audit and existing normal native overlay build still apply.
- `scripts/prepare_pscs_native_build.py` adds the generated header to the source-hash manifest, so an experimental game package cannot silently omit the new source from its identity.

## How to enable for a deliberate diagnostic build

Enable **only in the Client x86 compile** with a compiler definition equivalent to `LDB_PSCS_C39_DRY_RUN=1` while preparing the experimental native overlay. That produces diagnostic logging but does not suppress any D3D9 call. This is **not** a `bridge.conf` option. Do not distribute that build as the normal version. The non-publishing Candidate 14 Windows CI compiles the prepared x86 Client with `CL=/DLDB_PSCS_C39_DRY_RUN=1` to check the opt-in integration, while the matched package workflow continues to build with diagnostics disabled. Neither workflow publishes an opt-in diagnostic build as a release. This compile check does not establish runtime/game equivalence.

## C40 gate

Before removing any call, establish the actual optional reply policy and local HRESULT validation, StateBlock/getter visibility and writer lifecycle for **all** generic/native/upload paths. A syntactic counter alone can never satisfy that gate. If measured candidate frequency is low, stop the compaction experiment rather than adding another IPC layer.

No claim of improved high-pressure FPS, equivalent GPU presentation, or game-tested behavior.

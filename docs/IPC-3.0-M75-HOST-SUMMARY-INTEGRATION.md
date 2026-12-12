# M75 — bounded x64 Host route receipt (engineering integration)

**Status:** isolated main-engineering implementation in `research/ipc3-m75-host-summary`, not accepted until actual x64 Host/x86 Client build and real paired-process route receipts succeed. S4 independently owns [measurement adjudication](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-s4-evidence-harness/docs/IPC-3.0-S4-M75-MEASUREMENT.md). This implementation is **not** a displayed-frame collector and has no performance claim.

## Host route accounting and fixed provenance

The source-locked `prepare_pscs_m75_host.py` applies **after M73** and **before C63**, only to the disposable publicly available Bridge checkout. It installs a small `m75_host_route_counters.h` with relaxed bounded atomics. There is no allocation, text formatting, timer, lock, IPC additional opcode or DXVK ABI change in each Draw.

- **Direct:** increment exactly once for each actual Draw/DrawIndexed record in the C51 v3 receiver's successful, fully UID-validated native batch acknowledgment loop. Do NOT mistake one receiver **batch** for one Draw.
- **Native scalar:** increment once after the original Native scalar D3D9 Draw/DrawIndexed backend invocation; this path exists even in ordinary Host modes.
- **Generic scalar:** increment at the real generic D3D9 Draw/DrawIndexed/DrawUP case after Host resource lookup. This is independent of Native scalar and Direct.
- **Reset:** advance epoch only after successful actual Host D3D9 Reset. No inferred Reset from client-side timestamps, map change, missing logs or frame colors.
- **UID:** maintain monotonic max Draw UID and first UID, flag an out-of-order or repeated Draw UID as `duplicate_uid_count`, conservatively failing closed when UID order is unknown. One Host device token is tracked; mixed-device routes flag `different_device_draws`, never silently attributed to the first device. All atomics are bounded; Reset output caps at 16 epochs and reports `reset_overflow=true` if truncated.

At graceful exit from the single ordered Host command loop, write **one** `M75_ROUTE_SESSION` JSON line containing `source=bounded_session_summary`, `observer_mode`, actual Direct/NativeScalar/GenericScalar counts, total executed Draws, duplicate/anomalous UID count, device token, Host PID, Bridge session GUID, Reset epochs and overflow indicators. No Draw-level or frame-level log messages are emitted by M75. If the Host crashes or is killed before its single summary, **the route receipt is missing and S4 must not accept the capture**.

`LDB_M75_SUMMARY=1` adds the first/last UID pair to the single shutdown receipt; `0` emits the **same minimal route counters** without the extra fields, so observer-off still has real route provenance. Both variants deliberately count the same Draws. This compares additional summary overhead versus minimal bounded counting; it **does not** measure the absolute cost of the minimal atomic counters compared with a build containing no instrumentation. State that residual uncertainty. Never enable M73 per-Draw log or Host API Wait diagnostics in a real timed capture.

## Important limits and acceptance gate

S4's independent `m75_review.py` additionally requires physically presented frame time CSVs (Present callbacks alone insufficient), AB/BA scene order, S4's independent observer A/A and same-version A/A noise checks, sample loss, CPU/VA and game conditions. This Host receipt is one necessary input, not a substitute for independently capturing actual display timing. It does not supply CPU/GPU timing fields, IPC bytes or queue age; absent measurements are **null**, never inferred from Draw counts.

Before M merges this header/overlay into the integration branch, require: fast allocation-free CPU tests; exact x86 Client/x64 Host Release compilation and source identity; actual paired-process eight-Draw route/pixel equivalence; one-to-one raw UID and Reset verification; S4 independent source/route interpretation. **Do not enable in production, change stable main, mix mismatched binaries, or claim game FPS.** Files are based only on public Bridge/DXVK APIs and independent test code.

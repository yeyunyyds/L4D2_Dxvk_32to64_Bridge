# S4 M105 P0 · Frozen-empty and outstanding-return cross-stage admission

Central #24 dispatch 2026-12-13 21:39 UTC. S4 independently examines two negative states on **exact current M PR #76 source** `418d6c34f0fa1b984f73779ed8bdca6251e30285` without modifying M's actual game paths.

## Physical chain stages must not be conflated

1. **Simulated cross-stage state**: real source-compiled `Receipts`, `OriginalSourceWriterBarrier` and `HostLoanFence` with test-driven events. This is the level tested here. It is NOT a physical x86-to-Host FIFO, nor a native D3D9 Release.
2. **Physical FIFO completed**: original 0xfffc same FIFO, source STOP cacheline and original Host reader witness, separately verified by M's original queue fixture; does not imply actual COM or pixels.
3. **Real backend Reset completed**: exact device, original UID, authenticated backend HRESULT and new epoch; pending true Host COM callbacks need separate S3/native proof. S4 source regression uses constructed acknowledgements and cannot alone establish this.
4. **Actual user-visible dynamic pixels**: requires physical display capture of active scene on attributed Client/Host Device and swapchain, not Host Present S_OK or 600 returned counters. User's known Mode0 main-menu freeze and pre-Reset 9.74s Client Present gap remain open.

## Source-locked negative controls and positive empty case

* **Frozen empty table (negative)**: zero active resources yet resetPhase=Frozen or HostRevoked. `Receipts::reset()` cannot unfreeze it; `quiescent()` must stay false. A missing Host same-UID ACK cannot make backend S_OK alone reopen. Even after authentic ACK, `OriginalSourceWriterBarrier::BackendResetOnly` prevents ordinary Native/Typed. Only accepted one true backend Reset original UID and receipt-finish permit later open.
* **Normal empty table (positive)**: before any STOP/Reset transition, zero-live `Receipts::quiescent()` legitimately true. After a fully joined test-only Host ACK/backend completion, empty source clears and writer reopens.
* **Public resource count zero, outstanding original loan (negative)**: `HostLoanFence` still owns a Ticket even though a separate public count is zero. After Close, `drained()` is false and `tryOneFinalDrainClassified` must not call the irreversible finalizer. Only when the **original credit has actually returned** can it execute once. This test does not simulate the native COM Release callback, therefore independently require S3 VerifiedRegistry activeOperations/pendingDrops/pin quiescence on actual Host.
* **Partial irreversible finalizer (negative)**: `UnknownOrPartiallyCommitted` permanently poisons epoch and forbids any second revoke attempt.

Source pins via Git blobs:
- `m105_original_reset_source_barrier.h` `5a19cc276b8c28ed496f1fc35cda6029f5cd2ba0`
- `m105_source_resource_receipts.h` `0fbd65f81b7e232296d50e72c8cba4e3dc41f52d`
- `m102_m105_original_host_loan_fence.h` `176374f3d28c1cbffde36ea4b5d091d632b43cf0`

Native test: `tests/ipc-3.0/direct-span/s4_m105_empty_frozen_pending_return.cpp`. Windows MSVC / Linux GCC workflow `.github/workflows/ipc-3-s4-m105-empty-frozen-pending.yml`. No M production source changed, no user test requested or player package. The field evidence join `scripts/s4_m105_reset_display_evidence_join.py` remains an independent same-build/session/Device report with no synthetic FPS or M106 promotion.

## M/S1/S3 ownership

M uniquely integrates source Writer STOP, same physical 0xfffc ACK and actual backend Reset once; S3 native callback completion is necessary even when public resource count=0; S1 PR #100 positive `authenticated=1` for Host Device/Swapchain Present attests **Device9 owner**, not moving displayed pixels. S4 combines physical evidence only after actual run; `authenticated=0`, absent swapchain, or static physical pixels must remain UNKNOWN / FROZEN. Mode0/1/2 and FPS/P99/M106 retest remain suspended.


## Integrated same-build Reset + display review (new)

The existing `scripts/s4_m105_reset_display_evidence_join.py` now optionally consumes `reset.source_reset_phase` (`Normal` / `Frozen` / `HostRevoked`), `reset.source_active_resources`, `reset.host_public_resources`, `reset.host_outstanding_original_loans`, `reset.host_pending_native_com_callbacks`, and `display.s1_present_owner_authenticated`. Optional `reset.actual_fifo_positive_witness` and `reset.native_com_callbacks_returned` are reported as source claims, not independently certified by S4. Explicit contradictions are detected even when other field booleans appear positive:

- `FROZEN_EMPTY_PREMATURE_LEGACY_REOPEN`: phase is Frozen/HostRevoked, active count=0, but old legacy has been reported reopened.
- `PUBLIC_ZERO_PENDING_RETURN_PREMATURE_S3_RETIRE`: public Host resources=0, old loan outstanding or native COM callback unreturned, yet S3 retired is claimed true.
- `PRESENT_OR_ACK_NOT_VISUAL_CONTINUITY`: S1 authenticated Device/Swapchain Host Present owner alone is insufficient when the actual physical displayed pixels do not change.

Unknown native callback counts are **not** silently converted to zero and never independently prove S3 COM quiescence. The script always withholds game Reset/visual/FPS/M106 certification. Eight new regression cases in `tests/test_s4_m105_reset_display_evidence_join.py` run along with its original 16 Windows/Linux tests. Latest join workflow is `ipc-3-s4-m105-reset-display-join.yml`.

This is a source-neutral verdict over submitted evidence, **not a new original Client/Host instrumented capture** and not a substitute for S3 real COM callback and device pixel tests.

# S3 M105 P0 — exception-safe original Host retirement fence

**Scope:** S3 Draft PR #67 only; optional M105 Host x64 adapter, default OFF. No M100 wire/UID, C53 publisher, original queue, M90/M99 or stable v1.3.8 changes. This is native lifetime hardening, **not a gameplay Reset or frozen display fix**.

## Audited upstream M integration

M current PR #76 introduced a real per-`OriginalHostCreateDeviceOwner` `HostLoanFence`:
- The genuine original Host `0xfffe` reader wins a ticket before touching `session_`, verified S3 or the global original endpoint.
- A ticket is credited back only after original `m105ReadOriginalDirect -> m105FinishOriginal -> finishRead` succeeds; V2 Accepted is not enough.
- The genuine `0xfffc` head checks the shared original UploadPool state and reader-local refs. It still passes `authenticatedClientPublicationStopped=false` to the Host owner. Thus game Reset **must remain denied** until M/S2 prove original Writer stop under the same mutex and authentic UID/ordinal ordering.
- The remaining Host strict retirement also needs ledger empty, S3 `resetAfterRetirement` to accept no live slots/Pins/pending COM/operations and an exact same original endpoint. S3's ticket count alone cannot prove all old original pool loans.

As of M #76 source head `2f0628c190d7c20c6e89583e74509bc3a6e52d14`, M has imported the prior S3 Host fence header blob `ddabba76dc8ae99ff1b2a9b0239e3ac86d1e856e`; it does **not** include the exception quarantine below. M owns any later import and source-lock update.

## New independent risk and fail-closed repair

Original `HostLoanFence::tryOneFinalDrain` sets `committing_=true` then executes a Host/S3 finalizer. If the finalizer throws after a native COM/Host callback may have partly mutated the epoch, the old implementation let the exception leave the method without clearing `committing_`, and without explicit `Poisoned`. That is a stuck, ambiguous state, not a provably retryable BUSY.

S3 source commits:
- `2ff29729be39a59144171cd954ec6caf21085143`: catch *any exception* at the single finalizer boundary, mark old epoch `Poisoned`, clear `committing_`, return false. No successful Reset ACK; old ticket acquisition and second finalizer invocation stay forbidden.
- `b98bd453d9cc7f24cfa39188d80a9810d33e7599`: deterministic two-thread regression. Finalizer blocks then throws; the competing finalizer is refused while active, and all subsequent tickets/finalizers are refused after Poison. The standard nonthrowing COM-Pin BUSY sequence still retries and succeeds exactly once.

New importable S3 file: `experiments/ipc-3.0/direct-span/m102_m105_original_host_loan_fence.h` Git blob `c5b583a31690bfb8d4d2f1de0118d625ff0208e7`. The new behavior changes only exception paths, without ABI changes or locks added to the ordinary ticket hot path.

**Distinct caution:** an ordinary finalizer `return false` is retryable only if its caller can prove no irreversible partial mutation occurred. The S3 generic bool callback cannot tell `BUSY before mutation` apart from `failure after partial detach`. M must keep the old epoch sealed and fail closed on unclear outcomes; do not treat this patch as positive Host publication-stop proof or authorizing Reset.

## Verification

[S3 original Host loan fence workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49091464989) builds the real S3 `m102_registry.cpp` and the modified fixture against the pinned original M source on Windows MSVC x64 and Linux GCC. Expected marker includes `exception_poison=1`. [S3 native registry workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49091464950) and [original Host API interop workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49091464990) are independent regression gates. **Check their terminal CI status before claiming all platforms passed.**

M must still complete independently authenticated Client Writer stop, actual `0xfffc` ACK, backend Reset/ResetEx and old-epoch restoration; S1/S4 must verify real dynamic displayed pixels and the separate pre-Reset 9.7-second Present gap. Do not request another old Mode0 player test.


## 2026-12-13 continuation — typed Host admission/result frontier

New source commits:
- [`573a2ae9`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/573a2ae9daad6c03d6e087209b12d5f9e88dd67a): `HostLoanFence::FinalDrainOutcome` and `tryOneFinalDrainClassified` require the Host to say `Completed`, `BusyBeforeMutation` or `UnknownOrPartiallyCommitted`.
- [`296bfd02`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/296bfd0291d072be3acef92f31cd8b3edc03234f): real S3 `VerifiedDeviceRegistry` strict epoch transition fixture. First a live COM slot yields **pre-mutation Busy**; then registered COM retires and S3 `resetAfterRetirement` returns `Ok` (irreversible epoch advance), while the simulated separate Host detach is refused. The classified Host fence must mark Poison and never run the finalizer again. Also rejects invalid outcome enum values and accepts precisely one normal completed finalizer.

This is a forward-compatible **additional S3 API**. The old `tryOneFinalDrain(bool)` remains for M's pinned source and existing tests; it maps `false` to **assumed** pre-mutation Busy, which is NOT justified for M's multi-stage `detachAfterRealDrain` until its source explicitly classifies the failure. No M production branch auto-import was attempted.

### Exact M integration boundary

At original `0xfffc` same-thread owned queue head, the proof chain MUST remain:
1. Host independently observes authenticated S2 original Writer STOP + exact UID/ordinal and no fourth `submitNativeScalar` bypass; the 72B offer's self-assertion cannot satisfy this.
2. Host reader owns original `0xfffc` head, proves all shared UploadPool Lease/reader refs returned and the exact producer frontier. Those are not stable in the presence of an unsealed writer.
3. Close this same Host Owner's `HostLoanFence` and wait until every older `0xfffe` borrowed ticket is completed; no reborrow after closure.
4. Under the same old trusted DeviceKey and original Host session, require S3 ledger complete retirement, no live COM slots, no CPU Pins, no callbacks still in flight; successful `resetAfterRetirement` is an **irreversible** epoch advance.
5. Classify any later failure as `UnknownOrPartiallyCommitted`, not ordinary Busy. Only a failure PROVEN before (4) AND any other owner mutation is `BusyBeforeMutation`; the typed callback cannot magically establish that proof by itself.
6. Only after complete original Host Endpoint detach and physical same-UID 72B ACK can M permit a single backend Reset/ResetEx under S2's still-sealed writer barrier. A successful Host ACK is not a GPU/display pixel success.

**Important source observation:** `VerifiedDeviceRegistry::resetImpl` can call the lower `Registry::reset(nextEpoch)` before it reacquires its wrapper mutex; a concurrent `shutdown()` can mark it closed before final wrapper-key commit, making an outward failure unsuitable for blind retry. A status `false` from the whole Owner is therefore not sufficient to prove a harmless Busy.

Minimal illustrative integration contract (NOT a patch to M original source):

```cpp
using Outcome = ldb_m102_original_loan::HostLoanFence::FinalDrainOutcome;
return loanFence->tryOneFinalDrainClassified([&]() -> Outcome {
  if (!hostReadOnlyPreflightOfSameSessionAndAllLoansAndCom()) {
    // ONLY if no old-epoch mutation was performed yet.
    return Outcome::BusyBeforeMutation;
  }
  if (detachActualOriginalHostAndS3Com()) return Outcome::Completed;
  // Without a phase-specific irreversible-mutation receipt, conservative.
  return Outcome::UnknownOrPartiallyCommitted;
});
```

Do not copy the hypothetical helper function names as real production hooks. M must use its true `OriginalHostSession`, `OriginalD3D9S3Device`, original writer witness and existing Host calls rather than inventing new queue, COM device or UID.

Updated fixture marker: `classified_partial_retire=1`; see [S3 real original Host CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096026316), [actual M105 API](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096026318), [Registry baseline](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49096026327). **Verify terminal results** before treating these links as success. This native source proof does not enable game Reset, fix frozen menu, establish display updates or measure FPS/P99.

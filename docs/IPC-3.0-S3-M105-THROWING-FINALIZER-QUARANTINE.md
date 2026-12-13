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

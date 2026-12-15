# S1 P0 — delayed original x86 ACK may NOT erase new implicit COM shadow

## Source-verified hole in merged M #142

Merged M #142 imports the original S1 backend-only implicit candidate shadow alongside M #139 actual LDB old COM adopted-reference Reset veto. The original `ActualHostReaderTrace::advanceAfterIndependentlyVerifiedBackendReset(source,true,true,true)` rearmed the **old** `OriginalImplicitLifetime` and then cleared `postBackendCandidates_`, `candidateCount_`, `badCandidate_`, and all shadow bookkeeping.

This transition was unsafe when an authentic original Host64 reader had **already** observed new implicit `LinkSwapchain` or `LinkBackBuffer` after real backend Reset S_OK but before an independent authenticated x86 original 72B ACK attestation arrived. Those Link commands represent real new COM-owned objects and original resource map entries. Erasing the shadow without replaying and authenticating those new handles into the verified next ledger loses their life-cycle evidence. Even an already poisoned wrong-device / duplicate-new-Link shadow could be erased by a later bool-only success.

This is **not evidence of a real COM leak or a gameplay freeze**; it is a fail-closed source-transition bug in the optional metadata witness, where a future second Reset classification might become incorrectly clean.

## Minimal production-source-neutral fix

In the existing header method, refuse automatic verified epoch rearm if **any** of these hold:

- `badRelease_`: real old Host owned COM Release/map erase was not positively witnessed.
- `badCandidate_`: shadow was poisoned by wrong device/order/duplicate.
- `backendSucceededWithOldRefs_`: real backend returned S_OK while observed original refs still live.
- `candidateCount_ != 0`: at least one new implicit COM Link has already been observed under an unverified shadow.

If no shadow Link was seen and the original M authenticated ACK, old COM inventory and backend S_OK are independently established, original verified epoch advancement is still possible. If shadow Link(s) are already present, a future full solution requires an explicit M-owned candidate-to-verified promotion that reconciles actual original UID, device, COM ownership map, releases and Client receipt **without requiring the game to repeat already emitted Link commands**. The simple boolean rearm must not simulate that.

## Real validation without redundant game tests

The source-neutral native S1 suite now includes 14 lifecycle cases: late authenticated ACK after three postbackend candidate Links returns false without dropping shadow, poison survives attempted ACK, and true independently verified x86 ACK *before* any new candidate may still advance a clean old epoch.

M's **source-locked actual production LDB** `SwapchainReferences` native class test now holds one adopted new COM object and asserts a late verified ACK cannot erase its shadow evidence or bypass M's original Host Reset veto; a wrong-source poisoned shadow remains refused. Windows MSVC uses the exact real original LDB COM class extracted from the pinned git patch and M's unchanged real source `canAttemptOneWayHostReset`.

The focused CI only compiles native C++ source tests, not full original C53 game Host, official DXVK 2.6.1 renderer or player package, because those source stages and original Reset/ResetEx instrumentation were unchanged from M #142's terminal build. No extra COM calls, packets, backend Reset or source path added in the library.

## Ownership boundary

M owns any candidate promotion/ACK cross-process bridge and the exclusive Reset-positive experiment. This fail-closed change neither grants positive Reset nor proves a game process, independent physical displayed frames, ResetEx continuity, FPS, or a resolved frozen menu. Stable v1.3.8/M100, Mode1/2 and M106 remain unchanged.

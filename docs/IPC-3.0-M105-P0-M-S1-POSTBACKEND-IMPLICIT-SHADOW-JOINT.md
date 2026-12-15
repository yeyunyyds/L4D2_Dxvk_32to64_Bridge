# M105 P0 — one original Host64: old real COM retirement → backend Reset/ResetEx S_OK → unverified new implicit Link shadow

**Purpose:** Integrate [S1 #138](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/138) into M only after M's
[atomic S3 preflight #137](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/137),
[old actual LDB COM map Reset veto #139](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/139)
and [source-header physical original Reset case #141](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/141)
are merged. No independent conflicting game branch or stable DLL change.

The previous S1 ledger tracks original Host64 implicit SwapChain, Backbuffer and AutoDepthStencil adopted references and observes their real COM-owned Release and map erasure. After a *genuine* backend Reset/ResetEx returns `D3D_OK`, the old tracer still had `sawOriginalLink`; fresh client Links could poison the old ledger and be misclassified as a leak. The Host's backend `S_OK` does **not** authenticate x86's prior UID72 ACK, so advancing the trusted old ledger would be even more dangerous.

This integration ports only S1's four reviewed files: the actual original-reader trace C++ class, exact original Host64 source-only injector, its source negatives, and native C++ lifecycle suite. It introduces a bounded candidate shadow for new implicit Links while retaining the old COM proof in `inspectSealedOldEpoch()`. Normal `inspect()` after backend-only success becomes `NoVerifiedImplicitLink` (or poisoned if invalid) and cannot pass M's existing `canAttemptOneWayHostReset()`. The M positive one-way canary still uses current `originalReaderTrace().inspect(m105ResetSource)`, not the sealed-old backdoor.

## Single composite source and native proof

A dedicated CI clones M's already successful whole-original Host64 source compile, with **all** source preparation stages, M #139's actual LDB `SwapchainReferences` read-only reference-count gate and S1 #138's true original Host `Reset` and `ResetEx` result sites in the **same build**. It preserves source receipts and the production `m105ResetPositiveGateEnabled=false` branch. The real original Host64 MSVC build must include S1's original Reset/ResetEx shadow source, the M one-way canary and M adopted COM veto at once.

Fast Linux CI verifies the complete S1 source negatives plus the genuine S1 native ledger. Windows MSVC compiles both the prior source-exact LDB adopted COM map test and an added joined test with the **actual S1 trace class + actual M gate + real LDB COM ownership class** (only fake IUnknown ref-count sensors). The joined test proves full old owned COM retirement is necessary; backend-only success keeps old proof sealed but ordinary `inspect` refuses; recycled postbackend handles are recorded as unverified, new actual Host map refs veto second Reset, missing x86 ACK cannot rearm, wrong source poisons candidate. No side queues/COM getters/Render calls, no positive game authority.

## Limits

All M original physical C53 x86 Client32↔Host64 two-process Reset and exact source UID tests from #141 remain passed and unchanged. The new build compiles the *entire production Host64 source*, **but does not execute the complete game Host program** or test real game ResetEx, actual new game Window/SwapChain/Depth link, authenticated x86 receipt after reset, moving DWM pixels or frozen-menu repair. No player build, FPS measurement, new runtime feature flag, M100 ABI or v1.3.8 change. Positive original game reset remains off.

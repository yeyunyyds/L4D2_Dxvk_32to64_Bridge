# S3 M105 — field-confirmed fourth current-chain child vs genuine S3 second Reset

## Context and scope

M [#189](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/189) was motivated by **real second Mode0 field logs**: the original Host's new epoch-2 `0xfffd` saw three valid current implicit roots and exactly **one additional current-chain child** already in the actual Host COM-owned `SwapchainReferences` table. The legacy all-global-three condition vetoed this as `UnexpectedOwnedCount` and yielded result=5. M's patch admits only this very narrow (four total) case after verified old original drain, backend Reset S_OK and genuinely ordered Link UIDs, then rechecks child handle and typed identity at S1 same-Offer promotion. This acceptance change does **not** itself establish moving pixels, frame generation or that the freeze has been fixed.

**The S3-specific invariant** is not "four refs allowed forever." It is that a legitimate Host COM-owned implicit child **is not** an S3 Registry VB/IB/Tex token, and the two independent ownership frontiers must **BOTH** be satisfied before a *subsequent* original Host epoch Reset. In particular:

1. A successful new epoch S3 Ledger installation and an empty/ready S3 Registry **cannot certify that the old Host COM-owned SwapchainReferences map is empty**. A child may still hold its own `IUnknown` ref and must be physically retired through the actual original `releaseChildren(parentChainHandle,...)` call, before its parent swapchain ref is released.
2. Conversely, original Host `SwapchainReferences` reaching zero does **not** certify that all S3 verified Pin Cookies, Registry native COM owners or original FIFO Loan tickets are gone. The Host's authenticated original STOP / UploadPool and S3 preflight must independently pass, then old S3 Registry/Host Ledger may retire **once**.
3. The new epoch's first next Reset should obey the same gates, without accepting a previous epoch's identity or releasing the same native COM object twice.

## Cross-layer test (different from M #189 / S3 #183)

`tests/ipc-3.0/direct-span/s3_m105_current_child_registry_second_reset_joint.cpp` runs one native sequence using **all four genuine production components**:

- The **real original LDB `SwapchainReferences` C++ class extracted source-locked** through `scripts/s1_m105_stage_owned_root_rejection_detail.py --native-fixture`, with exact M #189 `verifyFieldScope`, the four-entry owned reference inventory, and actual `releaseChildren`/per-handle `Release` methods.
- The **actual** `ldb_m105_p0_old_implicit::canAttemptOneWayHostReset` global-empty gate. Its manually supplied metadata mirror is clearly a **test witness**, not original FIFO or actual user field evidence.
- The **actual** M102 `m102_registry.cpp`, `VerifiedDeviceRegistry`, `M105VerifiedBinding`, M105 Host `Ledger`, including one real native callback AddRef/Release for a new-epoch VB registered by the original Host Ledger. Host device/session/UID and COM are deliberately fake stand-ins and do not cross IPC.
- The actual `m102_m105_original_host_loan_fence.h::HostLoanFence` classified one-way reset frontiers, including live original ticket, returned original credit, live S3 Pin, S3 native revoke, strict `resetAfterRetirement`, post-clear disabled Host Ledger and no repeated finalizer.

**Sequence / expected negatives:** Starting with three exact implicit roots plus one chain-owned child, new original S3 VB is registered and held by one CPU Pin. An original loan ticket blocks the finalizer. On returning the ticket, the child prevents Host Reset even though the candidate new S3 Registry can be read. Physical release of BB/depth, then the real `releaseChildren(chain)` once, then parent chain Release brings the actual original Host COM map to zero; the original global-empty gate now passes but **the live S3 Pin still vetoes** reset before any Ledger/Registry mutation. Only after the exact Pin is returned can the classified finalizer revoke the live S3 VB COM AddRef, advance the new-epoch Registry (original key rejected afterward), clear the Ledger, and commit exactly once. Late Pin/Retire attempts and duplicate child release do not succeed. Every original mock COM owned ref is released once, every verified S3 COM extra AddRef once.

This specifically covers the **new combination** of the field-confirmed fourth implicit child with real **new S3 verified resource** and the **next** Reset, which M #189 independently tests on the S1 original COM side and S3 #183 tests on the separate Registry Pin/Loan side. No new production runtime, no new protocol, no changed/reset-abused acceptance rule, no extra caller locks or per-Draw overhead.

## CI and handoff

`.github/workflows/ipc3-s3-m105-field-child-real-s3-second-reset-joint.yml` executes the native fixture and original source extraction on Windows x64 MSVC and Linux GCC. It intentionally **does not** rebuild M's current full four-PE official DXVK261 package. All changes are test/workflow/docs only.

Merge this evidence **only after M #189**: the S3 branch was cut from M's exact field-fix draft head `48ba93d311557b63aac8ca7e6454b6d31c6dc9f6`. The proper test base is `research/ipc3-m105-current-chain-child-rearm`, not the older M integration base. M retains source/runtime authority and sole coordinated Mode0 testing. Do not use green native CI to declare `result=5` fixed in game or moving pixels restored. M #184 historical diagnostic, S2's separate failure writer stop and S3's separate #188 post-COMMIT duplicate Offer fail-stop should not be silently mixed into a one-variable player trial.

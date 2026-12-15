# S1 M105 P0 — post-backend Reset/ResetEx new implicit shadow, NOT verified x86 ACK

## The concrete gap after M #135

Merged M #135 physically executed the entire original Host C53 production 0xfffc source *case* against a genuine original Client32↔Host64 FIFO test adapter. It did not execute the real game's complete Host main binary or original implicit SwapChain/Backbuffer/AutoDepth release and new generation re-Link.

Merged S1 #130 / M #131 already compile the original production Host Link/Release telemetry and same-source Reset canary together. But the old **single-epoch** ActualHostReaderTrace retains sawChain=true and remains at old epoch after backend Reset S_OK. The original source stage never calls advanceAfterIndependentlyVerifiedBackendReset(), since Host backend success alone cannot establish the x86 Client's 72-byte ACK UID/challenge validation. Therefore a legitimate newly linked Client32 SwapChain after backend success would be rejected by the old observer, potentially appearing as a poisoned old generation even when the real underlying COM mapping is correct.

The fix is to make the diagnostic preserve its old reference proof and record post-backend Link/Backbuffer/Depth as an **unverified shadow**. There is no Reset positive-gate change, no extra Release/AddRef/GetSwapChain, no added IPC, and no presumption that Client accepted the ACK.

## Concrete behavior

The S1 C++ actual Host reader trace retains the old bounded reference ledger and exact owned Release/map-erasure counting. It adds a second bounded 256-slot **metadata-only candidate** array.

- Before backend Reset success: every genuine old Link and original Surface_Destroy/Unlink or SwapChain_Destroy keeps existing S1 original owner-ref semantics unchanged. Missing owned Release/erasure remains poisoned. Parent release never silently releases owner0 direct implicit surface pins.
- After actual original Host Reset **or ResetEx** returns D3D_OK, a read-only hook calls noteRealBackendResetResult(source_device,true) after the already existing backend call and original diagnostic; a failure records failure only, and does not enter a candidate epoch.
- A successful backend result only permits *observing* subsequent actual new Host LinkSwapchain, LinkBackBuffer and LinkAutoDepthStencil under one original source device as an **unverified candidate**. This does not update old owned COM counts, create a new verified epoch, or certify the original x86 ACK. Its bounded set rejects zero/duplicate handles, wrong source device, child before parent chain, second chain without a verified boundary, and overflow.
- If backend says success **while old observed COM references still live** or the old ledger is poisoned, all candidate links fail closed, not treated as a valid recovered game. A repeated backend-success event without a true verified boundary also marks shadow poisoned.
- inspectSealedOldEpoch(source) preserves the original old reference retirement evidence separately. Ordinary inspect(source) after backend S_OK returns NoVerifiedImplicitLink for a clean unverified candidate or PoisonedOrOverflow for an invalid candidate; **it cannot reuse the old AllObservedOldReferencesRetired as a second Reset authorization**.
- Only a future separately M-authenticated actual old-epoch COM clearance, real backend S_OK and correct same-epoch x86 ACK may invoke advanceAfterIndependentlyVerifiedBackendReset() to rearm the *verified* ledger **before any new shadow Link occurs**. Once even one new Link has been observed, simply erasing the shadow after a delayed ACK would lose real new COM ownership evidence and could falsely let a subsequent Reset through. Therefore the method now fails closed when candidateCount>0 or the shadow is poisoned; M must implement an independently audited candidate-to-verified promotion/reconciliation to handle an ACK proven *after* postbackend links. This source-neutral code neither produces nor verifies that ACK. Host-only backend S_OK is insufficient.
- Three original production link sites log a short privacy-safe postbackend candidate marker identifying the kind (chain/backbuffer/depth), backend success observed, accepted shadow status and shadow poisoned status. All markers explicitly say client_ack_proven=0, new_epoch_verified=0, reset_authorized=0. On actual original Host Reset and ResetEx result hooks, source marks backend-only, with client_ack_proven=0. No raw HWND/Client handle/COM pointer/UID is written.
- The default LDB M105 game positive Reset gate remains **false** in M's source; both hooks require existing _WIN64 && LDB_M105_EXPERIMENTAL_QUEUE_HOOK && LDB_S1_M105_P0_IMPLICIT_REF_TRACE. Staged changes occur only in disposable .deps original C53 Host source under CI and are reviewed by M.

## Safety and proof limits

A clean unverified candidate is not an accepted new generation: it proves only a Host-side diagnostic sequence, not the original Client32 receipt, authentic same-launch chain, true backend new implicit COM identity, physical changed game pixels or absence of frozen display.

The existing S1 #133 strict Client32/Host64 same-launch log join remains the tool for authentic source UID association, and requires M's independent launch manifest and later S4 physically moving-frame evidence. This shadow neither fulfills nor replaces those checks.

There is **NO** new game package, no single-user trial, no stable v1.3.8 or M100 ABI change, no Mode1/2/M106/FPS or release authorization. M retains exclusive Reset positive-control and the one approved eventual DXVK 2.6.1 Mode0 deployment.

## Offline tests

The additive S1 native source-neutral tests cover true old owner0 refs, postbackend-success shadow with recycled x86 handles, old counts unchanged, missing real old COM release, wrong device, duplicate new chain, child-before-chain, invalid backend result and no-ACK rearm refusal. Existing S1 source-negative tests additionally verify the exact production Reset/ResetEx result hooks and three original Link candidate markers.

The new CI workflows reuse the formerly accepted **M #131 source prepare+joint real C53 Host64 native MSVC compile**, plus a tiny independent Linux/Windows native C++17 and Python matrix. No original game or x86 Client process is launched, and official261 is not rebuilt by this change.

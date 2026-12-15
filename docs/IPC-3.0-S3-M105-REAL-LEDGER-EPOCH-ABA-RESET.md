# S3 M105 real Host Ledger + S3 COM Registry + Source Receipts epoch ABA native proof

**M current integration base:** `1ce62417d979bcc928c14e552546ded9b63c41e5`, after M merged S1 #151 and #152; no runtime/protocol/DXVK/PSCS changes.

Central #29 resumed Mode1/2 development but M explicitly blocks in-game Mode2 until the **genuine second original 0xfffd CreateDevice authenticated postreset**. An epoch boundary with a new source ID may reuse the same S3 Host slot/generation. S3 must never identify resources from slot/generation alone.

## Different from previous tests

Existing `test_m105_live_reset_crossphase.cpp` connects real Client and Host Ledger source classes but **replaces the S3 Registry with a Fake ResourceApi**. Earlier S3 #143 uses the actual COM Registry and wrapper but **doesn't couple it with real Client Source Receipts + original Host Ledger + credit fence or new-epoch resource IDs**.

This focused native fixture compiles unchanged current-M `m102_registry.cpp`, `VerifiedDeviceRegistry`, `M105VerifiedBinding`, `Ledger<4>`, `Receipts<4>`, and `HostLoanFence` on Win64 MSVC and Linux GCC. Source-locks seven actual M Git blobs. It executes:

1. Old Host original **source ID `0xf0000001`** registers a native COM-like object via real S3 callback, actual Host-issued token and source confirmed original receipt; a real cookie Pin is borrowed.
2. Closing original Host LoanFence **blocks new borrows** and refuses finalizer until the original credit is returned. Source freezes immediately, invalidating old typed lookup.
3. After original credit returns, S3 native Pin still blocks actual Registry preflight and the combined nonmutating Host finalizer; old Ledger remains live. The old cookie is released **once**, repeated cookie release refused.
4. One legitimate one-way finalizer uses actual Host Ledger revocation (not manually minting resource receipts) and real **strict Registry `resetAfterRetirement`** to reach next epoch. No duplicate irreversible finalizer.
5. Old source `HostRevoked` quarantine + backend success clears old token authority before next Client Receipts starts.
6. A new trusted hypothetical source epoch reuses the **same x86 source ID, Host S3 slot and generation** but advances `deviceEpoch`; actual next Host Ledger+real Registry+Client Receipts register the new COM-like object. Old Host API and old Token cannot resolve or enter new Source receipts. Only next-epoch token returns new COM, and final retire preserves native ref counts.

**Trust limit:** This is a real current M source C++ execution against deterministic **synthetic COM, UID, original acknowledgment and local credit** callbacks. It is NOT physical original game PSCS FIFO, DXVK261 GPU execution, true second original `0xfffd` challenge/ACK, or post-Reset moving pixels. This test proves resource-identity segregation conditions **conditional on M authenticating the new epoch**; it never issues that authorization. Old/new session nonce is intentionally kept equal to stress epoch ABA harder than normal new random nonce. No game package or extra player trial.

Original v1.3.8 stable, M100 and DXVK261 unchanged. Do not weaken epoch/UID/LoanFence gates to increase Mode2 throughput. No per-Draw logging or synchronization added.

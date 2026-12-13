# S4 M105 latest original M imported backend Reset: exact OLD RED → ACTUAL M GREEN

Date 2026-12-13. This is a source-exact native regression, **not actual real game Reset or a resolved frozen display**.

## Scope and source identity

Old M exact commit `2f0628c190d7c20c6e89583e74509bc3a6e52d14`, original `m105_original_reset_source_barrier.h` Git blob `1668c60a21a09d925d2a482a80c51d08860447a1` — same original M x86 Writer has `completeAfterVerifiedAck()` reopen arbitrary native/typed before the backend Reset; established source-level RED by S4 native #49091488617.

Actual M upgraded source exact commit `d33714fce8c035338e846cb765552a574b043f40`, original `m105_original_reset_source_barrier.h` Git blob `8893ca21cbb8d78f171b9962464c3287aa741a70`: new explicit `BackendResetOnly`, `BackendResetPublished`, and `completeAfterVerifiedBackendReset`. This **M-produced actual integration differs from earlier S4 independent candidate**: it permits the specific original C53 Reset or ResetEx opcode/Device/UID through the *original Command constructor* after ACK, whereas S4's prior research candidate had a separate explicit begin API. Do not copy the older S4 candidate over M and lose current C53 source work.

## Concrete native regression

`tests/ipc-3.0/direct-span/s4_m105_actual_m_imported_ack_reset_green.cpp` compiles against latest imported M real source (not S4 local proposed code) and tests:
- Only correct matching original UID and Device for backend Reset / ResetEx after authenticated ACK.
- Reject arbitrary old Native command during `BackendResetOnly` and block typed M101/M105 publishing.
- Reject wrong Device/UID, missing original Writer mutex, absent Reset opcode identity.
- Prohibit second/reset replay after the first matching opcode and poison on contradiction.
- A failed authenticated real backend reply must poison, never reopen.
- A successful authenticated backend reply with exact UID cursor is the *synthetic* condition to reopen for legacy, **not proof an actual original game Reset/Host epoch happened**.

`.github/workflows/ipc-3-s4-m105-actual-m-reset-red-green.yml` source-locks both original M commits and the exact header Git blobs. Native Linux/GCC + Windows/MSVC run old genuine M RED and new genuine M GREEN in the same build; no fabricated model of the original C53 source. The prior S4 hypothetical header stays research-only and is NOT an import request.

## Remaining safety and visual gates

M original real Host 0xfffc should remain DEFAULT DENY until Host independently verifies real x86 Writer STOP + correct original FIFO frontier, all original UploadPool/COM/Reply loans retired, S3 persistent BorrowFence drained, and the old Host ledger removed. Current source-level hypothetical ACK=success is not game reset permission. M must still attest original game Reset/ResetEx real response UID/HRESULT and assure legitimate rearm or safe rollback/new epoch.

User's already supplied Mode0 main-menu evidence proves picture static, audio/interaction live, client Swap Present #1 → #2 gap ~9.74s **before** denied Reset; Host Present returning S_OK up to count600 did not prove displayed pixels advanced. New original Writer state fix cannot by itself explain that earlier stale image. No standalone S4 player retest, no Mode1/2, no FPS/P99 or M106. Stable v1.3.8 / M100 immutable.

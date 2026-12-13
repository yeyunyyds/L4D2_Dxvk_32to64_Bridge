# S3 M105 P0 — original Host STOP and pool-frontier precheck (NOT Reset authorization)

## 1. Current real project facts

**2026-12-13.** M [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76) has linked:
- Real C53 x86 original Writer four publication paths (normal Command, typed M101, direct M105, and `submitNativeScalar`) under its actual source mutex.
- Real original `0xfffc` Reset/ResetEx + same UID 72B request/reply, with Writer held after ACK until a genuine backend Reset reply.
- Real x64 original `MessageQueue::m105AllOriginalLoansReturnedAtResetHead()` scans current queue `0xfffc` head, reader refs/pins, actual shared UploadPool Lease states (0/3 allowed, 1/2 blocked), last-record frontier and original producer publication count.
- Real Host `HostLoanFence` closing admission to earlier `0xfffe` tickets; strict S3 `resetAfterRetirement` COM pin/pendingDrops drain and classified irreversible partial-detach poisoning.

**Not yet present:** a Host independently verifiable **same original shared-channel source publication STOP** (not the 72B client's self-assertion). M Host `authenticatedClientPublicationStopped=false` is still correct. An x86 locally sealed Writer and a stable x64 pool snapshot are individually insufficient if future publication can occur.

S2 independently owns the authoritative original x86 Writer STOP implementation. S3 owns only Host-side read-only admission checking and resources; neither changes `M100` ABI nor the original PSCS layout or UID.

## 2. New S3 code and test

Source:
- `experiments/ipc-3.0/direct-span/m102_m105_host_reset_frontier_precheck.h`
- `experiments/ipc-3.0/direct-span/m102_m105_host_reset_frontier_fixture.cpp`

Native workflow: [S3 original Host/COM + read-only frontier Win64/Linux](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49097792100). Source HEAD in this series `7d6b2557d262fc58a1865c440d4990e6c74e85d0`. Check terminal CI results before claiming pass.

`auditBothFrontiers(readHostHead,readMappedStop,scanActualOriginalPool)` reads an exact original Host head and future S2 shared STOP observation, checks scope + source UID/ordinal + last final `0xfffc` record, all **four** known publishers and reservation idle, compares producer published sequence with current reader block+1, scans actual Host original UploadPool/reader refs, then **re-reads both Host and source**. A new producer publication, a changed source generation, foreign device/epoch, wrong head, unfinished reader, busy pool, missing one of four publisher guards, failed second observation or UID exhaustion all fail closed. Original UID **0 is legal**, only `UINT32_MAX` exhausted is refused. Tests exercise all these cases and host publication changed DURING the pool scan while the fake stop record remains unchanged.

Result `ReadOnlyConsistent` is **NOT** `ResetAuthorized`. The two-stage snapshots are necessary *adversarial screening*, not independent authentication of the source STOP; a caller may not grant authority by merely setting `ObservationSource::ReadFromMappedOriginalChannel` on a request-supplied struct. All native observations in this fixture are MOCK structures, not an actual shared STOP feature. A genuine release/acquire source seal record still has to be integrated in the original mapped channel with generation and exact session ownership. The same real original Host reader must reread its local state; no second `waitForCommand` / peek / shadow FIFO and no cross-thread unsynchronized `m_refs/m_current` scan.

## 3. Host-only integration ownership

M/S2 must supply the producer-side monotonic STOP proof after every real writer can no longer mint further UIDs, allocate UploadPool credit or publish any old record. It must be tied to original authenticated session DeviceKey, x86 source device handle, original Reset UID/ordinal, exact next UID, original producer frontier and nonzero stop generation, and use a verifiable shared-memory release/acquire protocol. Merely echoing these fields in `0xfffc` or an out-of-band log makes the check circular and unsafe.

Once S2/M have done that, M can adapt the actual Host reader-local `0xfffc` state (without reading `m_current` elsewhere), original shared mapped STOP and existing `m105AllOriginalLoansReturnedAtResetHead` into S3's read-only predicate. **After** it succeeds, still separately require HostLoanFence closed and tickets drained, verified source tokens/Ledger epoch revoke (including live resource registration as handled in S2 ongoing #96), and S3 COM callbacks/Pin/final Release empty; only M owns original same UID ACK and real Reset/ResetEx.

If S3 predicate fails, return original same UID failure and keep old writer sealed; do not replay, fake an ACK or let the old DXVK V2 path resume. If a genuine Host irreversible S3 operation has already begun and fails, use the previously delivered classified `UnknownOrPartiallyCommitted` poisoning, not default busy/retry.

The independent question of pre-Reset ~9.7s Client Present discontinuity and genuine moving game display pixels stays assigned S1/S4. This S3 research code does not fix the frozen menu, measure FPS/P99, allow Mode0/Mode1/Mode2 retests, or authorize M106. Stable `v1.3.8` and M100 frozen.

## 4. Newly surfaced separate live-token blocker

S2 [PR #96](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/96) introduces a source-side freeze of still-active VB/IB/Texture token receipts. Even a correct original STOP alone does not make the current M Host `Ledger<4096>::quiescent()` true while registrations remain active. M/S3 need an independent exact-epoch Host-side ordered registration revocation, not a forced discard or a forged per-resource Retired UID reply. All in-flight Pins, original pool credits, and driver COM Release callbacks must still drain before S3 strict epoch advance. No positive Host revocation/ACK has been demonstrated in this S3 precheck module.

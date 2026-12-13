# S3 M105 P0 · original Host live VB/IB/Texture registration retirement

**2026-12-13 / S3 Draft PR #67 / source-only experimental, DEFAULT OFF.**

## Why this is a separate blocker

M [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76) already implements strict `Ledger<4096>::quiescent()`: it refuses any `Slot.active` or `Slot.poisoned`. This is safe, but if a real original game D3D Reset begins with still-valid old x86 VB/IB/Texture registrations, a future trustworthy STOP and drained UploadPool cannot make those live Host slots vanish. S3 `VerifiedDeviceRegistry::resetAfterRetirement` correctly refuses `liveSlots>0`.

S2 [Draft #96](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/96) now separately prototypes freezing live source receipt tokens while an original Reset proceeds; this DOES NOT release the additional x64 Host S3 COM AddRef owners. S3 supplies the complementary Host-only **ordered epoch registration revocation**. This is not the user's frozen display bug fix, a game Reset, or a claim about live resource distribution.

## Importable bounded Host patch

- `experiments/ipc-3.0/direct-span/m102_m105_host_live_epoch_revoke.inl` — insert *inside existing* M `Ledger<N>` public class, before `clearAfterDrain()` (the separate test staging script does exactly this). New member `revokeLiveForAuthenticatedReset`, with result `Denied | NoLiveResources | AllRetired | Indeterminate`.
- `scripts/s3_m105_stage_live_epoch_revoke.py` — refuses all mismatched pinned original M source blobs; overlays **test staging only**, never mutates actual M or game. Exact source lock: `m105_host_source_lifecycle_receipts.h` Git blob **`facc16bddeff9005ec1bc58eef85bf9a18cf71e2`**, from M source commit **`640c14d0ff10b4f483035691de957acbdd5a4121`**. Original M's public wire/queue/UID is unchanged.
- `experiments/ipc-3.0/direct-span/m102_m105_host_live_epoch_revoke_fixture.cpp` — compile the original **staged real M Host Ledger** with the real S3 `m102_registry.cpp` and fake COM strong refs. Three initially live VB/IB/Texture registered objects, real S3 pins, no-forged-UID retired all, then verify S3 strict epoch refuses while a Pin survives and succeeds once the Pin returns. Callback failure after earlier successful registrations are removed must mark Ledger faulted and refuse retry/detach. No synthetic source Retired receipt published; the original source reply counter stays at Create-only count.
- [Windows MSVC x64 / Linux GCC native CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49098020325) is the **new proof gate**. Check terminal job status and actual marker before treating the native tests as passed; this is NOT a game DLL.

**Important source identity:** original Host `Ledger<N>` makes resource IDs bounded **by local Host slots**, not x86 resource handle sizes; the patch iterates the ledger's own genuine `Slot` entries and passes their exact `ResourceToken` to the existing S3 `ResourceApi::onRetire`. It does not forge a new individual original UID or change the on-wire 64B lifetime receipt.

## Strict ordering and dangerous failures

The authority to invoke this method cannot be obtained from a 72B Reset request flag or a copied Source Stop observation. M must first own the original `0xfffc` last FIFO head, independently authenticate S2's **all-four-publisher STOP**, verify actual x86 receipt freeze, and prove *all* original UploadPool shared Lease/reader refs and Host `HostLoanFence` tickets drained. The current S3 [read-only two-frontier audit](IPC-3.0-S3-M105-HOST-STOP-FRONTIER-AUDIT.md) supplies only negative checks, NOT this authenticated source proof.

Only after all that may M invoke an ordered, once-only Host live-registration revoke. The method checks same DeviceKey and absence of poisoned tombstones before touching slots. It marks each active slot temporarily poisoned before calling the **existing** S3 VerifiedRegistry retire outside any extra lock; on success it marks that slot inactive and clears poison. This releases S3's extra COM strong owner, **not** a game-owned COM object. Any callback failure/exception (or prior poisoned tombstone) fails closed; if partial retirement occurred, M must use classified `UnknownOrPartiallyCommitted` and must NOT retry on the old epoch. No extra per-resource replies, UID, queue, async workers, or gameplay hotpath branches.

Even if the Host Ledger becomes quiescent, S3 `outstandingPins`, `pendingDrops`, active VerifiedDevice operations and final native COM Release callbacks remain independent strict Reset blockers. After authentic Host epoch-revoke and verified S3 old session detach, M still must send the physical same UID `0xfffc` ACK and run the genuine normal backend Reset/ResetEx while S2 keeps the original Writer sealed until an authenticated backend response; otherwise the client may not clear its source cache or resume old Native publications. No automatic MUP1/Mode2 activation.

**Caveats:** The temporary fixture uses simulated source STOP booleans and original UID/reply callbacks to exercise the Host resource ownership API; that is NOT real cross-process source authentication. The patch is not imported into M's actual branch. Real original Client→Host source STOP, real Host ACK, backend Reset, dynamic displayed frames and 9.7-second pre-Reset Present gap remain open. Stable v1.3.8, M100 ABI, M90/M99 and default-off state untouched.

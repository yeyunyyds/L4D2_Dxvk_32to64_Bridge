# S3 M105 P0: Genuine S3 DeviceLost with still-active original M Host Ledger

2026-12-13 PST / [S3 PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67). **Default OFF; SOURCE-STAGED ONLY**; no original game Reset permission, new wire, new Host owner, or stable change.

## Actual source-level bug and boundaries

The real original M `m105_host_source_lifecycle_receipts.h::Ledger` can still have active original VB/IB/Texture source registrations after `OriginalD3D9S3Device::verified_.deviceLost()` dropped its **additional Host S3 COM AddRefs**. `Ledger::revokeLiveForAuthenticatedReset` would then call `ResourceApi.onRetire`, but `VerifiedDeviceRegistry::retire` calls the genuine `Registry::unregisterExact` which correctly returns `Status::DeviceLost` for a previously lost old epoch. M's one-shot HostLoanFence sees `Indeterminate`, permanently Poisons the old Host session. Merely observing public `liveSlots=0`, `outstandingPins=0` **does not prove** those COM AddRefs are gone: a prior native Release can still be in progress (`pendingDrops`). Blindly removing Ledger records could either leak a Host COM owner or accept a copied source-level loss flag.

This is a real **possible** Reset blocker, not proof that the user's frozen menu ever entered this exact state. A game D3DERR_DEVICELOST without a call to the SAME real Host `VerifiedDeviceRegistry::deviceLost()` does NOT qualify for lost-registry reconciliation.

## Implemented, real S3 read-only ownership proof

- `m102::Registry::preflightLostHostEpochOwnershipDrained(expectedOldEpoch)`: ONE real Registry-state mutex observation of exact current old epoch, `lost=true`, `lossEvents>0`, `slots.empty()`, `liveSlots=0`, `outstandingPins=0`, `pendingDrops=0`, not Resetting/Closed. Normal empty but not lost Registry returns `Refusal`. Old live Pin or native Release callback returns `Busy`. No operation is performed on the x86 source or D3D9 game-owned refs.
- `VerifiedDeviceRegistry::preflightOriginalHostLostOwnershipDrained(actualOldIdentity)`: verifies exact full `sessionNonce, streamId, deviceEpoch, hostDeviceId`, wrapper not Closed/Resetting and no active Verified Register/Retire/Acquire operation, then calls the actual inner Registry proof. Caller must use **the same S3 VerifiedDeviceRegistry instance owned by the original Host session**, not an independently fabricated Registry with a matching key. Never derive ownership from source-supplied STOP/DeviceLost/offer flags.
- Strict `VerifiedDeviceRegistry::resetAfterRetirement` is STILL mandatory to advance the old device epoch and recheck all callback/Pin fences. These read-only checks do not grant ACK or Reset.

## Original M Ledger reconciliation (source-locked test import)

`m102_m105_lost_ledger_reconciliation.inl` stages an additive `Ledger::reconcileAlreadyLostHostRegistrationsForReset` into the **actual original M header** (Git blob `5df4c923e2d6b3e59ec518b7f3bd7a060cb29f6b`), not a forked duplicate. The method is allowed only after:
1. M confirms its real **same FIFO, four sealed Client publishers** and final original Host `0xfffc` owned UID/device/ordinal physical STOP/challenge/session/epoch; scan genuine original UploadPool, reader-local refs, `HostLoanFence` tickets and two-sided frontier.
2. M obtains the real installed `OriginalD3D9S3Device`'s exact `preflightOriginalHostLostOwnershipDrained(identity_)=Status::Ok` *with its own Host Owner/DeviceKey*, after old S3 COM callbacks return.
3. Original Host Ledger is not faulted/poisoned and all its still-active tokens have the exact old device epoch and valid slot/generation.

Once confirmed, the Host Ledger marks only its stale entries inactive **without a second `onRetire`** because that SAME verified Registry's `deviceLost()` already released all extra Host-owned COM AddRefs. It creates **zero synthetic Destroy UIDs or Retired replies**, does not call game COM `Release`, does not silently skip any poisoned original receipt. `lostEpochReconciled_` permanently rejects old `created/retired/current` in the original Ledger's `scope`, while preserving `ready/quiescent/clearAfterDrain` so the **same original M Host Owner** can invoke the existing strict Verified epoch reset, session ingress detach and one-shot HostLoanFence finalizer. New epoch installs only after genuine reset/detach/clear.

**M integration suggestion:** add the exact three S3 Registry/Verified methods to M source locks and expose one read-only `OriginalD3D9S3Device` method on the **actual installed S3 object**: `verified_.preflightOriginalHostLostOwnershipDrained(identity_)==Status::Ok` (plus `binding_.quiescent()`). In the *existing* `OriginalHostSession` and *existing classified HostLoanFence finalizer*, branch to `Ledger::reconcileAlreadyLostHostRegistrationsForReset` ONLY if that fact is true, authentic physical STOP/Pool proof holds, and no preexisting Host Ledger fault. Otherwise retain current normal `revokeLiveForAuthenticatedReset` path and its fail-closed partial mutation semantics. **Do not import a separate S3 runtime Owner/finalizer**. M controls exactly one source ACK and backend Reset; leave positive game gate OFF until the single true original Client32→Host64+DXVK261 full chain passes. Source-only boolean predicates in the S3 fixture are MOCKS, not the production STOP certificate.

## Native validation

[Win MSVC x64 + Linux GCC x64 **2/2 TERMINAL SUCCESS**, workflow #49198483135](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49198483135). Source-locking stage prints `S3_M105_ACTUAL_M_LEDGER_LOST_RECONCILIATION_STAGE_PASS original_m_blob_locked=1 ... production_modified=0 game_reset=0`. BOTH actual native logs include:

`S3_M105_ACTUAL_M_LOST_LEDGER_COM_RECONCILE_PASS real_verified_registry=1 original_m_ledger=1 live_vb_ib_texture=3 actual_loss_released_addrefs=3 no_synthetic_destroy_uid=1 stale_old_callbacks_denied=1 hidden_pending_release_busy=1 cpu_pin_busy=1 normal_lost_retire_would_poison=1 new_epoch_reinstall=1 physical_source_stop=0 game_reset=0`.

Fixture genuinely links original M Host Ledger with S3 `VerifiedDeviceRegistry`/`Registry` (real native COM-like AddRef/Release callbacks, not fake Registry state); reproduces live three resource refs, the ordinary lost-retire Poison, a blocked native COM Release callback and outstanding CPU Pin, mismatched DeviceKey, non-lost normal empty Registry, one-way Ledger cutoff and new device epoch successful re-registration. Synthetic COM objects and original FIFO STOP predicates remain **offline simulations**; Win tests here do NOT render L4D2 or assert official DXVK261/game recovery.

The first workflow #49198417243 failed the Python stage's string-occurrence check (counted an intentional safety comment alongside four runtime references), before compilation. Source-locked stage count corrected; CI #49198483135 compiled/runs cross-platform. No M tracked production files modified.

## Exact S3 code blobs (for selective M import only)

- `m102_registry.h`: `ad9081992b41dc5909591a0ae69104c361ae8df7`
- `m102_registry.cpp`: `edf06083b60183f1b9b0688c9831445410d1ff4e`
- `m102_verified_device.h`: `b9c22974e811d563519622e0a9fc8e7a8678145b`
- `m102_m105_lost_ledger_reconciliation.inl`: `63cc42631181267264498fd41d4a0ca2e83ffaa3`
- `scripts/s3_m105_stage_real_m_lost_ledger_reconciliation.py`: `f9490b487a836cd37afdd497f991656cdbbf136b`

The M base's first three files currently contain the earlier negative-only `pendingDrops` preflight; preserve it. No source changes in LDB stable v1.3.8, original M100 ABI, M90/M99 or existing game config. The pre-Reset ~9.7s Client Present gap / frozen visible pixels remain independent S1/S4 P0, and no Mode0/1/2 retest or FPS/P99/M106 is approved.

## 2026-12-14 S3 supplemental: atomic read-only preflight

The former VerifiedDeviceRegistry read-only preflight released its wrapper
mutex after checking activeOperations_, then independently locked its inner
Registry. A new Host COM verifier could begin inside that gap. The corrected
implementation holds the wrapper lock through the Registry's internal
loss/pin/native-Release preflight for both normal and already-lost cases.
No external callback is called while these two locks are held.

An added native two-thread test pauses a genuine registerVerified static
COM-verification callback before any Registry slot exists, calls real
deviceLost(), and verifies both read-only preflights return Busy despite
zero public live slots and zero CPU Pins. The old epoch can be proven
drained only after the callback completes and its failed registration has
returned. Verified source Git blob: `d076fdf105f0f2b10f2084b03d3eb25674a7f74d`.

**Not durable authorization:** Once either read-only call returns, M must
still prevent any new Host operations using the authentic original
Writer STOP/Host reader frontier and independently recheck the one-way
finalizer. The test's original STOP/Pool inputs remain synthetic; no game
Reset/ACK, player ZIP, official renderer or release status is implied.

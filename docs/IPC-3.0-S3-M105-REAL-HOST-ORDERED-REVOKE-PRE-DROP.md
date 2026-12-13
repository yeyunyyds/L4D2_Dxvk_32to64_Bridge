# S3 M105 P0 — real M original Host ordered epoch revoke and hidden COM pendingDrops

**2026-12-13 / S3 research PR #67 / M owns final game integration.** None of the code below authorizes the original game's 72B Reset ACK; original `m105ResetPositiveGateEnabled=false` and experiment default OFF remain unchanged.

## Progress already absorbed by M

M [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76) at [`a0c77cf`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/a0c77cf419439223abc9f558f76cb3465dc0975f) imported S3's live Host `Ledger::revokeLiveForAuthenticatedReset` and actually connected it to the original `OriginalHostCreateDeviceOwner::receiveOriginalResetDrain` classified `HostLoanFence` finalizer (but positive game Reset still OFF). That is the correct production integration point: **do NOT import a second S3 runtime coordinator or second Host session**.

S3's independent `m102_m105_host_ordered_epoch_revoke.h` is therefore a **reference proof contract**, not something M should install as a second path. Its fixture compiles source-locked **real imported M `m105_host_source_lifecycle_receipts.h` Git blob `5df4c923e2d6b3e59ec518b7f3bd7a060cb29f6b`**, from source commit `7cb6e1737d86b7d27a36f5eefdafb829960060c3`, plus S3's true original HostLoanFence and actual Registry code. [CI #49101983596 Win MSVC/Linux GCC 2/2 TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49101983596); both logs include `ordered_fence_live_revoke=1 recheck_stop_poison=1 no_duplicate_reset=1 original_client_stop_authenticated=0 game_reset=0`.

The reference fixture checks:
- No authenticated source-stop/preflight or outstanding Pin => **no Host revocation or new ticket fence yet**.
- Original V2 borrowed ticket still outstanding => **close future ticket admission**, wait for old credit return; only then begin any irreversible Host resource detach.
- Actual original M Ledger's 3 live VB/IB/Texture registrations are retired through S3 Registry without any forged individual Destroy UID/reply; no duplicate epoch detach or new “success” after completion.
- Source STOP observation changes between first preflight and after Host fence close => poison; no Host COM mutation.
- First COM Retire succeeds, second fails => original Host Ledger fault/Poison and **no later call**.
- Real S3 Registry epoch reset succeeds but the simulated separate Host ingress detach then refuses => terminal poison; no second epoch retirement.

All source-stop/head predicates in that fixture are controlled TEST substitutes; they do not prove the real x86/Host shared ProducerState witness or game Reset. M's current actual source is further ahead; use M code as production authority.

## NEW hidden COM pendingDrops preflight finding

The M real `OriginalD3D9S3Device::canBeginOriginalHostEpochRevocation` currently requires `binding_.quiescent()` and `verified_.registryCounters().outstandingPins==0`. That protects returned CPU Pins but **does not see the private `m102::Registry::State::pendingDrops`**, which stays positive while a prior native COM Release callback runs *outside* the Registry mutex. `liveSlots==0` and `outstandingPins==0` can both be true concurrently with that callback. Strict `resetAfterRetirement` would eventually refuse, but only **after** M's live Host registration revoke potentially changes the old epoch. That avoidable BUSY would force terminal poison because earlier mutations cannot be retried.

New additive S3 methods:
- `Registry::preflightHostEpochRevocation(expectedOldEpoch)`: locks the genuine registry state and rejects wrong epoch/Closed/DeviceLost/resetting/outstandingPins/**private pendingDrops** with NO mutation. It deliberately permits live slots to support an upcoming ordered revocation.
- `VerifiedDeviceRegistry::preflightOriginalHostRevocation(expectedOldDeviceKey)`: checks the exact Host identity, wrapper resetting/activeOperations and delegates to the lower genuine Registry preflight; never calls driver callbacks while locking either wrapper or Registry.

New real native blocking-Release fixture `m102_m105_host_pending_com_drop_preflight_fixture.cpp` holds the actual `unregisterExact`/verified `retire` native COM callback in flight on a thread, verifies PUBLIC `liveSlots==0/outstandingPins==0`, and demands the new preflight return **Busy**. After Release returns it must become Ok. Also covers wrong epoch/device and active Pin. [CI #49102164123](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49102164123) is the corresponding Win MSVC/Linux GCC gate; check terminal status before claiming it green. No m_pins shared Queue cross-thread scanning is involved.

### M exact integration recommendation (selective import only)

After S3 native tests pass, M can source-lock the updated three S3 files `m102_registry.h`, `m102_registry.cpp`, `m102_verified_device.h` and change its existing **read-only** `OriginalD3D9S3Device::canBeginOriginalHostEpochRevocation` to require `verified_.preflightOriginalHostRevocation(identity_) == ldb_m102::Status::Ok`, in addition to `binding_.quiescent()` and the already authenticated original Host `0xfffc` source STOP/Pool/LoanFence checks. Do not cherry-pick the S3 reference coordinator as a duplicate original Host Owner, do not set any Host Reset positive authorization boolean from this preflight, and do not bypass subsequent strict `resetAfterRetirement` (it is still the final atomic gate against pending COM callbacks/CPU pins and new DeviceLost).

This preflight is a *necessary negative-only optimization*, not a proof of GPU completion or moving display pixels. It does not solve the independently observed ~9.7s pre-Reset Client Present interval, unchanged visible game image, Source reset-ready receipt freeze coordination, same-UID ACK or real backend Reset/ResetEx. M100 ABI, stable v1.3.8 and default OFF untouched.

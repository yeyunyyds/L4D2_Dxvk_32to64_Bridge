# S3 M102: production M105 old-epoch drain must reject live registered Host COM objects

**2026-12-13 • Central S3 #23 → M #20 • minimal original Host integration fix • default OFF.** Original M100 v1 16-byte token / 304-byte golden, M90/M99/stable and original M105 Public UID-V2 wire unchanged.

## The specific integration regression (RED → GREEN)

M-owned `m105_original_s3_device_binding.h` currently exposes `OriginalD3D9S3Device::proveOldEpochDrained(nextEpoch)`. In the original source snapshot (M #76 exact commit **06ec1e927d07d63e4c3f863ed5ebcb0722852307**; original raw Win64 owner header SHA256 **EED2E23C35F706B7ED1749ED4E7FBB9DAEF49CCF87BE6816CF98C7C3AFE4E91C**) it checks `binding_.quiescent()`, then calls the **general** `VerifiedDeviceRegistry::reset(old,next)`. The general Reset is deliberately allowed to discard still-registered live slots after all Pins/COM drops finish, so a *standalone call* to `proveOldEpochDrained` can say true even while real VB/IB/Texture are still registered. This violates the natural 'old resources have already been retired' proof implied by the method name.

**Runtime reachability caveat:** M's current `detachRealS3OriginalSession` caller already checks `session.ledger().quiescent()` before `proveOldEpochDrained`. That makes this an exposed **defense-in-depth/API precondition hole**, not evidence that a correctly serialized current game detach has already discarded live resources. In real production there must still be no concurrent Host callbacks during detach. We should make the underlying proof intrinsically strict instead of relying only on the caller to remember this requirement.

- **Original integration RED:** [Windows MSVC x64 CI #49064106654, failed at the expected lifecycle assertion](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064106654). Its actual Windows D3D9 COM objects were registered, and M original `proveOldEpochDrained(3)` incorrectly succeeded before retire, triggering `M102_M105_REAL_HOST_OWNER_DRAIN_REBUILD_FAIL live registered COM owner blocks detach`. This failure is **not** an SDK linking failure: an earlier first CI #49064029596 was blocked by D3D9 IID linkage, and #49064106654 fixed those GUIDs before reaching the real assertion.
- **Minimal S3 API fix:** [`m102_verified_device.h`](../experiments/ipc-3.0/direct-span/m102_verified_device.h) implementation commit **7fe8401c437da1b17a88cce684b9a7a7fc76581b** adds `resetAfterRetirement(expectedOld,next)`, while preserving `reset(expectedOld,next)` for normal same-device Reset. The new strict method asserts there are **zero live registered Host slots under the wrapper's exclusive Reset gate**, then reuses the original underlying Registry Reset to drain outstanding CPU Pins, native COM `pendingDrops` and fresh device-lost events. It cannot race a new S3 registration because the wrapper has stopped admitting new `registerVerified/retire/acquire` before checking.
- **Exact one-line M-owned callsite patch to review/cherry-pick** in `m105_original_s3_device_binding.h` `OriginalD3D9S3Device::proveOldEpochDrained`:

~~~diff
-    if(verified_.reset(identity_,next)!=ldb_m102::Status::Ok)
+    if(verified_.resetAfterRetirement(identity_,next)!=ldb_m102::Status::Ok)
       return false;
~~~

Only this old-session proof switches to strict semantics. **Do not** globally replace normal device `VerifiedDeviceRegistry::reset`, which existing S1 genuine Reset fixtures legitimately use when registry still owns resources.

- **Staged candidate GREEN:** [Windows MSVC x64 CI #49064215561 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064215561), tested S3 SHA **64f87b2fdfef6056ff7e8a47826f45fe4f5a5ce7**, Windows Ready artifact **16655395949** `S3-M102-M105-ACTUAL-HOST-OWNER-DRAIN-REBUILD-WIN64`. Workflow checks the **unchanged actual M-owned owner file SHA256**, applies exactly the one-line change **only to the temporary CI staging copy**, and uses S3 latest native C++ registry, true system Windows D3D9 COM device and **three real VB/IB/Texture**. The M #76 branch remains unmodified. Direct M-owned class methods are exercised; this is not a second simulated S3 owner.

Actual Windows proof labels:

`M105_STAGED_ONE_LINE_STRICT_DRAIN_PATCH=1 ORIGINAL_M_OWNER_UNMODIFIED=1`

`M102_M105_ACTUAL_OWNER_OLD_EPOCH_DRAIN_PASS real_com=3 pin=1 reset_busy=1 quiescence=1 repeat_reset_reject=1`

`M102_M105_ACTUAL_OWNER_NEW_EPOCH_REBUILD_PASS real_device_same=1 old_uid_reject=1 new_generation=1`

`M102_M105_REAL_HOST_OWNER_DRAIN_REBUILD_FULL_PASS`

The fixture proves the old owner refuses Reset while any real VB/IB/Tex is registered; remains Busy after retire while a CPU VB Pin persists; accepts one strict reset after all objects and last Pin return; rejects double reset, cross-device HostKey and stale source UID; creates a new M-owned owner on the same real D3D9 device/next epoch and repeats successful register/pin/retire/reset. Native Windows D3D9, **not** the official DXVK261 DLL, not game Client CreateDevice, original PSCS FIFO/real Host session, nor a GPU fence.

## Independent cross-platform/ABI regression

After adding the strict method and **before** staged owner test completion, all existing S3 workflows on source commit **7fe8401c437da1b17a88cce684b9a7a7fc76581b** passed their full regression:
- [`#49064197095` original M102 persistent registry Win/Linux](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064197095)
- [`#49064197122` checked ResourceApi Win/Linux](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064197122)
- [`#49064197106` six reentrant verified teardown/late original 64-byte replies Win/Linux](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064197106)
- [`#49064197143` original M Host Ledger real Windows D3D9/64-byte source receipt](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064197143)
- [`#49064197072` original M105 vs checked S3 6 ABBA paired native CPU](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064197072)

These verify old ABI and general Reset behavior did **not regress**. M's original Host source owner still requires its one-line import change; the green staged fixture is **proof of a proposed patch**, not proof the original game branch has already adopted it.

## Windows D3D9 IID build root cause

The original live M Host experimental link failure `LNK2019 IID_IDirect3DTexture9 / IID_IDirect3DVertexBuffer9 / IID_IDirect3DIndexBuffer9` is **not solved simply by linking `d3d9.lib`**. The first S3 real M-owner CI included d3d9.lib and reproduced exactly those three linker errors. DirectX GUIDs need either `dxguid.lib` (when actually available from SDK) or a **single owning translation unit** that includes `<initguid.h>` before `<d3d9.h>`. S3 has created the directly-importable optional [`m102_d3d9_iid_owner_win.cpp`](../experiments/ipc-3.0/direct-span/m102_d3d9_iid_owner_win.cpp), and the subsequent Windows CI linked with that source **and d3d9.lib** successfully. This is one-TU only: do NOT include `<initguid.h>` in a shared public header or duplicate GUID definitions across Host modules. M may instead use `dxguid.lib` if available; use exactly one GUID definition strategy.

## M action / remaining gates

M #76 remains the only owner of production `server/meson.build`, original x86/Host Session CreateDevice negotiation, original UID/ordinal/reply authentication, full DXVK261 Public V2, GPU lifetime, original commands/exit and game performance. **Import S3 verified registry with `resetAfterRetirement` + the one-line owner callsite change**, ensure the Host build has one D3D9 IID definition source, then rebuild actual original Native+C53 x86/x64 and official DXVK261 module/pixel/Reset test with the resulting source hash. The proposed owner API is *not* an opt-in performance improvement: strict safety is the only claim. Keep experimental default OFF, no M106/game package authorization, no extra player tests.

## Subsequent strict-Reset concurrency gate (both platforms genuinely GREEN)

Added deterministic native test `testStrictRetiredOnlyConcurrent` in `m102_verified_session_teardown_fixture.cpp` (source commit **77782903d9b73f38fb9ae6a0b6eaa89faf893f06**). Actual [Windows MSVC x64 + Linux GCC CI #49064373935 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064373935), artifacts **16654759578** (Windows import module/EXE/results) and **16654749698** (Linux log). Both native runners printed this exact receipt:

`M102_VERIFIED_STRICT_RETIRED_ONLY_RESET_PASS live_slot_refusal=1 pending_com_refusal=1 in_flight_create_refusal=1 normal_reset_unchanged=1`

`M102_M105_VERIFIED_SESSION_TEARDOWN_REENTRY_FULL_PASS`

Detailed gate: a synthetic COM verifier is intentionally blocked with Create in progress while strict Reset must report Busy; after Create finishes but before Host Retire, liveSlots==1 and zero Pins still must report Busy; during Retire's native COM Release callback, liveSlots has reached zero but pendingDrops remains in flight and strict Reset must **still** report Busy; only after callback returns may strict Reset succeed. A separate original **ordinary renderer Reset** from an unpinned still-live COM resource must continue to succeed exactly as before, showing no unintended regression in S1 device Reset semantics. This is S3 native API concurrency proof, not a real driver callback trace, GPU fence or original game session.

## 2026-12-13: M105 checked cookie-map quiescence was early (native regression)

The strict underlying Registry Reset protects native COM drops, but the original M105 checked adapter had an additional **independent prematurely-true quiescence observation**: `m105VerifiedReleasePin` moved the unique_ptr<Pin> out of the cookie map under `pinMutex`, erased its entry and only afterward invoked Pin's native COM Release **outside the lock**. During that callback `M105VerifiedBinding::quiescent()` looked only at `inFlight.empty()` and could return **true**, although the underlying Registry still reported one outstanding CPU Pin and native COM Release had not finished. Thus the upper-level drain helper's report cannot be used alone.

The new [`m102_m105_verified_adapter.h`](../experiments/ipc-3.0/direct-span/m102_m105_verified_adapter.h) adds a private `releasingPins` counter: while extracting a unique_ptr from its cookie map, it increments this under the same mutex, clears the PinnedResource cookie, calls actual native COM Release outside the lock, and decrements `releasingPins` only after COM Release returns. `quiescent` now requires **both** `inFlight.empty()` **and** `releasingPins==0`. This preserves the original anti-ABA cookie map, double-release refusal, callback reentry and normal Draw Pin path.

The exact original M105 ResourceApi adapter and actual pinned original Host ABI are used in `m102_verified_session_teardown_fixture.cpp::testM105CookieDrainedButComStillReleasing`: a synthetic COM release callback is deliberately blocked. The fixture sees `binding.quiescent()==false` and underlying `outstandingPins==1` while the detached Pin is in driver callback; `VerifiedDeviceRegistry::resetAfterRetirement` also independently returns Busy. Once the callback returns, binding becomes quiescent and strict Reset advances the epoch. This specifically tests the interval **after cookie erase but before native COM completion**. Core source commit **a5b5d0172255b16ac146476a5a92254f38e116c9**; extended fixture commit **7c85141b9d5d3794c8644f578e6b9e12cff2feff**.

As always, native blocked callbacks are synthetic controls, not proof of an observed game driver deadlock, real GPU submit completion, PSCS handshake, or FPS improvement. This is a fail-closed session drain correctness repair, not a performance promotion. The ordinary original M105 adapter remains the performance reference, checked remains default OFF and needs adoption by M's actual Host build to become effective.

**CI terminal evidence (confirmed, not assumed):** [native Windows MSVC x64 + Linux GCC workflow #49065562071 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49065562071), source SHA **7c85141b9d5d3794c8644f578e6b9e12cff2feff**, Win64 source/EXE/log artifact **16655602658**, Linux log artifact **16655981302**. Both native runners printed:
`M102_M105_COOKIE_RELEASE_QUIESCENCE_BARRIER_PASS map_empty_during_last_release=1 detached_pin_still_busy=1 outstanding_pin=1 strict_reset_busy=1 final_com_return=1`
and `M102_M105_VERIFIED_SESSION_TEARDOWN_REENTRY_FULL_PASS`.

Same checked adapter SHA independently passes original M105 pinned ResourceApi Windows/Linux [CI #49065562145 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49065562145), ready artifact **16655757239**; source-current original-vs-checked ABBA Windows/Linux [CI #49065553164 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49065553164); direct original M-owned Host owner true Windows D3D9 teardown [CI #49065553179 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49065553179). The last original-owner workflow's proof remains a staging-only one-line owner callsite change and does not mean M #76 production branch has imported the strict reset.

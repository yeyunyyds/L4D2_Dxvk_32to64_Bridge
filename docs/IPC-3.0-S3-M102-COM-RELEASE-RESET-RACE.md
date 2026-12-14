# S3 M102 — CPU Pin / native COM Release / Reset linearization repair

**2026-12-13 · Phase 3 · experimental only, default OFF.** This is a real C++ lifecycle correctness change within S3's persistent resource registry, independent of M-owned original game PSCS patches or S1 official DXVK261 private/public operations. M100 16B ResourceToken/304B golden unchanged.

## Defect observed in source review

The earlier Registry::Pin::release() decremented State::counts.outstandingPins under mutex **before** dropping the potentially final native COM reference outside mutex. Another Host thread could see outstandingPins==0 and successfully Reset/reuse the next device epoch while the driver's COM Release callback for the previous resource was still executing.

The same time-of-check/time-of-release gap existed on unregisterExact(), generation replacement and deviceLost(): old COM object references were retired outside the mutex, but Reset previously had no visibility into an ongoing native release callback. Reset also previously advanced the epoch *before* finishing its own old resource COM Release callbacks, allowing a different thread to register new-epoch resources too early.

This was a **race identified in S3 code**, not a proven user/game crash signature. Reproduction is deterministic native synthetic blocking COM callback, **not** actual game GPU fence evidence.

## S3 source repair (m102_registry.cpp)

1. Pin::release() drops its shared native COM object pointer **before** decrementing State::outstandingPins or incrementing completed release counters. Thus the last native COM callback must have returned before Reset sees this Pin as released. Never runs driver's callback with Registry::State mutex held.
2. State::pendingDrops counts native release operations in unregister, replacement, deviceLost and shutdown. Reset returns Busy until all those outside-lock resource-release callbacks complete, even when no CPU Pins are held.
3. State::resetting closes the temporary interval between old epoch's detached map and the completion of all COM object releases. During this window Create/Register, Read/Acquire, Retire and competing Reset return Busy; there is **no new-epoch registration before prior old COM destruction returns**.
4. COM AddRef and fresh Object construction are now outside State mutex. Newly inserted unordered_map nodes are allocated **empty** via try_emplace, and only after successful allocation receive the live COM shared owner. Out-of-memory during insertion cannot unexpectedly destruct a live COM ref while holding the mutex. Original ordered caller must keep source object strongly alive until registerExact returns.
5. A new monotonic State::lossEvents distinguishes **old device-lost status**, which a later explicit Reset is allowed to clear, from a **new deviceLost concurrently racing in-progress Reset**, which must win. Reset returns DeviceLost in the latter case without re-enabling new resources. This preserves the original "device lost → drained Pin → Reset recovery" semantic, caught by the unchanged core lifetime fixture.

No external M100 ABI/type, new wire field, changed S1 M105 ResourceApi signature, original game DLL or stable release. State transition counters are internal to this x64 C++ registry.

## Deterministic native regression

The updated original M102 golden/native fixture now uses actual threads and a deliberately blocked callback emulating native COM object's final Release. It verifies (1) unregister release, (2) Pin final release, (3) generation replacement, (4) deviceLost cleanup, (5) Reset's own old COM cleanup and new-epoch publication barrier, and (6) a **second new device-loss event during Reset** that must win, followed by a separately authorized later recovery Reset.

The normal 304B real M100 v1 golden, stale/wrong kind/session/generation, 20K churn, concurrent rebind, onDestroy Pin lifetime, checked DeviceKey tests remain part of the **same** executable. Linux printed:

M102_NATIVE_RELEASE_RESET_BARRIER_PASS unregister=1 pin=1 replacement=1 lost=1 reset_transition=1 concurrent_new_loss=1 com_callbacks_outside_mutex=1

M102_GOLDEN_REAL_BINDING_AND_LIFETIME_PASS

### CI receipt scope

**Compiled core code source commit 32ebd19a1c76e71ea471bbd179c179e7e781980a**; [4 separate workflows completed SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054655406):
- [Native M102 Windows MSVC x64 + Linux GCC #49054655406 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054655406), tested 5 blocker cases and old core/golden.
- [Verified actual M105 ResourceApi Linux+Windows #49054655391 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054655391).
- [Original real Windows D3D9 COM resource → M original Host ledger / 64B source token ACK #49054655538 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054655538), original ACK authentication remains an explicit in-process simulation, not game.
- [True imported M105 original-vs-checked native ABBA x64 Windows+Linux #49054655378 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054655378), no standalone speed win claimed.

**Extended six-case source commit 1e46e60775eb6852e32a3b48fead12c919232d8a** adds concurrent new loss case and reuses the above compiled implementation; [Linux+Windows regression #49054717516](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49054717516). Linux is confirmed SUCCESS with the explicit six-case receipt. **Both Windows MSVC x64 and Linux GCC completed SUCCESS**, and each job printed exactly `M102_NATIVE_RELEASE_RESET_BARRIER_PASS unregister=1 pin=1 replacement=1 lost=1 reset_transition=1 concurrent_new_loss=1 com_callbacks_outside_mutex=1` followed by `M102_GOLDEN_REAL_BINDING_AND_LIFETIME_PASS`. On Windows these exact labels came from the actual native job #150891858982. No synthetic CI success extrapolation.

Caveat: the legacy CPU Pin is **not a GPU Vulkan fence**. A real official DXVK261 receiver must separately retain GPU-safe resources as dictated by its command submission rules. The additional Reset barriers may slightly change local callback costs and must not be treated as proven actual frame CPU/P99 improvement. M alone owns eventual production original PSCS Reset/barrier/endpoint installation. S1 may reuse the exact S3 implementation after native testing for actual real-DXVK cross-epoch pixel/UID tests.

## Practical M handoff

On true original Host create/replace/destroy, first maintain the original serialized resource/token authority. M should treat Reset Busy conservatively while COM ref callbacks or original borrowed CPU spans are pending, and must not publish new epoch or acknowledge tokens until old source lease credits, old CPU Pins, **and old COM final Release callbacks** have actually drained. If a newer deviceLoss arrives during Reset, do not silently clear that failure. Always retain original V2 UID/epoch/canonical identity validation and only permit source Typed lookup after authentic control reply. No new game kit/testing request, default OFF.

# S3 M105: verified DeviceLost old Host Ledger recovery — disposable original C53 integration

**Target:** [M #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76) research only; initial M source `e74ca99c`, successfully synchronized against the later M #164 / S1 #165 lineage via merge `badba57d`.

## Why the first implementation could not be merged

The S3 genuine Host DeviceLost/COM/lifecycle improvement originally changed seven canonical `experiments/ipc-3.0/direct-span` files, notably `m105_original_create_device_host.h`. **M's real original build actively checks SHA**:

- `prepare_m105_original_create_device_runtime.py` pins the original Host Owner Git blob `66ebc030f48f375610c2d2e33a403c40b9174b40`;
- `prepare_m105_original_s3_verified_host.py` pins real S3 `m102_registry.{h,cpp}`, `m102_verified_device.h`, and `m105_original_s3_device_binding.h`;
- `prepare_m105_original_host_v2_dispatch.py` pins real Host `m105_host_source_lifecycle_receipts.h`.

Changing those canonical sources breaks real M *before the C53 Host is even built*, regardless of prior standalone native Win/Linux success. M explicitly requested a **post-preparation** original Host integration stage with a genuine full Host64/Client32 build.

## Corrected source integration and provenance

PR #163 now leaves **all seven canonical source files byte-identical** to their M original Git blobs; no baseline M SHA lock, public M100, source UID or protocol is changed.

Use `scripts/s3_m105_stage_actual_original_host_lost_ledger_reconcile.py` **after**:

1. Original C53/PSCS native bridge, real S3 Registry/Host Ledger import and authentic original `0xfffd` owner CreateDevice;
2. M #159 true Host `0xfffc` + backend Reset/ResetEx + S1 new implicit Link shadow stage;
3. M #164 strict *read-only* next original `0xfffd` UID/offer preflight (`work/m105-m-original-host64-next-offer-readonly-preflight.json`).

The S3 script refuses missing or altered prior receipts. It source-pins six original real M Git blobs to exact pre-/post-images and applies non-fuzzy **byte-offset edits** only to corresponding files under `.deps/dxvk-remix/bridge/src/util/ipc_full/`. The one actual Host Owner finalizer edit must match a **unique** old retire expression in the *already M #159/#164 prepared* Owner, plus the complete exact previous Owner SHA receipt. It validates all seven new source outputs before any write, writes its own before/after SHA-256 receipt `work/s3-m105-actual-original-host-lost-ledger-disposable.json`, and leaves `src/server/main.cpp`, original source Client32, all original FIFO/command UID logic and stable installation untouched.

The reproducible source edit assets (new and code-reviewable, not copied full canonical files) are:
- `s3_m105_lost_registry_disposable_core_edits.json`
- `s3_m105_lost_registry_disposable_host_edits.json`
- `s3_m105_lost_registry_disposable_owner_edit.json`

For isolated native Linux/Windows regression, `--native-fixture work/s3-native-loss` stages the **same six source-exact edits** into a disposable test include directory, then compiles real `m102_registry.cpp`, `VerifiedDeviceRegistry`, original `Ledger`. This is a COM-like callback native test, not the game.

## What the fix actually addresses

A **real** old `VerifiedDeviceRegistry::deviceLost()` may have already destroyed all *additional Host S3 COM AddRefs*, while original Host `Ledger` still holds active VB/IB/Texture entries. An ordinary one-way `onRetire` returns `Status::DeviceLost` and would poison what could have been a safe old Reset. The new private proof demands the exact same installed Host S3 Registry **actually** be marked lost with a positive loss event, exact old epoch, no live Slots, CPU Pins, in-flight native COM `pendingDrops`, or active Verified operations. S3 binding must also have zero in-flight or actively releasing Cookie Pins. **A game-level D3DERR_DEVICELOST, untrusted client flag, or zero public counters does NOT authorize reconciliation.**

The actual Host only selects this path after the same original `0xfffc` FIFO head, authenticated Source STOP/Pool and one-way original `HostLoanFence` conditions. It clears stale verified Host Ledger bookkeeping without a second `onRetire`, fabricated Destroy UID/reply or game-owned COM Release. Nonlost old epochs retain the original normal strict retirement path; partial failure never replays.

A subtle defect in older S3 research was also corrected: after reconciliation, `Ledger::scope` must stay closed to old `created/retired/current`, **but** `Ledger::matches` must still authenticate the exact old Endpoint to permit final `canDetachAfterOriginalQueueDrained`. Native regression asserts `endpoint_matches_for_detach=1` and old mutations denied. Strict `resetAfterRetirement` and genuine Host Endpoint teardown remain mandatory.

## Verification and claims

- `.github/workflows/ipc3-s3-m105-actual-lost-ledger-host-detach.yml`: native source-lock/actual COM-Registry ledger, Windows x64 and Linux x64, prior true DeviceLost, delayed native Release, retained Pin, wrong key, nonlost control, second epoch and legit Host identity detach.
- `.github/workflows/ipc3-s3-m105-full-original-c53-poststage-lost-ledger.yml`: reuses the **actual accepted M #164 full original C53 stage** and inserts one source-attested S3 poststage step before compiling the original **x64 Host64 EXE and x86 Client32 DLL from that same C53 tree**. Verify Windows PE machine/SHA and no game activation. The completed CI run, not a hypothetical build, decides acceptance.

**Never claim:** true game x86 new original `0xfffd` ACK, new Host S3/official DXVK binding, actual Mode1/2 Draw, scene Present/DWM pixels, ResetEx positive game runtime, improved FPS/P99 or that actual L4D2 ever triggered the verified Host Registry's `deviceLost()`. This correction is **conditional loss recoverability** for M to review separately from the new epoch rearm. No new user ZIP or repeat Mode0 test; v1.3.8/M100 unchanged.

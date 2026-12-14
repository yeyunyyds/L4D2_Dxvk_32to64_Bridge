# S3 M105 P0 — Frozen display: resource stages / in-flight COM vs Present

**Dispatch:** [central #29 P0 / 7667988636](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7667988636) and [S3 #23 / 7667983572](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/23#issuecomment-7667983572). User confirmed **two game sessions with audio and interactive feedback alive but displayed image frozen**. Host and Client original CreateDevice handshake and first V2 block were accepted; no user-evidenced continuous Present or new pixels. M's latest [matched diagnostic package CI #49078658575 is 4/4 green](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49078658575), default mode0. **The freeze is NOT resolved by this S3 artifact.** No Mode0 real-game result available at the time of writing.

## Latest source audit, S3 scope

The current M original Host source already contains both prior S3 safety fixes: `m102_verified_device.h` implements `resetAfterRetirement` and the **real** M owner `OriginalD3D9S3Device::proveOldEpochDrained` calls it; `m102_m105_verified_adapter.h` carries `releasingPins` and refuses early `binding.quiescent`. Do **not** ask M to import these again. The original M Host resource Ledger's `created` / `retired` only call synchronous checked S3 register/retire and **nonblocking** original `Bridge_Response` publisher. No extra synchronous Client ACK is awaited on the Host ResourceApi path. This is a source-path observation, **not** a measured no-stall claim: D3D9 COM/driver calls can still block inside register/Pin/Release. The old original Host `m105ReadOriginalDirect` keeps its original PSCS loan until the synchronous receiver callback exits and `m105FinishOriginal` returns the lease; if a native callback stalls, the existing FIFO credit may remain in flight. CPU Pin release completion is separate from GPU/DXVK fence or displayed pixel changes.

Original Client `m105_original_client_resource_callsites.h::originalIndexedDraw` checks `drawMode==0` and returns `LegacyBeforePublish` without entering `m105SubmitOriginalTyped`; **Mode0 does NOT turn off the M105 Host S3 Create/Retire registration/receipt path**. Therefore a real Mode0 session can show successful S3 resource registration but **zero typed Draw resource Pins**, and it would be incorrect to demand a first V2 Accepted block. One-shot Mode1 can publish a single typed Draw attempt; a callback into S3 Pin/Release is only expected when the actual receiver reaches those resource-bearing records. M alone owns the authenticated true game Host offer, original UID, original Present and visible-frame evidence.

## Optional S3 P0 resource progress probe — source-only, no game hook

New [`m102_m105_p0_resource_progress.h`](../experiments/ipc-3.0/direct-span/m102_m105_p0_resource_progress.h) wraps the *exact existing M105 ResourceApi*, delegates original create/retire/resolve/release/UID callbacks unchanged and records per-stage **entered / returned / rejected** atomic counts. Counters are Host local; no new IPC, no duplicate resource registry, no token copy or user path, no mutex, wait, thread, sleep, allocation, device call, sampled timer or window output. These atomics incur work **only if M explicitly elects to install this probe**; this header does **not** instrument or change the actual game hotpath by itself.

Integration sketch **for M to review; NOT installed by S3**:

~~~cpp
// Own the probe until original Endpoint, Host resources and callbacks drain.
auto backed = s3.actualVerifiedApi();
ldb_m102_p0::ResourceProgressProbe progress(backed);
if (!progress.valid()) return false;
// In the original Host Session install path only, use progress.observed()
// IN PLACE of backed. Never create a second S3 Registry or source.
const auto observed = progress.observed();
// M must adapt its existing original installRealS3OriginalSession seam
// to pass observed at the authenticated single Endpoint activation.
// At existing Host Present 1/120/600 breadcrumbs only:
const auto p = progress.snapshot();
// Emit aggregated counts, not original source IDs or host local pointers.
~~~

**Lifetime:** in this sketch `progress` must be a **persistent Host-owned member** (or equivalent stable object), not a function-local that dies after session installation. The wrapper must be created only after the real S3 Host device and original Client/Host agreement are valid; original session attaches exactly once and must drain before probe destruction. Never redirect source x86 to this callback or cross a COM pointer over IPC.

### Interpretation with M's existing mode0 and Present sample points

- Mode0 / runtime: resource Create/Retire can increase `registrations*` and `retires*`; `pinsEntered==0` is expected for the shown original `originalIndexedDraw` Route. Neither zero Pins nor a ResourceApi callback returning proves new pixels, Native Draw, Host Present or FIFO completion.
- One-shot Mode1 / runtime: a real V2 resource resolution makes `pinsEntered>0`; `pinsRejected` records failed Pin attempts. If `releasesEntered > releasesReturned` **at a capture point**, a native release/driver callback may still be executing. Count stage mismatches must be interpreted as *possible in-flight work*, because the atomics are separate independently sampled counters.
- `registrationsEntered > registrationsReturned` or `retiresEntered > retiresReturned` flags an in-progress static COM/QI or retirement call; it is not automatically a deadlock. Missing Present and sparse 1/120/600 samples cannot establish a continuous wait duration.
- Use existing **Client Present ENTER/RETURN**, **Host SWAPCHAIN/DEVICE Present ENTER/RETURN**, original FIFO ownership/loan evidence from S2, and S4 displayed pixel observations to localize first divergence. If both Client and Host Present return through 120/600 but the image stays static, resource ref counts alone do not explain the display condition.
- **Exit:** keep final shutdown/cleanup resources, old epoch pending callbacks and exit warnings separate. Legacy Host eviction-map entries and module-processing warnings at intentional Terminate do not by themselves prove the *runtime* frozen display.
- **Safety:** no automatic hang detection, mode switches, forced Reset, queue polling, gameplay package installation, or performance ranking on a counter snapshot. A probe sample is not an atomic cross-field snapshot, true FPS/P99 or a DXVK GPU fence.

## Native CI proof, precise limitations

S3 real original M105 ResourceApi wrapper tests are pinned to **M #76 source commit `33c2215d597751e0e1f9fe683e44c944daead240`**, and original M100 + M105 Host seam hashes are checked in CI. [Win MSVC x64 + Linux GCC CI **#49080864870 SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49080864870), S3 CI source commit **`b44750e5105f1e5575bea0669856ca19aa6d6f40`**. Windows artifact **16661184524** (Win native source/EXE/log), Linux artifact **16662660544**. Both runners print:

`M102_M105_P0_RESOURCE_PROBE_PASS mode0_resource_create_retire=1 mode0_v2_pins=0 one_shot_v2_pin=1 unfinished_com_release_visible=1 no_probe_mutex=1`

`M102_M105_VERIFIED_SESSION_TEARDOWN_REENTRY_FULL_PASS`

The test calls M's real checked ResourceApi backed by the actual S3 C++ registry; it models an initial resource registration+retirement with **zero** V2 Pin, and a separate one-Pin V2-like resource access. A synthetic native COM callback is intentionally held while the probe sees Release entered but not returned, the checked binding `quiescent` remains false and strict Reset refuses; after the callback releases, both become quiescent. **It does not run the original x86 game, ordinary Native Draw/Present, actual DXVK261 renderer, original FIFO lease, or demonstrate a real-mode0 game fix.** The issue's 2/2 freeze remains P0.

S3 recommendation to M: do not expand resource refactoring or request additional user testing. First inspect M's already-planned single Mode0 original Client/Host log, determine whether the original Client reaches Present, Host Present enters/returns, and whether Display changes. Import the optional probe only if Present provenance implies a resource/COM wait or if a single combined package truly needs stage counters. Freeze is not a performance promotion; default-off experiment, M100/M90/M99/stable v1.3.8 unchanged and M106 blocked.

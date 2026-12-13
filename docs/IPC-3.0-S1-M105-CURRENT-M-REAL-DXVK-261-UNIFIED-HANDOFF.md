# S1 M105 current M-owned Host + latest S3 strict COM / cookie / real DXVK261 acceptance

**Scope:** isolated [Draft PR #86](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/86), based on **M #76 current** `research/ipc3-m105-s2-mapper-compat-handoff` rather than frozen S1 #80/#83/#84. None of the original M x86 Client, x64 Host, game source hook, S3 implementation, M100 shared memory ABI, runtime default or IPC mode are modified in this PR; only the pre-existing M S1 native fixture and a new CI recipe change.

## Why this combination matters

S1 [PR #80 CI #49061946937 GREEN](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49061946937) confirmed actual module/vtable/public UID-v2 full framebuffer and same Device Reset with M lower S3 COM `pendingDrops` fix, but older checked wrapper. S1 [#83 CI #49064841560 GREEN](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064841560) confirmed later checked wrapper `activeOperations_` compatibility (initial CI #49064047771 had intermittent **pre-S3** full-frame mismatch; second build green with strict equality unchanged). S1 [#84 CI #49064923535 GREEN](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064923535) confirmed latest `resetAfterRetirement` behavior including **real Win64 official DXVK261 D3D9 VB/IB/Texture** via original M Owner, but used an *older* original M control-fence Host API and *older* M105 checked cookie adapter.

M #76 has now assembled the strict S3 fixes **with its current authenticated control fence and checked cookie COM final-release quiescence**; correctness of prior isolated source combinations does not automatically prove this exact version.

The current M-owned source lock `scripts/s1_m105_host261_source_lock.py` **is already included in M source** and verifies immutable upstream 2.6.1 and M100, plus exact content-Git blobs:

| Source | Pinned current M blob |
|---|---|
| `m102_registry.cpp` | `8c6e72cf990e777768e2060178774aee404d41a6` |
| `m102_verified_device.h` | `0a3cd5bba9345eaf7d17ccc186f784ff6ac468de` |
| `m102_m105_verified_adapter.h` | `6191aac946b32e1373ab39f7301ebf0620ed5146` |
| `m105_original_s3_device_binding.h` | `e1256e5b989823d93ca780b53686f8fc03d8c22f` |
| `m105_host_dxvk_v2_adapter.h` | `3035410ffc7bc9eb1a3af585f354fe21c44cbc37` |
| `m105_dxvk_uid_v2.h` | `8850152d9d58937ee188d0da14c9ab0c0a8483bf` |

Additional pinned M source `m102_registry.h` / `m102_d3d9_attestation.h` preserve original Host native COM types. Invariants explicitly inspect native `pendingDrops`/epoch/deviceLost gate, strict `resetAfterRetirement` owner call, and cookie `releasingPins==0` before reporting quiescence. **Do not** silently run this branch against a later M code change without updating the pins and retesting.

## Actual official DXVK261 / MSVC / Vulkan tests

Test file `tests/ipc-3.0/direct-span/s1_m105_host261_module_pixel_reset.cpp`, updated from S1 #84 exact tested graphics fixture, adds **to M's current source**:

1. Load an actual built official261 `d3d9.dll`, validate exact path, native `Direct3DCreate9` and public `LdbDxvkM105QueryDirectSpanReceiverV2` function-address module identity; actual COM D3D9 device vtable must belong to the same HMODULE; unrelated kernel32 module must fail, also after a genuine **same D3D9 Device** Reset.
2. Exact original x86 M101 304-byte M100 producer → Host source UID-v2 receiver and real DXVK Draw comparison to ordinary D3D9 on full 128×128 pixels. Genuine VB/IB/non-null Texture2D with true VS/PS float constants; invalid/tampered UID, stale generation and epoch cannot mutate GPU state. **No approximate pixel threshold**. Diagnostic on a mismatch reports first pixel, colored counts and float constants before failing.
3. Same actual DXVK COM Device9, instantiate **M original** `OriginalD3D9S3Device` with fixture-only unarmed original ordered witness: register 3 native COM resources using **M's real checked ResourceApi**, then prove `proveOldEpochDrained(nextEpoch)` must REFUSE while old slots are still registered but no CPU Pins; retire resources with an outstanding real VB Pin and refuse again; release last native Pin then strict Reset must SUCCEED; reject second detach. Explicit check `liveSlots==0` and `pins==releases`. **This native fixture does not authenticate original game source UID/ACK.**
4. Preserve strict 24 paired original-vs-checked S3 texture-stable and genuine alternating-nonnull-texture original public UID-v2 receiver full-frame raster, balanced COM Pins, static COM attestation, real same-device Reset epoch2→3 and VB generation4→5. Entire inherited original Host/UploadPool source lease/UID, v3/v4/v5/StateBlock/Shader/Texture/C62/M79 gates still mandatory.

New workflow [`ipc-3-s1-m105-current-m-host-real.yml`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-s1-m105-current-m-host261-unified-real/.github/workflows/ipc-3-s1-m105-current-m-host-real.yml) runs on Windows Server 2022 using pinned exact official261 upstream DXVK and Lavapipe software Vulkan. Records real built DXVK `d3d9.dll` SHA256 manifest and exact source Git blobs for comparison with M actual combined candidate. [CI #49073631480](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49073631480) **initially in progress**; independent S1 #80/#83/#84 full green receipts cannot be substituted if this latest M combined CI fails.

## Handoff to M: one candidate, no more user game packages

Once this **same-source** Windows native CI is fully green, M owns the final distinct proofs:

- Original x86 Client actual CreateDevice with its real DeviceHandle and source Writer/Reply loans, x64 Host actual D3D9 module path and SHA, separate Host DeviceKey; authentication of original 80B Accept/64B lifecycle replies and independent next UID/ordinal from original PSCS Writer mutex. Never derive host NEXT by `offerUid+1` or infer game activation from S1 test.
- Exact module selected and actual Device9 COM vtable on the game-loaded Host process should equal the source-locked candidate DLL; game-shared `d3d9.dll` may be a different build than S1 CI and must not be assumed identical.
- Only after genuine original control fence/Host session agreement/verified old lifecycle callback drain, arm the Client once; verify real old FIFO and real Host Public UID-v2 receiver actually consume the game-produced Draw and Setter block, then actual game full frame and repeated frame/Reset/exit. Capture Host PID, file SHA, CPU time and Present P99 in unified M/S4 evidence, separated into high-pressure and empty-scene scenarios.
- M's original build must independently link SDK D3D9 IID correctly and run x86/Host64 C53/Native source; CI-only synthetic COM callback or lavapipe graphics does not prove that the gameplay package loads.

**STOP:** no M100/M90/M99/v1.3.8 code changes in this branch. No M106 authorization, no separate gameplay test pack, private M103 fastpath remains default OFF, checked S3 native local submit cost remains performance **NO-GO**, even if it is validated for identity/lifetime correctness.

# S1 M105 — actual official261 native original Host strict retired-only COM drain

**Draft [PR #84](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/84)** on top of [PR #83](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/83) — research-only and default OFF. Original M #76 Host/CreateDevice Client handshake is not modified or claimed to run in this native fixture.

## Dispatch and reason

S3 [PR #67](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/67) found an actual original M Host teardown proof gap with real Windows D3D9 VB/IB/Texture objects: the generic `VerifiedDeviceRegistry::reset` accepts a valid next epoch and will retire live-but-unpinned old COM slots, although *old-session detach* must reject until every resource has been explicitly retired. S3 staged an actual M owner RED [#49064106654](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064106654), then real COM Owner patch GREEN [#49064215561](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064215561), and strict Win64/Linux concurrency fixtures [#49064373935 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064373935).

The latest S3 `m102_verified_device.h` **git blob `0a3cd5bba9345eaf7d17ccc186f784ff6ac468de`** adds a second API `resetAfterRetirement(old,next)`, which requires `liveSlots==0` atomically in the same exclusive wrapper reset window in addition to no in-flight native operations/COM callbacks or pending Pin Release. The older generic `reset(old,next)` remains correct for a renderer-owned reset that intentionally cleans up unpinned live resources.

## Exactly M's one-line callsite fix

This S1 PR's local original Host code (still on the earlier M handshake base) changes only:

```diff
- if(verified_.reset(identity_,next)!=ldb_m102::Status::Ok)
+ if(verified_.resetAfterRetirement(identity_,next)!=ldb_m102::Status::Ok)
```

The source-lock explicitly pins this exact file blob `557856c3235a23823dc281fed5a6deba282e76bb` and latest verified registry `0a3cd5bb`. This is a *research* one-line patch to be recreated on **M's newest** Host owner file (which separately added `observedCompletedOriginalControlFence` and has a different blob) by M alone. It does **not** cherry-pick older M handshake code into M's current branch.

## Required real graphics/COM gates

[`s1_m105_host261_module_pixel_reset.cpp`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-s1-m105-host261-strict-owner-drain/tests/ipc-3.0/direct-span/s1_m105_host261_module_pixel_reset.cpp) now calls **the actual M `OriginalD3D9S3Device` owner** over the SAME official DXVK261 DLL/COM `IDirect3DDevice9`, registers 3 genuine real x64 VertexBuffer/IndexBuffer/Texture2D via `actualVerifiedApi()`, and uses a **fixture-only unarmed witness** solely to expose the Host S3 resource registration API (this is NOT authenticated game source UID proof).

Required ordered assertions:
1. All three slots still registered and no Pin: **old session `proveOldEpochDrained(3)` MUST reject**; this catches the exact S3 real D3D9 Owner RED.
2. Acquire actual VB opaque cookie and native COM ref, retire all three slots, leaving `liveSlots==0/outstandingPins==1`: **must still reject** while COM reference is pinned.
3. Release the actual S3-owned VB Pin/COM ref, require `proveOldEpochDrained(3)` SUCCESS and `quiescent`, then second attempt to epoch4 must be refused; `pins==releases` and no live slots.
4. Still run original public UID-V2 full 128×128 framebuffer, 24 old-vs-checked true texture AB/BA pairs, same-D3D9-device genuine Reset 2→3, VB generation4→5/old epoch fail-closed, true VS/PS float state, and all original x86 M101/Host DXVK261, C62/M79/StateBlock legacy probes. The `resetAfterRetirement` method is for old-session Host **detach**, not a replacement for the renderer's normal `reset`.

**CI** [official261 Windows x64 MSVC/Vulkan #49064923535](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064923535): started, **not yet terminal success** as of initial commit. Parent newer-S3 wrapper [#49064047771](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064047771) failed **at pre-S3 public-v2 vs scalar exact pixels**, *before* checked S3 new path, and is not proof of new S3 failure; parent [instrumented exact first pixel-difference rerun #49064841560](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064841560) in progress. The child inherits the unchanged fail-closed pixel gate; **no pixel tolerance, suppression, or success without complete native tests**.

This test is **neither actual game activation nor real-game vtable/first-frame/P99 evidence**. M #76 owns x86 handle vs x64 DeviceKey and authenticated original FIFO NEXT UID/ordinal/old control fences/Client arm, actual Host loaded DLL SHA and real game frame, Reset/exit and M106 decision. M100/M90/M99/v1.3.8 and official original source remain unchanged.


## Final genuine DXVK261 strict original Host owner verdict

[Windows MSVC x64 actual official261 + Vulkan CI #49064923535 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49064923535), original job #150924872733. The **real M original `OriginalD3D9S3Device` and its Host ResourceApi**, running against native official261 `IDirect3DDevice9` with real VB/IB/non-null Texture2D, emitted:

```
S1_M105_HOST261_STRICT_OWNER_LIVE_SLOT_RETIRED_PIN_DRAIN_PASS real_dxvk_d3d9_com=1 vb_ib_texture=3 live_slot_refusal=1 retired_pin_refusal=1 no_double_detach=1 same_module=1 no_game_arm=1
S1_M105_HOST261_ORIGINAL_S3_RACE_SOURCE_FULL_PIXEL_RESET_PASS same_module=1 public_uid_v2=1 vtable_owner=1 original_and_checked=1 true_d3d9_reset=1 epoch=3 generation=5 fullframe_equal=1 float_constants_equal=1 stale_no_effect=1
S1_M103_S3_PUBLIC_V2_SAME_DEVICE_RESET_REPLACE_PASS epoch=3 vb_generation=5 real_pixels=1 original_pins=5392 verified_pins=5390 verified_registration_checks=10 busy_reset_refusal=1 old_epoch_no_pin=1 stale_generation_no_state=1
S1_REAL_DXVK_V5_SHADER_AND_TEXTURE_DRAW_GREEN
```

Strict owner semantics proven in a native fixture on the *same* actual Win64 Device9: registered 3 real resources without Pin→old detach rejects; retire all while one real VB Pin remains→still rejects; final Pin release/COM return→epoch2→3 transition succeeds; second detach rejects. Ordinary renderer `reset` is intentionally still used by the existing synthetic Renderer lifecycle gate. All old M105 Host/UploadPool/C62/M79 source tests remain green.

Paired checked S3 local submit wall per 128 Draw: stable original **226.800 μs** vs checked **290.200 μs**, paired checked saving **-30.459% (0/6)**; true texture churn original **220.450 μs** vs checked **288.450 μs**, **-33.884% (0/6)**; **not** demonstrated performance gain, no game FPS/P99 inference.

**Important version boundary:** The #84 test source is still an earlier M Host control-fence signature and checked cookie adapter. M's latest production experimental branch had already imported `releasingPins` and the new `observedCompletedOriginalControlFence` Host signature, as well as strict owner. [S1 Draft PR #86](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/86) runs this same source-complete native strict proof directly against **M's current source**, instead of treating old SHA green as equivalent. #84 itself **does not prove actual game CreateDevice or game first frame**.

# S1 M105 P0 — no-GPU-readback D3D9 Presenter target identity, prior to Reset

**Scope:** [Draft PR #90](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/90), research-only on top of [S1 #89](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/89). Does **not** install a new game hook, default enable, protocol field, queue, shader path, Reset bypass or new player test.

## Why this is the current P0

[Latest central Mode0 field case](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7668534060) documents an actual original x86 Client SwapChain Present interval ~9.7s BEFORE the same Client's subsequent **Reset denied/DEVICELOST**; other Host Device/SwapChain Presents returned S_OK and the player visually saw a frozen main menu while audio/input continued. This is a proven terminal Reset rejection (M owns the safe same-FIFO 0xfffc reset negotiation) **plus an independently unresolved pre-Reset presentation gap**. The 9.7 sec gap is a timestamp separation of *sampled* true original Client Present calls; it alone does not prove the renderer deadlocked continuously during the entire interval. The old two-user-run samples did not observe source render-target dimensions, actual Host HWND, final blit, independently displayed pixel changes, or game GPU backpressure.

[S1 #88 Windows official261/Vulkan CI #49080851559 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49080851559) proved nine consecutive native moving D3D9 implicit swapchain frames with one unique typed block and six subsequent real legacy Draw, alternating actual Device9 vs SwapChain9 Presents. [S1 #89 official261 no-rebind CI #49082805412 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49082805412) closed the fully-rebound-state loophole: first legacy Draw after one original V2 uses **zero state setters**, then five use only SetTexture, exact native framebuffer parity, nine Presents. **These DO NOT explain Mode0**, which doesn't submit typed V2.

## Native original Host surface / window audit

A new *read-only, fixed-number-of-COM-metadata-calls* Host-local module [`m105_p0_present_surface_probe.h`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-s1-m105-p0-present-target-attestation/experiments/ipc-3.0/direct-span/m105_p0_present_surface_probe.h) contains:

```cpp
ldb_m105_p0_surface::Snapshot sample =
  ldb_m105_p0_surface::inspect(actualDevice, optionalActualSwapChain,
                               originalPresentDestinationOverride);
```

API checks **on the caller's already-owned Host Present thread**: `IDirect3DDevice9::GetCreationParameters`, `GetSwapChain(0)` when needed, `GetRenderTarget(0)`, `IDirect3DSwapChain9::GetDevice/GetPresentParameters/GetBackBuffer(0)`, `IDirect3DSurface9::GetDesc`, and actual Win32 HWND `IsWindow`, `IsWindowVisible`, `GetClientRect`, `MonitorFromWindow` and `GetWindowThreadProcessId`.

The struct reports whether the swapchain actually belongs to that exact Device9, which **source RT0** is bound, whether RT0 is the **implicit presented backbuffer** or some different offscreen target, original present-parameter/creation focus HWND resolution, destination window liveness/nonzero client area/visibility/same process, surface dimensions and HRESULTs. All COM pointers are returned with Release. It **never** invokes a GPU readback, GPU fence/Query, Present, Reset, map, new memory pool, IPC, lock or thread. No logging in the module; M retains full control over sparse sampled logging only.

**Measurement risk:** D3D9 metadata getter/AddRef/Release implementations may internally take driver locks or wait. This module does not explicitly submit or wait for GPU work, but **cannot guarantee constant wall time or nonblocking COM callbacks**. Never run it on every Present, never enable on a user-facing stable build; if a sampled call delays/stalls, retain the last Host ENTER breadcrumb and treat the probe itself as a possible perturbation. For low-interference initial field triage, the existing Client/Host ENTER/RETURN and actual window movement evidence should come first.

**Important diagnostic meaning:** a return of Present S_OK, a live HWND, a valid swapchain and even `rtIsPresentBackbuffer=true` do **not** prove DWM/desktop displayed a different picture or that the game submission rate advanced. If RT0 differs from the presented backbuffer, this may simply mean normal offscreen rendering before the final Resolve/StretchRect/Blit; it is **not an automatic bug or a reason to bypass the engine**. `presentWindowOwnProcess=false` may be normal when the destination belongs to the original 32-bit Client process. Relative HWND/format/width data are not authoritative until captured in the real original Host64 Present context.

### Native proof, not player package

[S1 CI #49087735013](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49087735013) builds official DXVK 2.6.1 on Win64, uses actual D3D9 `d3d9.dll` + software Vulkan and existing true M100 x86 public UID-V2, S3 original Host COM, complete same-Device9 Reset, C62/M79. **Native result was pending when the workflow was created; never claim it passed until terminal.**

The native fixture already has two concrete surfaces: a real offscreen RenderTarget for *static* successful Public-V2 pixels and the implicit SwapChain BackBuffer used by the real 9-frame Present loop. It now demands `inspect` correctly distinguishes **offscreen RT0 != implicit BackBuffer** from **correct final SwapChain RT0 == BackBuffer**, finds the real native Win32 destination window/client area and checks the identity after the one original V2 and continuing legacy frames. New marker:

```text
S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS same_d3d9_device=1 swap_chain=1 offscreen_rt_detected=1 restored_implicit_backbuffer=1 live_dest_hwnd=1 client_area_nonzero=1 backbuffer_width=128 backbuffer_height=128 no_extra_present=1 no_gpu_readback=1 displayed_pixels_proven=0 game_process=0
```

The Python native receipt reviewer additionally enforces exact one-line marker, 128×128 dimensions, no fake HWND/no GPU readback and no game-display claim, together with all previous frame hashes, zero-state first old Draw, original Host S3 epoch Reset and shader C62/M79 regressions. Unit negative cases remove/alter target HWND, width, offscreen status, and unsafe readback claims.

### Suggested M integration point — **not attached here**

Only if M chooses to add **one** read-only sample to its existing original Host backend `M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN|DEVICE count=1/2/3/16/60/120/600` sampling, use *that exact current* Host presentation caller: Device path supply the real Host Device9; SwapChain path supply the actual current SwapChain9 and acquire its real Device9 using `GetDevice`, then call `inspect` with the original `hwnd` override argument if present. Log just booleans, dimensions, HRESULTs with the **existing** sampled `Logger::info`, never HWND pointers or personal paths. Sample **before** existing `l4d2_api_wait::backend` Present; do not change this wait wrapper or its call order. M must pin staged source SHA and compile its real original Client32/Host64 separately, rather than importing S1's test EXE or an out-of-date staging script.

Actual consumer policy remains **Mode0 frozen old build is not safe to rerun**; M/S2/S3 are designing same-original-FIFO Reset stop/drain/ACK. This probe has no effect on the proven Reset block and does not substitute for the user's screen movement, actual game present chronology or post-Reset rearm. Pause Mode1/2, performance P99/FPS and M106 until safe reset and dynamic displayed-image evidence are demonstrated. Stable v1.3.8, M100 wire, M90/M99 and default OFF untouched.


## Real terminal official DXVK261 native result (base target-only variant)

[CI #49087735013 **TERMINAL SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49087735013), original Windows MSVC x64 native job **150997038814** and stored artifact **16665805699** (name `S1-M105-P0-NATIVE-RT0-SWAPCHAIN-HWND-TARGET-IDENTITY-ONLY`). Test executable built and loaded actual pinned official DXVK2.6.1 `d3d9.dll` under software Vulkan. Same source-locked M100 x86 golden/Host original UID receiver/M102+M105 S3.

Actual complete raw log excerpt:

```text
S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS same_d3d9_device=1 swap_chain=1 offscreen_rt_detected=1 restored_implicit_backbuffer=1 live_dest_hwnd=1 client_area_nonzero=1 backbuffer_width=128 backbuffer_height=128 no_extra_present=1 no_gpu_readback=1 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_V2_TO_LEGACY_NO_REBIND_PASS frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 first_legacy_zero_setters=1 later_legacy_texture_only=5 same_d3d9_device=1 device_present_return=1 swapchain_present_return=1 observed_unchanged_frame3=1 observed_alternating_after4=1 displayed_pixels_proven=0 game_process=0
S1_M105_HOST261_STRICT_OWNER_LIVE_SLOT_RETIRED_PIN_DRAIN_PASS real_dxvk_d3d9_com=1 vb_ib_texture=3 live_slot_refusal=1 retired_pin_refusal=1 no_double_detach=1 same_module=1 no_game_arm=1
S1_M105_HOST261_ORIGINAL_S3_RACE_SOURCE_FULL_PIXEL_RESET_PASS same_module=1 public_uid_v2=1 vtable_owner=1 original_and_checked=1 true_d3d9_reset=1 epoch=3 generation=5 fullframe_equal=1 float_constants_equal=1 stale_no_effect=1
S1_M105_P0_PRESENT_NATIVE_EVIDENCE_REVIEW_PASS native_presents=9 one_v2=1 zero_setter_old=1 texture_only_old=5 display_proven=0
S1_REAL_DXVK_V5_SHADER_AND_TEXTURE_DRAW_GREEN
```

This is a tested original-Host **noninstalled** interface, not a game Reset/Present integration. The base variant does **not** yet verify a Present actually belongs to the authenticated M105 Device9; the next independent session-attribution gate is [S1 Draft PR #92](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/92), [official261 CI #49088364640](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49088364640), initially pending. A global `active()!=nullptr` must not be treated as a live presenter's device match.

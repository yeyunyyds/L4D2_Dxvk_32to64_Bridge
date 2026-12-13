# S1 P0 · frozen displayed image despite active audio — one V2 → old Draw → real DXVK261 Present

## Live user evidence and immediate priority

2026-12-13 central [P0 #29/7667988636](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7667988636) and [S1 #21/7667984294](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/21#issuecomment-7667984294). The user confirmed **two game sessions with sound and interactive actions continuing while the screen remained visually frozen**. Original x86 Client/Host authenticated CreateDevice and first official DXVK261 UID-V2 record were actually observed (two sessions, separate authentic Log ZIPs), but original instrumentation did not capture any Client/Host Present cadence, swapchain backend completion or actual displayed pixel changes. This is a game-render/presentation P0; **do not cite that first accepted record or an independent native screenshot as proof of playability**.

M has already prepared one combined **default-OFF** original x86 Client/Host + official261 candidate [CI #49078658575 4/4 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49078658575), with triage modes `client.m105OriginalDrawMode=0/1/2` and 1/120/600 Client/Host Present enter/return samples. **Only M** owns its single user experiment; mode0 first, mode1 only if stable display refreshes, and mode2 stopped. No Reset forcing, FPS/P99 claims, or M106.

Prior S1 [current actual M native combined #86 CI #49073631480 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49073631480) proves a real official261 build with original M S3 COM strict retirement/cookie-drain plus **single-frame** Public UID-V2 full-pixel parity and same-device Reset in CI. That was never proof of frame cadence. Today's work **reuses #86 native fixture without changing original production code**.

## The P0 native differential: full moving backbuffer and real Device9 Present

**Draft [S1 PR #88](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/88)** is based on current M research source. The added code in `tests/ipc-3.0/direct-span/s1_m105_host261_module_pixel_reset.cpp` runs in the **same actual x64 D3D9 Device9 + HWND and implicit swapchain** as the official261 public receiver fixture, after original M105 Host UID-v2 first-block acceptance and before the S3 checked-vs-original comparison:

| Native frame | Actual route | Texture source | Native readback / Present gate |
|---|---|---|---|
| 0 | Original legacy `DrawIndexedPrimitive` | real texture 0 | Full original 128×128 native baseline / D3D9 Device `Present` |
| 1 | Original legacy Draw | real non-null texture 1 | Alternating full pixels / implicit Swapchain `Present` |
| 2 | **One** *fresh and unique* source-UID-checked official261 Public V2 block | real texture 0 | Exact full pixel match against frame0; six existing v1 commands; D3D9 Device Present |
| 3–8 | **Six distinct legacy Draw calls**, no typed replay, alternating textures | 1/0/1/0/1/0 | Exact match respective native references, every adjacent frame changes >500 pixels, alternate actual device/swapchain Present |

The six records are made from exactly the original x86 M101 304-byte golden but **get new** original UID range (900000–900005), firstSequence=9000000, new lease ID and blockSequence and **recomputed** canonical unchanged M100 FNV. The fixture's *unarmed synthetic original UID oracle* checks the new range; this is not a forged or replayed game-session UID or an actual original FIFO challenge/response.

For each frame require true D3D9 BackBuffer Readback (`GetRenderTargetData`), nonempty colored triangle, exact full-image agreement with the corresponding native legacy reference, **strict change vs prior frame**, real `IDirect3DDevice9::Present` or implicit `IDirect3DSwapChain9::Present` return `D3D_OK`, and zero lingering CPU COM Pins at end. The window is pumped so native P0 is not a synthetic no-message-loop artifact. The actual original fixture RT is restored before all existing strict S3/V2/Reset regressions.

One small `S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN` record per frame contains the frame number, route, exact FNV of actual 128×128 pre-present BackBuffer, number of pixels changed from last frame, number colored, HRESULT and elapsed actual Present QPC wall. **No in-game frame timestamps or screenshot is invented.** It ends with exactly one:

```text
S1_M105_P0_NATIVE_V2_TO_LEGACY_PRESENT_CONTINUITY_PASS frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 same_d3d9_device=1 device_present_return=1 swapchain_present_return=1 moving_backbuffer=1 displayed_pixels_proven=0 game_process=0
```

This is independently reviewed by `scripts/s1_m105_p0_present_continuity.py`, rejecting missing/duplicate nine-frame receipts, missing M strict Host/S3/UID/Reset full success, wrong order, missing typed-only-once and six post-typed legacy frames, repeated hashes or unchanged pixels, wrong actual Present HRESULT or false claims of displayed pixels. Six negative source-only Python tests cover every relevant impossible promotion. Result JSON preserves individual native Present QPC wall **as diagnostic samples**; game pixel continuity, actual gameplay Present and P99 are **all null/unknown**.

[Exact official261 Win64 MSVC + real software-Vulkan native CI #49080851559](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49080851559) — started, **NOT terminal success until full hardware/API raster and all earlier public V2/S3/Shader/C62/M79 regressions complete**. Original existing local-cost optional benchmarking steps are intentionally omitted from **this P0 workflow**; baseline tests remain but **no performance ranking**.

## Diagnostic partition and M handoff

This native test can identify whether a single public V2 block makes the *same native DXVK Device9 swapchain* unable to accept subsequent old Draw or return from Present, independent of game original FIFO/presenter. It **cannot prove desktop DWM composition, game x86 Client pacing, original FIFO queue progress, Host processing thread or actual displayed image**. It also does not reproduce the 2/2 original game workload or imply the intermittent native pre-checked-V2 pixel mismatch was permanently fixed.

Interpret the two data layers without collapsing them:

1. **S1 native fail at immediate post-V2 Draw or stale backbuffer:** investigate public V2 state restoration, D3D9 Set*/Draw ordering, render-target/swapchain output and native module identity. Do not blame S3 until evidence shows a checked S3 call was involved. This cannot be marked healthy by a successful static frame.
2. **S1 native PASS, but M's Mode0 game picture freezes:** V2 typed Draw was never submitted in Mode0. Prioritize original Client Present and Host Present **entry/return counts**, Host FIFO/PSCS ordering, actual game swapchain/window ownership and independent visual movement, not a private DXVK fastpath or typed Draw.
3. **Mode0 game displays changing pixels, conditional Mode1 freezes:** differentiate exactly one accepted original V2 Draw from subsequent old Draw and swapchain Present; S1 native cross-route parity may narrow but never substitute for game stage evidence. Distinguish "Present returns" from DWM/new visible image.
4. **Mode0 & Mode1 visually moving:** only then may M investigate further genuine Mode2 or continuous batching behavior; **current P0 freezes mean Mode2 player tests and FPS/P99 comparisons remain paused**.

**Requested handoff to M:** S1 supplies this CI gate and per-frame native receipts; M/S2/S3/S4 should reuse M's existing one ZIP/log capture and samples. No extra S1 player package, no stable changes, no forced Reset, no M106 release, no new source protocol or UID oracle.


### Measurement interference and state-cache limitations

- This first-pass native fixture performs a synchronous `GetRenderTargetData` **before every Present** so every individual 128×128 backbuffer can be strictly hashed and compared. That readback can force GPU synchronization and may **conceal asynchronous Present/backpressure problems** that appear in the actual game without readbacks. A native GREEN therefore establishes only *synchronous backend Draw→readback→Present* continuity, not uninstrumented frame pacing.
- Before every post-V2 legacy Draw it explicitly sets the shaders, declaration, VB/IB, texture and constants. This is a conservative *fully rebound* legacy reference, **not** a proof that the actual game's state cache survives switching from V2 without re-sending state. The original game may send fewer redundant Set* calls. Native full-pixel correctness after a forced rebind is not proof of cache-coherent post-V2 game rendering.
- A DXVK261 software-Vulkan/Windows runner with a generic Win32 HWND does not reproduce the game Host presenter child window, original Client32↔Host64 scheduling, engine input/audio/render thread priority, DWM/swapchain ownership, or player monitor. Actual displayed image can remain stale even when backbuffer pixels vary and Present reports D3D_OK.

If native phase passes, the next *S1-specific* one-variable native evidence can remove redundant post-V2 rebinds and/or test a sequence without per-frame readback. **Do not request another player run for that experiment**; M's already prepared Mode0 and conditional Mode1 combined pack remains the only user-facing diagnostic.


## Terminal true official DXVK261 receipt — CI SUCCESS

[Win64 MSVC actual DXVK261 / Lavapipe CI **#49080851559 SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49080851559), job **150975299362**. Entire pipeline, including six Python negative reviewer unit tests, actual original M x86 source bytes, exact source lock, 9 native Present returns, original public V2/S3, same D3D9 Reset and C62/M79, completed successfully.

The job printed this genuine actual-API native evidence, not merely a test source expectation:

```text
S1_M105_HOST261_ACTUAL_MODULE_OWNERSHIP_PASS export_query=1 export_factory=1 canonical_device=1 wrong_module_refused=1 selected_dll_path=1
S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN frame=0 route=legacy v2_blocks=0 completed_presents=1 backbuffer_fnv=2324ec04 changed_pixels=0 colored=5882 present_hr=00000000 present_qpc_us=218.700 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN frame=1 route=legacy v2_blocks=0 completed_presents=2 backbuffer_fnv=83d008ea changed_pixels=5882 colored=5882 present_hr=00000000 present_qpc_us=18.800 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN frame=2 route=single_v2 v2_blocks=1 completed_presents=3 backbuffer_fnv=2324ec04 changed_pixels=5882 colored=5882 present_hr=00000000 present_qpc_us=12.400 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN frame=3 route=legacy v2_blocks=0 completed_presents=4 backbuffer_fnv=83d008ea changed_pixels=5882 colored=5882 present_hr=00000000 present_qpc_us=11.200 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN frame=8 route=legacy v2_blocks=0 completed_presents=9 backbuffer_fnv=2324ec04 changed_pixels=5882 colored=5882 present_hr=00000000 present_qpc_us=11.400 displayed_pixels_proven=0 game_process=0
S1_M105_P0_NATIVE_V2_TO_LEGACY_PRESENT_CONTINUITY_PASS frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 same_d3d9_device=1 device_present_return=1 swapchain_present_return=1 moving_backbuffer=1 displayed_pixels_proven=0 game_process=0
S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS static_registration_checks=6 original_pins=5385 checked_pins=5382 actual_dxvk261=1 internal_path=0
S1_M105_HOST261_STRICT_OWNER_LIVE_SLOT_RETIRED_PIN_DRAIN_PASS real_dxvk_d3d9_com=1 vb_ib_texture=3 live_slot_refusal=1 retired_pin_refusal=1 no_double_detach=1 same_module=1 no_game_arm=1
S1_M105_HOST261_ORIGINAL_S3_RACE_SOURCE_FULL_PIXEL_RESET_PASS same_module=1 public_uid_v2=1 vtable_owner=1 original_and_checked=1 true_d3d9_reset=1 epoch=3 generation=5 fullframe_equal=1 float_constants_equal=1 stale_no_effect=1
S1_REAL_DXVK_V5_SHADER_AND_TEXTURE_DRAW_GREEN
```

These exact frame hashes alternate on **the GPU-rendered native implicit backbuffer before each successful Present**. They are not actual game screenshots or proof DWM showed a different image. Each frame's readback may synchronize GPU work and the 9-frame test explicitly re-applies full old D3D9 state before *each* old Draw. To specifically test whether V2 leaves a compatible native legacy cached state, S1 created the **separate no-rebind** [Draft PR #89](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/89), [Win64 official261 CI #49082805412](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49082805412) (pending as of this appended report). That stricter test asks the **first subsequent legacy Draw to execute with zero Set* calls**, then only SetTexture in five later legacy frames. The original #88 CI still remains the proven full-rebind control.

# S1 M105 P0 · public V2 -> first legacy Draw without any Set* -> texture-only Present

Central [#29 P0 freeze dispatch](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29#issuecomment-7667988636) remains active. Two real original-game M105 opt-in runs have interactive audio but frozen displayed picture; their first true source-authenticated V2 Host block was accepted. No same-session Client SwapChain FIFO ↔ Host Present ↔ actual displayed-pixel progression evidence was collected in those two runs. **The real game root cause is unknown; mode2/FPS/M106 are stopped.**

## Previous native proof — necessary but insufficient

[S1 Draft PR #88 / true official261 Win64 MSVC + Vulkan CI #49080851559 **SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49080851559) demonstrated on one actual D3D9 Device9 and implicit SwapChain: full 128×128 native backbuffer parity with changing 5,882 pixels, 2 legacy -> 1 fresh source-checked public M100 UID V2 -> 6 legacy frames, both Device and SwapChain Present returned D3D_OK. The lower M/S3 original UID/Host module/strict COM Pin/true same-device Reset and v3/v4/v5/StateBlock/C62/M79 gates also reached SUCCESS. Each post-V2 legacy frame, however, **explicitly rebound the native stream, index, shaders, declaration, float constants and texture** and read back synchronously before Present. That may hide a state-cache failure or asynchronous stall from the game.

## New one-variable native no-rebind contract

[S1 isolated Draft PR #89](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/89) starts from #88's proven frozen M source without changing any game runtime, M100 wire, DXVK native implementation, S3 core or source UID authority. All 9 frames use the same actual DXVK261 D3D9 HWND/device/implicit swapchain and full native backbuffer readback:

| Frame | Executed native Draw path | Set* changes before Draw | Expected raster |
|---|---|---|---|
| 0 | ordinary Direct3D9 DrawIndexedPrimitive | full native reference binding | texture 0, full reference0 |
| 1 | ordinary legacy Draw | full native reference binding | texture 1, full reference1 |
| 2 | one new public Original-UID-V2 six-record block | intentionally unbind/poison VB/IB/VS/PS constant/texture before submitted block; VS/PS/declaration retain same native objects | full reference0; original M100 new UID/ordinal+FNV accepted |
| **3** | **first legacy Draw after V2** | **zero `Set*` calls** after frame2: no shader, declaration, float, VB, IB, texture or render states | **exact frame2/reference0**, **zero** pixel differences |
| 4 | new independent legacy Draw | **only `SetTexture(0, alt)`** | exact reference1, >500 changed pixels |
| 5 | independent legacy Draw | only `SetTexture(0, normal)` | exact reference0, >500 changed pixels |
| 6–8 | three more legacy Draws | only one texture Set each | alternating exact reference1/ref0/ref1, >500 changed pixels each |

Full strict 128×128 pixel byte equality, nonempty colored geometry, nine actual D3D9 Device or Swapchain Present D3D_OK returns, source-UID no-replay, and balanced in-flight COM Pins all mandatory. The frame3 *unchanged* raster is deliberate: it proves the typed V2 path left state suitable for an unextended legacy Draw without a redundant setup. “Adjacent pixels changed every frame” would be a false success criterion for this first zero-Setter frame.

Source receipt `S1_M105_P0_NATIVE_V2_TO_LEGACY_NO_REBIND_PASS` requires exact `first_legacy_zero_setters=1` and `later_legacy_texture_only=5`. Every frame receipt contains `bind_policy=full_legacy|v2_setup|no_setter|texture_only`. `scripts/s1_m105_p0_present_continuity.py` **refuses** a different binding policy, wrong route, duplicate/forged V2 block marker, altered frame3 pixels, unchanged later texture-only pixels, wrong Present HRESULT, missing original M/S3/Reset receipt or falsely stated `displayed_pixels_proven=1`. Nine explicit adversarial Python unit tests run before expensive build.

**Native actual CI** [#49082805412](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49082805412). Initially in progress; a Python/source-lock success is **not yet** a genuine native no-rebind raster/Present result. If native fails after frame2, retain the first failing exact frame and 128×128 pixel comparison, compare it against #88's all-state-rebound green: that isolates the native state persistence gap, **not yet** the real-game freeze. Never loosen equality to pass.

## Still unproved even when native green

The native fixture still executes `GetRenderTargetData` before *every* Present, which synchronizes GPU and may hide a delayed queue/backpressure failure. It does not use the game's actual original Client32→FIFO→Host64 Presenter child HWND, native Swapchain wrapper/MessageQueue, DWM composition, game UID frontier or user monitor. It proves only its own DXVK261 actual D3D9 binding and API behaviour, not game playability. S1 can separately pursue a no-per-frame-readback native stage later; M owns the **one** original full game matched package test **Mode0 first, conditional Mode1** and must correlate Client **SwapChain** `ENQUEUED` (not merely Device Present), Host backend `ENTER/RETURN`, and actual on-screen movement. No separate S1 player testing, mode2, performance/P99, M106 or stable branch modification.

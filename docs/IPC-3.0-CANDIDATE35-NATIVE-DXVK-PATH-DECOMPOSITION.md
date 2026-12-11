# Candidate 35 — native x86 DXVK vs LDB Host32 vs Host64: source-backed separation of architecture costs

**Status:** Static audit and decision. No engine/runtime/IPC changes, new diagnostic probe, binary, release, or guessed FPS improvement. Stable main remains frozen. No third-party game source is used or referenced.

## Current question

The user's native x86 DXVK snapshots show roughly **257 / 70 / 54 FPS** for empty / infected flashlight off / infected flashlight on. Earlier LDB stable Host64 C8 screenshots recorded **208 / 46 / 31 FPS** for comparable described scenes, with *unmatched runs and potentially different render/presentation conditions*. The figures are observations and not a controlled GPU/IPC performance decomposition.

`257→208` empty = -19.1% relative to native; `70→46` busy/off = -34.3%; `54→31` busy/on = -42.6%. In average **ms per reported frame**, the gap grows from about **0.92 ms** empty to **7.45 ms** busy/off and **13.74 ms** busy/on. These deltas are not measurements of time spent in the Bridge because native and Bridge were not controlled, simultaneous process traces.

## Source architecture and performance confounders

1. Native DXVK x86: game x86 invokes DXVK D3D9 frontend inside its own process and hands work to Vulkan. LDB: game x86 COM proxy → Client command encoding and tracking → shared-memory IPC → separate Host process decoding and COM/resource mapping → **one** Host DXVK D3D9 call → Vulkan. This is duplicated CPU *command handling*, **not** duplicated GPU draws. Single Host Present invocations are confirmed by the Bridge command handlers; no evidence of an extra full-scene GPU render.
2. **Default distribution configuration**, not a guaranteed snapshot of this user's installed settings:
   - `presentSemaphoreEnabled = False`: optional additional Present semaphore is OFF. `syncOnPresent()` calls the semaphore only when that option is enabled; other IPC and DXVK/WSI waits can still exist. Source-default if config missing is **True**, so always check *effective* config before claiming the semaphore was disabled in a particular test.
   - `client.forceWindowed = True`: backend forced into windowed presentation (does not prove the on-screen client UI says windowed).
   - `server.presenterWindow = True`: on supported vanilla DXVK windowed path, Host can create/use its own presenter child window and route Present HWND to it. The route executes once per Host Present; this is NOT an extra GPU draw. However the HWND, swapchain/presentation mode and DWM interaction may differ from native x86.
   - `threadSafetyPolicy = 1`: documented forced thread-safe policy. In upstream Bridge Client, the `Direct3DDevice9Ex_LSS<EnableSync>` template uses a **global recursive device mutex** when sync is enabled; it may add API processing costs especially with contention. This is not enough to infer that the policy explains the observed FPS gap; do **not** automatically switch to the unsafe force-non-thread-safe mode.
   - `server.useVanillaDxvk = True`, `client.testX86Server = False`: Host64 uses ordinary DXVK in a separate process; setting `client.testX86Server=True` selects the existing x86 Host32 mode. Same game process remains x86 in both LDB modes.
3. `logApiCalls`, `logServerCommands`, API-wait and color diagnostics are OFF in the distribution config; changing them for attribution perturbs timings. The earlier long 194 FPS empty-view diagnostic recording was on, so it cannot be directly subtracted from OFF FPS capture.
4. Each LDB Host invocation of DXVK may be internally slower or faster than native DXVK x86 due to different bitness, loaded DXVK versions/driver paths, thread contention, WSI windowing, cache and actually rendered work. A Host-local `backend_call` timer captures DXVK **CPU entry-point wall time** and sometimes internal scheduling, not GPU time.

## The existing Host32 arm is the most informative single missing comparison

| A: Native DXVK x86 | B: LDB Host32 + DXVK x86 | C: LDB Host64 + DXVK x64 |
| --- | --- | --- |
| No Bridge; D3D9 frontend inside game | Bridge IPC, resource maps and Client proxy; backend process x86 | Same general Bridge Client→Host architecture; backend process x64 |
| No separate Host window/process | Separate Host and optional Presenter window | Separate Host and optional Presenter window |
| x86 game and x86 rendering share address space | Two separate x86 process address spaces, each still 32-bit | x86 game separate from x64 rendering address space |
| A→B is mainly **Bridge/process boundary** plus different presentation/driver ownership | B→C mainly **Host backend bitness/capacity** if the actual DXVK version, modes, and content are held equal | Results can be affected by capacity/residency and Host implementation too |

If **B≈C** under identical content but **A≫B**, the evidence points towards the Bridge/process boundary, Client state/Lock and Host scheduling rather than the x64 backend bitness specifically. If **B≈A** yet **C≪B**, prioritize differences tied to x64 backend or its configuration/WSI/residency rather than claiming any generic serialization tax. If **A≈B≈C** the earlier discrepancy may have been workload/config mismatch or test noise. If Host32 hits its own address-space ceiling earlier, **that does not disprove LDB Host64's stability advantage**.

This experiment is a diagnostic *option*, **not a user test request**. When already running one comparable high-pressure scene, one LDB Host32/Host64 comparison (same Bridge version, DXVK family, adapter, resolution, window settings, assets, and diagnostic-off config) is more informative than additional C1/C8/C32 sweeps or synthetic spin trials. Do not assume a 32-bit Host can survive the heaviest model/texture load.

## What can be concluded without another test?

- Source-backed: LDB adds per-API Client/Host CPU bookkeeping, upload/shadow work and possible synchronization relative to native x86; the backend is not rendering each draw twice.
- Source-backed: the shipped config's Present semaphore is disabled; forced windowed/Presenter and thread safety are potential **uncontrolled variables** in a native-vs-Bridge comparison.
- Previously measured: in the **empty-view** diagnostic-ON recording Host VB/IB Unlock handler wall sums are about 0.231 ms per completed Host Present and all measured Host handler wall sums about 0.65 ms / Host Present. Neither is a true critical-path frame time; neither can be extrapolated to busy scenes.
- Unknown: actual high-load DXVK/GPU work, queue residency, effective installed config, x86 vs x64 backend cost, and whether images contained identical work.
- Therefore do **not** optimize or remove buffer copies, disable thread-safety, bypass query replies, change Present windows, or rewrite IPC based on those screenshots alone.

## Decision

Freeze the diagnostic infrastructure at **C30–C34**, retain the successful C33 x86/x64 and C34 Windows/Linux regression evidence, and keep main unchanged. The next performance investigation should **separate Host32 vs Host64 and verify actual presentation/config parity** before attributing the 31-vs-54 FPS busy-scene difference to a particular Bridge mechanism. Until then, further IPC-level tuning is not grounded enough to justify implementation.

Sources directly reviewed: repository `config/bridge.conf`, `docs/CONFIGURATION.md`, `docs/field-tests/2026-12-10-pscs-c8-c32-v137/README.md`, current Bridge patch `patches/l4d2-bridge.patch`, upstream pinned NVIDIA Bridge Client `d3d9_device.h` and `d3d9_swapchain.cpp`. This document does not copy upstream or external game source.

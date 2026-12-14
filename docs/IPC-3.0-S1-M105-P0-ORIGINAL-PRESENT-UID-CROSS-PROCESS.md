# S1 M105 P0 — original Client32 Present UID to production Host64 SwapChain UID

2026-12-14. Source-only, default-OFF research; no stable v1.3.8 or game Reset-positive changes.

## Concrete missing link

M [#119] proves two actual generic x86 SwapChain9 Present commands can
reach real DXVK261 via a test-local Host map. M [#121] compiles REAL
production Host `gpD3DSwapChains` link/map/Owner/Present logging, and
M [#123] separately proves original x86 implicit **LinkSwapchain UID** in
its constructor matches real Host Link UID. Neither proves a **specific
original x86 Client SwapChain9::Present UID** equals the UID popped by the
real production Host SwapChain9::Present. Independent Client/Host present
counters may start at different points. They MUST NOT be joined by count.

## New standalone additive experiment

After M's current exact original C53 staging, invoke
`python scripts/s1_m105_stage_original_present_uid.py`. This refuses
missing/mutated source seams and both M receipt mismatches before writing
either generated source. It edits only disposable prepared originals:

- `bridge/src/client/d3d9_swapchain.cpp`: read the REAL original
  `ClientMessage::get_uid()` inside original SwapChain9::Present command
  scope; log bounded sample 1/2/3/16/60/120/600 after command scope
  closes, before unchanged `syncOnPresent()`. Source publication is
  **not** Host delivery.
- `bridge/src/server/main.cpp`: append `original_uid` to existing
  same-path `M105_GAME_HOST_PRESENT_ENTER/RETURN` SwapChain samples,
  reading the actual pre-existing `currentUID` popped from original
  Host FIFO. The previously verified production Host Link/map/Owner and
  backend Present call remain untouched.

Compile with the original M105 experimental queue hook and explicit
`LDB_M105_P0_OWNER_PRESENT_AUDIT=1` for this research fixture only.
Neither flag is enabled in normal game/stable builds.

## Offline matched-run classifier

```powershell
py -3 scripts/s1_m105_p0_original_present_uid_join.py bridge-client.log bridge-host-x64.log
```

Requires original Client and Host logs supplied by the caller as one
matching session. Joins only a unique original Present UID across source
publish, actual Host ENTER and RETURN with S_OK, and requires M #121's
same-Host production Link→map→S3 Owner→RETURN as well as M #123's
unique original Client Link UID proof. Refuses malformed/missing events,
duplicate UIDs/counters, mismatched RETURN, failed backend, wrong
Owner/map, unsampled Client Present, DEVICE-path confusion. Counter
values are informational only; cross-process timestamps are never
subtracted. Output omits original UIDs, COM pointers and HWND values.

## Attestation boundary

Source/CI can prove original production code compiles with this extra
read-only correlation. The native fixture doesn't run actual game
processes. Even a full paired real-game UID match + API S_OK **does not**
prove DWM displayed changed pixels; S4 still owns independent physical
screen frames. No Mode1/2, FPS/P99, M106, gameplay Reset-positive gate,
new queue, COM getter, GPU readback, extra Present or game deployment.

Prerequisites: merged M #121 and #123 plus existing S1 #111/#118.
**Do NOT combine with S1 #122's alternate LinkSwapchain source overlay.**

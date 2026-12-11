# M72 — Distinct per-cycle VB/IB pixels, direct Draw+Upload joint gate, and S3 C71 staging

Experimental-only; **not** a release and **not** proof of game FPS.

## Why M71 alone was not enough

C54 demonstrated real v3 cross-process resource Draw; C64/C66/C68 independently demonstrated real v5 dynamic uploads. M71 joined both in one true x86 Client→x64 Host→modified DXVK session, with actual Host v3/v5 receipts. An audit found that the inherited C64/C66 eight-cycle fixture used the same desired vertex color in every cycle. Correct pixels in a fresh per-cycle buffer are meaningful, but a constant output is a weak detector for stale writes or color not reaching the renderer.

## M72 adversarial synthetic fixture

The identical authentic x86 process/test setup now has **different expected triangle color each cycle**, even though geometry stays identical (4 pre-Reset indexed/non-indexed frames, actual Reset, 4 post-Reset frames). During each cycle:

1. Create real dynamic DEFAULT-pool vertex/index buffers in the actual x86 Bridge Client. Existing object lifetime, unbinding and post-Reset recreation rules remain unchanged.
2. An initial DISCARD fills each vertex with a *wrong*, constant purple sentinel; the index buffer initially contains a degenerate zero triplet.
3. Use the original **17 interleaved tiny VB/IB NOOVERWRITE patches** to write the current cycle's target vertex colors and non-degenerate 0,1,2 indices. Together with two initial DISCARD Unlocks, there are exactly **19 original Unlocks per cycle**, **152 per session**, retaining the C63/C66/C68 aggregation profile and the original 736-byte total payload.
4. Issue the original contiguous D3D9 State + Resource Bind + indexed/non-indexed Draw prefix. The actual v3 Host path must consume it directly, and the actual v5 Host must have committed preceding uploads first; fallback is also rendered as a control.
5. Read all 128×128 pixels. Per-run audit requires the original 4753 colored pixels, full-frame hash parity across the legacy/v5/merged/inplace/combined modes, and **eight distinct per-cycle hashes**; Reset before cycle four remains mandatory.

This catches missing uploaded colors, missing index patch visibility for indexed cycles, stale target data and skipped per-cycle changes. It does **not** prove a complete texture/StateBlock/shader pipeline or all possible Draw/Upload ordering cases.

## Integrating separately verified S3 C71

S3 independently passed [x64 C71 C63/C68/C71 CPU CI #48893088894](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893088894). The main branch imports the precisely bounded Host-owned upload descriptor change: replace the per-flush heap vector with a fixed 128-entry stack array; initialize each published descriptor, not unused slots, and preserve the entire C63/C68 preflight and partial-failure/no-replay contract. This does not eliminate the Host byte arena, DXVK allocations, or Vulkan staging. **No actual performance speedup is asserted.** Real x86/x64/v5 integration validation still depends on the new main Windows CI.

## CI scheduling policy

The mandatory integration branch now has **one** complete real matched modified-DXVK multi-mode push gate, using M71's fifth mode and M72's anti-stale colors. Previously separate C64 complete dual-mode execution remains callable by `workflow_dispatch` but no longer duplicates every push. Main full-bridge CI cancels superseded same-branch runs where possible; lightweight x86 compiler/CPU source checks are separate. The optional C70 three-round CPU comparison retains its original **four identical modes per round**, and does not compare a fifth-mode startup to an incompatible four-mode order.

## Current acceptance

- Code committed: **yes** (M71/M72, C71 Host staging, scoped C71 CI).
- 32-bit synthetic client compile: **passed** in [C64 quick CI #48893802416](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893802416).
- S3 independent C71 x64 CPU test: **passed**; full integrated x64 Host+DXVK correctness with M72 pixel variation: **pending at writing**.
- In-game flashlight pressure & FPS gain: **not tested**.

Never change the expected payload/operation counts to conceal dropped batches, and never infer L4D2 FPS from software-Vulkan synthetic timings.

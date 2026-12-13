# S4 M105 · P0 display freeze 2/2 independent visual continuity review

2026-12-13, following central #24 dispatch at 07:10Z. **Visual motion, not first-block acceptance, is the P0 stage gate**. This is a read-only evidence classification tool and is not a diagnosis of whether DXVK, Presenter, S3 resources, or the PSCS queue caused the frozen display.

## Grounded evidence that prompted the gate

Two explicitly enabled *original game* M105 sessions had authenticated Client arm / Host acceptance / first V2 block acceptance, but **the user observed a static picture both times while sound and interaction continued**. First block accepted means a synchronous API accepted a command, not that subsequent Present commands completed, that decoded state was correct, or that a visibly new image reached the user's display. Both frozen sessions are **not playable** and cannot be used for FPS, displayed P99, long-frame rates, performance rankings or M106 promotion.

M #76 freeze triage default mode0 (original native Draw, original Host/session active), sampled Client/Host Present enter/return at 1/120/600, and the matched official261 x86/Host build are already developed; CI #49078658575 4/4 success was confirmed on M #76. Do **not** request another independent S4 game run or enable Mode2. Use existing M diagnostic logs or the single M-owned field capture when available.

## One template, one reviewer command

From S4 PR #25 checkout:

```powershell
py -3 scripts/s4_m105_visual_continuity_gate.py template --out S4-M105-P0-FREEZE-INPUT-TEMPLATE.json
# Populate ONLY from already collected original x86/Host sampled Present markers,
# current original config, and separately identified actual displayed frames.
py -3 scripts/s4_m105_visual_continuity_gate.py audit --input S4-M105-P0-FREEZE-INPUT-TEMPLATE.json --out S4-M105-P0-FREEZE-REVIEW.json
```

An incomplete template stays UNKNOWN (no zero filling); a diagnostic tool cannot create raw frame evidence. The template contains baseline `off` and test `mode0`. A **mode1** row may be included only *after* comparable mode0 evidence exists, never to request a new player experiment from S4. Mode2 is an explicitly known freeze risk and not an eligible performance arm.

## Independent evidence matrix (M fills one original package)

| Actual arm | Native Draw | MUP1 typed Draw | First V2 accepted | Client Present enter→return | Host Present enter→return | Visible motion during active user movement |
| --- | --- | --- | --- | --- | --- | --- |
| Session OFF | record, don't assume | must equal 0 | must equal 0 | per log or UNKNOWN | per log or UNKNOWN | real user / display capture |
| Session ON + Mode0 | expected original native | **must equal 0** | **must equal 0** | per log or UNKNOWN | per log or UNKNOWN | real user / display capture |
| Mode1, only after Mode0 reference | native plus at most one typed | ≤1 | ≤1 | per log or UNKNOWN | per log or UNKNOWN | real user / display capture |

**Mode0 contract violation**: an actual first MUP1/V2 acceptance / typed Draw count >0 is a fail-closed invariant, not evidence of Mode0 speed. Distinguish M105 S3 resource receipts from typed Draw; the mode0 setting allows session/registration but not typed draws.

Original frozen opt-in sessions had **no sampled Present instrumentation**, so Client/Host Present counts and real frame hashes are UNKNOWN; their known user visual observation is *frozen*, not "Present failed." A later Present return can coexist with stale displayed pixels; therefore a successful return alone does not establish visual progress. Sound and input responsiveness do not prove the render thread advances.

### Suggested interpretation for M

- No Client Present enter samples: uncertain whether graphics thread reached the call or the sampler was active.
- Client Present enters but does not return: possible wait at the original Client Present path (not conclusively localized by missing logs).
- Host Present enters but does not return: possible Host/DXVK backend wait.
- Both return repeatedly but user observes frozen pixels: inspect graphics state, Presenter ownership, swapchain, composition and actual displayed frame cadence. Do not infer render correctness from call counts.
- Explicit active movement plus verified repeated differing displayed-frame digests and no missing samples provides a **submitted continuity evidence claim**, but this tool never independently authenticates raw captures; `playable_proven=false` remains until M corroborates original process/swapchain and user feedback.
- Any missing capture attribution, missing actual motion interval, insufficient frame count, identical digests, ETW gaps, or contradictory observations: mark UNKNOWN or freeze, never pass.

`scripts/s4_m105_visual_continuity_gate.py` emits classification and observed counts separately and always reports `performance_ranking_allowed=false`, `mode2_allowed=false`, `m106_approved=false`, `display_p99_ms=null`. Full original physical PresentMon performance remains under existing S4 M104/M106 gates only **after** gameplay motion is established, never during frozen session.

## CI / safety

Unit test `tests/test_s4_m105_visual_continuity_gate.py` covers freeze with audio and returned Presents, mode0 typed Draw prohibition, mode1 one-shot, source attribution missing, monotonically timestamped real-frame claims, incomplete samples, mismatch and default off. Workflow `ipc-3-s4-m105-visual-continuity.yml` runs Windows and Ubuntu and uploads blank template. No original game source/proprietary symbols, runtime binary, test installer, M100 change, M90/M99 changes, stable release or auto-player notification.

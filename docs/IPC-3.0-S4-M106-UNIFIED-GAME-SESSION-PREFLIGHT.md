# S4 · M106 unified original-game session and field preflight

Central 2026-12-13 UTC dispatch [S4 #24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24#issuecomment-7665067045). This is a **read-only preflight**, NOT authority to create or ship M106. M owns candidate build and only one eventual actual-game test; no separate S4 install or game run.

## One command for M after M105 candidate source is assembled

From the root of S4 PR #25 checkout:

```powershell
py -3 scripts/s4_m106_candidate_preflight.py template --out M106-CANDIDATE-INPUT-TEMPLATE.json
# Populate template strictly from M-owned original game source logs + runtime
# process/DLL SHA, loaded module, UID/Reply and physically displayed ETW capture.
py -3 scripts/s4_m106_candidate_preflight.py audit --input M106-CANDIDATE-INPUT-TEMPLATE.json --out M106-CANDIDATE-PREFLIGHT-REPORT.json
```

The first invocation generates one **unfilled template** including A, C-v5, M105-public-v2. The second invocation fails closed on malformed/conflicting claims; a syntactically accepted template remains incomplete/UNKNOWN. Do NOT fill null counters with zero or use test fixture values as game measurements.

M and S4 can feed one full original PSCS queue provenance trace separately to `scripts/s4_m105_runtime_ledger.py`; do not conflate its event consistency with independently authenticated original source events. `scripts/s4_m104_variant_pairs.py` reviews isolated per-layer CPU once actual matched captures exist. `scripts/s4_m104_cost_gate.py` is the existing full CPU and scene-weighted evaluator. Reuse them without inventing a second game profiler.

## Required original metadata and mode classification

Exact Client PID / Host PID, PE SHA256 and loaded official-DXVK261 module SHA, source commit / candidate SHA; original CreateDevice success, same physical Host COM module, authenticated x86/Host stream/session and capabilities, original FIFO barrier/ACK, NEXT UID/ordinal source, Host verified S3 token registration, MUP1 Public UID-V2 receiver, and fallback controls.

The preflight classifies requested opt-in from session evidence as:
- **DEFAULT_OFF**: experiment disabled and no original fast path.
- **NEGOTIATION_FAILED**: enabling requested but capabilities/handshake fail; no M105 consumption.
- **ENABLED_ZERO_HIT**: session/epoch/queue arm ACK established but no real MUP1 game-call hits.
- **V2_HIT_CLAIM**: self-reported MUP1 blocks passed, original published/ACK count balanced, UIDs verified; requires independent original raw game attribution before it becomes actual **runtime verified**.
- **UNKNOWN**: missing/insufficient contradictory or incomplete handshaking data.

The original queue/UID ledger separately checks a Native fallback can coexist without replay or reordering. The preflight itself rejects claimed M105 hits without the original count/ack/UID bounds and all unsafe post-publication replay. Until M's real game original traces are independently checked, `game_v2_runtime_proven=false`.

## Display and high-pressure candidate audit

The input includes physical `PresentMon-displayed` frame intervals in ms **by exact scene marker**:
- `empty`;
- `crowd-off`;
- `crowd-on` (**primary**).

The tool only calculates nearest-rank displayed P99 and true `frame > 50ms` long-frame **per minute of observed displayed-frame time** when loaded process SHA + PID + swapchain attribution + ETW zero lost events + nonempty frames are all present. Incomplete metadata, loss, source of `unverified`, or no frames → P99/long-frame result is **null**, not 0. Presence of data does NOT verify that game scenes were matched or capture independently authenticated; no speedup or M106 permission is issued. Actual matched 3 A/A noise and 5 ABBA runs remain in existing M95–M104 review, not guessed here.

The tool does not launch the game, perform PresentMon acquisition, compute actual independently captured PE hashes or claim that JSON self-reported source/frames are authentic. It provides a bounded independent **reviewer** of M's single source-locked package. The report always keeps `m106_approved=false`. This is intentional.

## M-owned stage checklist

1. Original game CreateDevice: both ends source-bound session/lease/epoch and actual DXVK261 module, then Client arm only after Host confirmation.
2. Original DrawIndexed: 1st frame, consecutive frames, Native fallback, UID/Reply/64B S3 token ACK and full pixel state.
3. Source resource replacement, Reset/DeviceLost, new epoch and old epoch drain, COM final Release, exit handling.
4. One original field package: exact PE, same-source A/C+v5/M105 PUBLIC, actual physical Display/ETW trace for empty/off/on and high-pressure >=50ms long-frame metric, scene-specific original Draw batches, Client/Host/DXVK isolated thread CPU, x86 VA, queue age and wait.
5. M reviews S4 preflight and existing ledger/cost gates before requesting any optional player test; freezes main, M90/M99 and official v1.3.8 throughout.

## Reproducible verification

`python -m unittest discover -s tests -p test_s4_m106_candidate_preflight.py -v`

Dual-platform CI: `ipc-3-s4-m106-preflight.yml`. The blank report template is uploaded by CI for direct M consumption. No game DLL or existing stable package is published.

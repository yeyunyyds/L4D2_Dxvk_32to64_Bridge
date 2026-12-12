# S4 M104 — IPC3.0.1 pre-registered cost/noise gate

2026-12-12 · source: central #29 comment 7660212460, M #24 comment 7660344159.

## Unique source and byte contract

Only original M100 source commit 4cfb8ec36ac9bb91763f8bedb5ca6dfd0b9d6234, ABI v1 header SHA256 1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff, Host adapter SHA f12d8245c5217cca1e3c6514e7d5dbca4ebf5af1afff97e1aa53c2460c828959, 304-byte golden SHA256 fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a. Original golden has nonnull VB/IB/Texture bindings, VS/PS float state, 1 indexed Draw, 6 UIDs in order. Official DXVK261 upstream commit 2b1a284f8453baa2bd193709b67e5183074c74ba. This S4 tool verifies ORIGINAL M100 header, handoff and golden files from M's pinned checkout, never modifies ABI or a production runtime.

For exact offline replay: python scripts/s4_m104_cost_gate.py verify-source --m100-checkout M100_CHECKOUT --out S4-M104-SOURCE-VERIFIED.json.

## Fixed input BEFORE measuring gains

Pre-registration: python scripts/s4_m104_cost_gate.py preregister --out S4-M104-PLAN.json.

Compare source-locked baseline A and separately source-locked C+Shader-v5 against M100 Direct-Span. First measure real *one indexed Draw* with VB/IB, nonnull texture, actual VS/PS float state, and the same UID/HRESULT/state/image. Repeat both static and genuine bind/float churn. Then 2, 4, 8 and 16+ Draw batches with the SAME logical command count, output, graphics workload, device flags and original message order, never by deleting commands or hiding a CPU result. For each baseline/batch/churn cell, require 3 A/A same-path calibration pairs and 6 candidate/control pairs with 3 baseline-first and 3 candidate-first. Keep original scene and physical command/input bytes matched. Native fixture is not full game or native tri-process path.

Per 1000 actual Draws, report Client thread CPU, exclusive Host thread CPU, exclusive DXVK thread CPU and resource lifecycle/register/destroy CPU. Never add nested Host/DXVK inclusive intervals or add wall wait to CPU. Separately report CPU observer cost; true wall latency, wait, queue age, x86 VA, input latency, GPU fence and game screen time. Missing or overlapping CPU fields -> UNKNOWN, not zero. No possible FPS prediction based on Host-only optimization.

### M100 conditional-review supplement (central #29 21:38Z)

M100 original v1 is conditionally accepted, NOT a frozen production interface.
M alone may revise the device/stream binding, shared signatures, lease epochs,
capability handshake and original PSCS completion rules. All S4 modules continue
pinning M100 ABI header SHA256 to avoid drifting independently.

M104 component gate separately records:
- Client checksum/FNV CPU and bytes processed.
- Host fixed 80B block-header validation CPU, logical bytes read and one submit per batch; Host must still perform zero opcode walks, snapshots and scalar replay.
- DXVK FNV payload-check CPU/bytes, temporary descriptor CPU and peak bytes, resource resolution CPU/access counts, and actual state/Draw execution CPU.
- Resource register/unregister lifetime CPU, total payload bytes copied, and independent game/IPC waiting metrics.

These timings are **subsets** of already reported exclusive Client/Host/DXVK/lifecycle thread CPU. Never add component CPU to actor CPU a second time. Missing component counters are null, not zero; nested measurement spans cannot be declared exclusive. On M105 actual native integration, measure both endpoint FNV and the receiver's descriptor/resource/execute cost as well as Host eliminated scans, then compare the WHOLE critical-path exclusive budget against physically displayed long frames before suggesting gains.

Before candidates, measure exclusive old Host scan/snapshot/duplicate-check cost and critical-path budget with same load; S4 tool budget only gives an **upper bound**, never a guarantee that it all lies on real critical path. With unavailable measurements upper bound is null.

## M104 mandatory structure gate

The accepted default-off M100 prototype must preserve full record, UID, original replies and full framebuffer pixels; source and resource versions/Reset/leases remain valid. In successful eligible Host block, body opcode visits, snapshot rebuilds and scalar replays must all be zero, and DXVK must decode every logical record once (not zero times or repeated). Original buffer ownership through DXVK synchronous consumption; incomplete/malformed tail produces zero preflight side effects. Fail closed on any discrepancy. Native x86 Client→x64 Host→official DXVK261 actual full build is M105, not proven by S4 parsing fixtures.

## Updated M99 genuine-game reference (source limitation)

Main reviewed new same-build original M90 A Client PID 9784, Host PID 2656, NativeScalar=15,527,369, Direct=0 and approximate empty/off/on=220/50/38 FPS. Main separately reviewed C+Shader-v5 session 02011b90-e9ca-4764-8a94-1b7ac1ad214a, Client PID 15208, Host PID 12952, Direct=46,341,429, true M80 v5 summary=24,598,544 and 21,742,885 remaining Direct UNATTRIBUTED, approximate 214/50/37 FPS. Both game sessions share build +1f5d9b but unequal durations (264s vs 681s), no guaranteed same pressure workload/time, no raw physically displayed-frame CSV, and source user ZIPs are private to M. Existing A=200/50/34 was old M86 and must never enter the M99 same-build matrix. User's native DXVK approximate 280/77/58 is an unmatched external reference; 58 vs 37 FPS is NOT evidence that Host can recover that frame-time difference. Current S4 M104 actual game P99 and old scan/snapshot cost remain null.

## IPC3.0.1 acceptance changes

A slower one-Draw case DOES NOT automatically stop experimentation. A faster 16+ Draw-only case DOES NOT automatically approve it. The crucial missing evidence is the REAL histogram of batches and Draw share specifically for empty, crowd/off, crowd/on, with static vs churn. Full-session mean Draw per batch cannot substitute for crowd/on distribution. Without an original bounded histogram, scene-weighted gain is null. The evaluator prints each independent small/large stratum and percentage of actually covered high-pressure Draws, with unmatched categories explicit and no hallucinated zero.

First investigate whether removable exclusive Host scan/snapshot/recheck work is large enough to affect real critical path. If not, retain minimal proof only and stop expanding scope. If end-to-end CPU savings are erased by Client/DXVK CPU, waits, queue age, input latency, or x86 VA pressure, hold. If the high-pressure actually executed batch strata overlap a stable net gain above measured same-route noise with valid physical outcome, recommend only M-owned exploration; idle/off regressions must be reported separately. No default enablement or release authority.

## Future single M-owned game field gate

M + S4 will reuse M95–M99 original true-screen PresentMon, source PID and unique swapchain, original loss/ETW guards, fixed scene markers, 3 A/A calibration pairs followed by 5 AB/BA matched A/C+v5/prototype comparisons only after M105 native cross-process and resource/pixel checks. Crowd with flashlight ON P99 and >50ms/min are primary. Original game P99/1%Low and input-latency are currently UNKNOWN and must stay null; the older M86 A belongs to a DIFFERENT build; M99 new A and C+v5 belong to the same M90 source but were not matched in scene/time (264s vs 681s) and have no real displayed-frame series. No such approximate screenshot figure is a controlled P99 performance measurement. C exit 0xc0000005 and repeated DXT1 remain separate stability investigations. No additional S4 installation, gameplay request or runtime modification.

## Independent executable deliverable

- scripts/s4_m104_cost_gate.py: preregister, verify-source, evaluate paired CPU/scene-weighted evidence, and budget exclusive Host removable cost. The rows schema requires actual input/output fingerprints, matching frame, identity, real CPU exclusivity and distinguishable fixture/native/game provenance. It does NOT cryptographically attest self-reported row claims; original logs and source pins must be independently checked by M/S4 before promotion.
- tests/test_s4_m104_cost_gate.py: mutation controls, paired ABBA, CPU overlap, missing values, scene distributions and no fake FPS.
- New experimental measurement-only ZIP imports this tool and plan without copying or changing M's unique ABI files. M100 source checkout required for real verification.

All work is research-only. Frozen M90, M99, main and stable unchanged.

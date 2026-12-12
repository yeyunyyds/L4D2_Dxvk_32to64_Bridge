# S4 / Remote-DXVK 2.0 — genuine M74 + M75 evidence gates

**Review scope:** independent S4 original-artifact assessment, not engineering
integration or real L4D2 performance. Execution plan 2.0 SHA
fa736a3f0573ddff3859efc27d78abd5c29d1c2e. The actual
experiment uses Windows x86 Client, x64 Host and custom DXVK.

## M74 seven-mode true texture/Reset route

M-owned verified real CI:
https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48903422921
Source  f1d3f6e2f702adfa6356cf85ac4e1429357db855.
Original artifact ID 16586405482, original downloaded ZIP SHA256
cdb5d0b873ead29d3dd208e01b2f321a02cdf0c03cdf9e98cb0f88c636a75202.

| Mode | Direct | Scalar | v3 receiver | v4 texture receiver |
|---|---:|---:|---:|---:|
| ordinary-host | 0 | 8 | 0 | 0 |
| upload-v5 | 0 | 8 | 0 | 0 |
| merged-v5 | 0 | 8 | 0 | 0 |
| inplace-v5 | 0 | 8 | 0 | 0 |
| direct-draw-upload-v5 | 8 | 0 | 8 | 0 |
| texture-scalar-upload-v5 | 0 | 8 | 0 | 0 |
| texture-v4-upload-v5 | 8 | 0 | 0 | 8 |

Each of the seven modes performs four Draws before and four Draws after
the actual x64 Host Reset. Nontexture modes share 8 distinct full-frame
pixel hashes. Both textured modes also match each other in all 8
cycles but differ from the corresponding nontextured pixels, so the
test would detect a missing texture. Every frame reports 4,753
colored pixels and 19 original dynamic VB/IB Unlocks.

Independent S4 archive CI #48908628169 SUCCESS; actual original seven-mode artifact was downloaded and 10 original-data tests ran (1 unmodified acceptance + 9 deliberate mutations). Audit output artifact ID 16588400115.

S4 audit script scripts/s4_m74_texture_audit.py independently
recomputes raw M73 Direct/Scalar handler counts and M71 actual v3
receiver consumption versus M74 true texture-v4 receiver markers;
it rejects a v4 result mislabeled as v3, unintentional Scalar
fallback, bad source session/build identities, missed Reset or
per-frame pixel corruption. CI takes only the original run artifact
and does NOT rebuild custom DXVK:
.github/workflows/ipc-3-s4-m74-raw-texture-audit.yml.
Tests run mutation attacks against the real ZIP, not a generated fake.

## M75 real shutdown route counters

M-owned actual synthetic CI:
https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48905949353
Source 4bed9507d4a6f3ff4d32791a02115f19b6c1d32d.
Original artifact ID 16585588875,
SHA256 5dbbef99590a33fe816705e17348d15d59ae7fe75ae838ead441b844005c537d.

Independent S4 re-audit:
https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908351471
SUCCESS. Output artifact 16586984104.
Real M75 shutdown summary and M73 actual per-Draw Host counts matched
across five independent sessions: four modes had 8 Scalar/0 Direct,
the v3 Direct mode 0 Scalar/8 Direct. Eight Reset frame hashes,
first UID 43 / last UID 336, no UID duplication, no device aliasing,
correct x86/x64 process PID and original build ID. Twelve real-artifact tests (one unmodified acceptance plus eleven
negative mutations) passed.

## What is still NOT measured

- Neither M74 nor M75 synthetic CI measures L4D2 physically presented
  frame p99, >50ms long-frame rate, input latency, GPU completion or
  Client x86 available address-space low-water mark.
- Both engineering correctness runs explicitly enable M73 per-Draw
  text logs. They MUST NOT be reinterpreted as an optimized-timing
  trace.
- M75 archive contains only observer summary ON. There is no matched
  summary OFF trial, and M75 summary OFF itself retains minimal atomic
  Draw counters. Thus the full counter overhead relative to a
  no-counter build is currently UNKNOWN, not zero.
- M74 seven-mode fixture demonstrates one non-null texture and v4
  direct Draw path. It does not prove full real-game flashlight,
  shader constants, StateBlock, multiple texture stages or all
  adversarial model geometry.
- Main previously created a matched M76 candidate ZIP for v3/v5.
  M74 and M75 are distinct research-source SHAs; combining their
  individual successful logs does not create a new match-tested
  M76 game candidate with integrated v4 and Host observer.

## Highest priority next handoff

M must create one matched experimental executable/package with the
verified renderer and M75 real Host route receipt, then S4 checks:
same binary build/graphics/client/host/DXVK and real executed route,
independently captured physically presented frame samples, 5+
alternating AB/BA pairs, 3+ same-version A/A noise pairs, 3+ observer
ON/OFF timing calibration pairs, stable route ratios and sample-loss
accounting. Every missing key stage remains null, not zero. Genuine
high-pressure P99 >=20% and long-frame-per-minute >=30% improvement
are engineering targets, not yet proven results.

S4 branch research/ipc3-s4-evidence-harness, PR #25 remains draft.
No shared Host, Client, DXVK ABI or release modification by S4.


## Independent green does not override the M74 combined-integration failure

The M-owned integration branch's second combined seven-mode
test [#48906128295](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906128295)
failed despite the original standalone M74 seven-mode result being green.
S4 independently examined that failed job's artifact ID 16586968144;
original ZIP SHA256
784fde4a53baa53f4a2de5ce0c237abb7c765583978d0e662d2bd990b0abedf8.

The first c66-process-evidence five-mode series had succeeded in the same
workflow. Its subsequent c74-process-evidence ordinary-host (the FIRST
mode of the second series) exited before any Draw or texture command.
The x64 Host loaded its custom d3d9vk_x64.dll, then took a 0xc0000005
execution access violation at RIP=0, before the original log emitted
"D3D9 interface object creation succeeded". The x86 Client reported
CreateDevice HRESULT 0x88760868. Host's own exception report said
there was no active Bridge command on the faulting thread.

Consequently, this failed CI is an integrated Host D3D9 bootstrap
failure, not observed v4 SetTexture/Draw parity failure. There is
**NO green M74 combined-integration gate** from this run. The root
cause remains unproven (e.g. later-in-job resource/lifecycle effects
versus a difference between first-series and second-series startup).
S4 posted the original-artifact evidence and an isolation plan to M in
engineering issue #20; M owns all runtime corrections and retries.

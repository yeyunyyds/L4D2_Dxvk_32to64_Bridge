# S4 · M77 genuine combined seven-mode source and field package acceptance

**Independent status:** S4 actual-artifact provenance, real Host routes,
PE architecture and exact single-build A/B package checks PASS in
[GitHub CI #48911729200](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48911729200).
This is **not** validation of L4D2 gameplay, real FPS or frametime improvements.

**Execution charter:** Remote-DXVK 2.0, blob
fa736a3f0573ddff3859efc27d78abd5c29d1c2e.

## Original sources, NOT re-generated code fixtures

- M77 M engineering joint x86 Client→x64 Host→custom DXVK seven-mode CI:
  [#48909229849](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48909229849),
  source SHA 5350dbb9b7fff8bc40c12d20d2910e88c64a3323.
- Original process evidence artifact:
  c66-ACTUAL-152-TO-16-VB-IB-DXVK-RESET-48909229849, ID
  16587667633, independently downloaded artifact ZIP SHA256
  3bb53437e1e7cac74d0c5502b9d3af83cbc277571eb4bf822b857af8a3dc9351.
- Separately produced matched M77 experimental package artifact:
  M77-INSTRUMENTED-REMOTE-DXVK-EXPERIMENT-48909229849, ID
  16587392925, separately downloaded artifact ZIP SHA256
  03349616c6c2fad670f54e55363eec92906fb5edb9420c4f4dbae16417cc1ecd.
- Nested M77 game-candidate ZIP SHA256:
  3f3adc105781165768b3e11b155abd7e27b06a22180f35380390b6e6b920cf10.
- Original C66 seven-mode evidence JSON SHA256:
  2720f56486b7f92e6b982ef5d83ca8eac795f6ddc1b7623efb5c5e42858ad403.
  **Independently matches** the package BUILD-INFO seven_mode_evidence_sha256.
- Actual Bridge build ID:
  ldb-pscs-c53-host+80d099e39cc80b91.
- Real x64 customized DXVK SHA256:
  94d1c295f90a1bbcc7bdb97216e594aa91a7a3bcb9d0cdede7e74de664628f0f.

## Same *real* process result and bounded M75 observation

| Actual x86→x64→DXVK test mode | Direct Draw | Native Scalar Draw | UID envelope | Reset |
|---|---:|---:|---|---:|
| ordinary-host | 0 | 8 | 43–336 | 1 |
| upload-v5 | 0 | 8 | 43–336 | 1 |
| merged-v5 | 0 | 8 | 43–336 | 1 |
| inplace-v5 | 0 | 8 | 43–336 | 1 |
| direct-draw-upload-v5 | 8 | 0 | 43–336 | 1 |
| texture-scalar-upload-v5 | 0 | 8 | 53–402 | 1 |
| texture-v4-upload-v5 | 8 | 0 | 53–402 | 1 |

No generic scalar Draw; 0 reported duplicate/out-of-order Draw UIDs;
0 mixed-device receipts; all Reset epoch lists [0,1]; five ordinary
and two textured routes each produce 8 distinct full-frame source
hashes. The two textured variants are byte-identical in all 8 pixel
hashes and the five original nontexture modes likewise match all 8;
textured hash values differ from untextured values in all cycles.

M75 shutdown summary occurs exactly once per Host session, and its
executed Direct and Native Scalar counts match independently parsed
M73 raw Host handler tokens and independent customized DXVK v3/v4
receiver consumption. Every original Host PID matches session-info;
x86 and x64 have matched Bridge build ID and proper bitness.
The v4 direct Draw cannot be falsely counted as v3 receiver execution.

## Independent package cross-archive verification

Implemented as S4-only standalone code:

- scripts/s4_m77_joint_package_audit.py — recomputes original Host
  execution evidence against package route attestation (not a copy
  of M's packager gate). Validates original CI SHA, source build SHA,
  actual C66 evidence JSON SHA and package claim, full-frame hashes,
  unique session identity and exact packaging.
- tests/test_s4_m77_joint_package_audit.py — 15 tests on the two
  **actual** original artifact ZIPs; negative mutations include
  duplicated/falsified Host Direct/Scalar evidence, v3/v4 receiver
  substitution, UID drift, source-build mismatch, PE corruption,
  M77 actual route evidence changes, diagnostics unexpectedly ON and
  invalid AB mode isolation. Mutations of inner package JSON also
  mutate its external sidecars so deeper checks are not bypassed
  by an earlier trivial sidecar mismatch.
- .github/workflows/ipc-3-s4-m77-joint-archive-audit.yml —
  fast, runs only on S4 code changes or manual dispatch, downloads
  **both** genuine M77 artifacts from the same exact main CI and
  rewraps original bytes without needing any custom DXVK rebuild.
  It independently verifies nested PE machine types:
  x86 proxy+32-bit Host, x64 Host and customized DXVK, exact file
  SHA256, DXVK v3/v4/v5 exports, packaged M75 independent review
  scripts, matching outer/inner BUILD-INFO/profile/Host receipt JSON.

The package's A/B plan keeps identical real PEs and bridge.conf.
Modes are compat (C51=0,v5=0), scalar-v5 (C51=0,v5=1),
direct-v3-v5 (C51=1,v5=1), and a *separately selected*
texture-v4-v5 (C51=1,v5=1,M74v4=1). Host M73 per-Draw proof
and API Wait diagnostics are OFF in the supplied game test profiles,
not silently toggled between A and B. Host M75 expanded shutdown
receipt is ON, and independent S4 field analyzers are bundled.

## Crucial limits and next practical milestone

M77 CI exercises 8 synthetic Draws per test mode, using per-Draw
M73 verbose proof logs to verify functional correctness. This is
**not** a low-overhead timing run. Package flags for future gameplay
timing are checked, but game processes have not run under them in a
measured L4D2 high-pressure scene; launch flag inheritance may fail.
The user has not supplied actual game frame samples.

All reported gameplay P50/P95/P99, >50ms/min, input-lag proxy,
x86 virtual-address low-water mark, GPU completion and absolute M75
observer cost remain **unknown**. Summary OFF still executes the
minimal per-Draw M75 atomic counters. Summary-ON/OFF A/A alone
cannot establish the overhead relative to a build with no counter
instrumentation; treat that residual cost as unknown, not zero.

Next M-owned task is a **single** consolidated M77 actual-game
experiment package (the now-proven candidate), and bounded source
telemetry where justified. One unified user run sequence:
empty → high-pressure flashlight OFF → high-pressure flashlight ON.
For a quantitative result, capture independently physically presented
frame timing and actual original Host shutdown log for ≥5 alternating
AB/BA runs, ≥3 same-version A/A noise pairs and ≥3 observer-on/off
calibration pairs. Before claiming acceleration, the S4
m75_review.py must authenticate Host route changes and check
sample loss/scene identity/graphics equality; there is no valid
performance claim from renderer fixture-only CI.

S4 never modifies main runtime, Host/Client ABI, release defaults
or original game assets. Draft review PR #25 remains open.

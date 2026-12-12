# S4 independent acceptance: M90 genuine M88 quiet-v4 research and real field limits

**New P0 task:** [central S4 issue #24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24#issuecomment-7650167844).
S4 retains independent source/real Host artifact review and single-module
handoff to M. This document does not authorize release or a claimed game gain.

## Source-locked original real Windows proof

Actual Windows x86 Client / x64 Host / official DXVK 2.6.1 source:

- M88 original paired real CI: #48964009832, source SHA
  19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d,
  original artifact #16612113843.
- M90 finished game packaging CI: #48964711709, original research
  package artifact #16613191354, embedded
  M90-ONE-MATCHED-DXVK261-RESEARCH-ONLY.zip.
- Official DXVK custom DLL actual SHA256:
  21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86.
- Original M90 outer ZIP SHA256:
  a309d10d96335da9a310b6acaa1cecc2518f7858a9e8365a5157d492c2d17a20.
  Original embedded M90 research game ZIP SHA256:
  f3246e7e8fbf2312119135060be6c96ae8df5e9d8c354376349ddb9e06c74585.
- Original M90 file manifest enumerates 18 payload files and
  one source manifest; all 18 original source hashes and all four
  original game PE bytes match the genuine M88 run. Its ready
  default bridge.conf is original A; C differs only in the
  experimental.m78Profile field.

The independently reopened M88 source artifacts contain THREE real
Windows x86→x64→custom DXVK paired fixture processes. Original M75
Host executed Draw totals: A native_scalar=8/direct=0;
C-v4 direct=8/native_scalar=0; C-v5 direct=8/native_scalar=0.
Original M85 post-success receiver provenance: C-v4=4+4 actual
v4 Draws across one real Reset, C-v5=4+4 v5, A no Direct
subtype. All three modes have 8 exact same full-frame pixels,
unique Host sessions, actual Reset epochs, and no duplicate Draw
UID/device conflicts.

**M88's removed catastrophic hot logger is absent in all THREE
actual fixture Host logs:** zero
M74_REAL_HOST_(PRE|POST)_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED lines.
The prior actual M86 C user-game trace showed 1,115,489 such
synchronous Host lines (~89 MB) over 183 seconds. This is
specific original real-game evidence for a plausible
performance confound, but does NOT itself prove M90 game FPS improved.

## Measurement overhead and route caveats

| Observer / side effect | M90 A/C timed source state | Proven timing overhead |
|---|---|---|
| M74 synchronous per Draw logger | Removed from M88 compiled Host source, zero in actual M88 full-pixel fixture | No original game recovery figure |
| M73 per Draw route proof | Requires Host environment LDB_M73_ROUTE_PROOF=1; intentionally emitted in selected M88 fixture modes | Must be physically absent from real timed game Host log; bridge.conf alone does not control this env |
| M85 true successful versioned Direct counter | experimental.m85RouteAudit=False for both timed A and C | Counter OFF for A/C, but exact residual branch cost unmeasured |
| M84 S3 staging and UP diagnostics | experimental.m84S3Telemetry=False for timed A/C | Observer OFF; overhead of disabled hook not independently calibrated |
| M75 executed coarse route counter | Minimal x64 Host per-Draw count **always active** even when expanded session summary OFF | CPU overhead **UNKNOWN**; cannot be disabled by an existing M90 config key |
| API Wait, API/Command text, memory diagnostics | False in both original A/C configs | Configuration OFF verified; extra process environment and plugin traces still need real captured logs |
| M85 typed v4 source in timed C | OFF in both original timed A/C profiles | Actual timed C v4 executed subtype not independently attested; M75 Direct can also mean v3 |

The last issue is material: the original packaged
C-Shader-v5-evidence profile is NOT a valid substitute
for proving isolated C texture-v4, because it also enables
Shader-v5. S4's optional measurement-only overlay supplies
a fourth C-v4-evidence config which is byte-identical
to C except experimental.m85RouteAudit=True, with
Shader-v5=False and S3=False. That is a separate
diagnostic sampling run and must NOT be substituted as
the normal C timed condition. If M supplies a true bounded
versioned receiver receipt from an unchanged timed C run,
reuse it rather than request a second game test.

## S4 directly integrable official261 deliverable

Independent source:
scripts/s4_m90_independent_field_audit.py

Real-original-artifact adversarial regression:
tests/test_s4_m90_independent_field_audit.py

One-piece real M90 game packager (copies ALL original
game bytes, emits a complete new SHA manifest, also
creates standalone measurement-only import ZIP):
scripts/s4_m90_ready_package.py

Integration tests:
tests/test_s4_m90_ready_package.py

Actual original-artifact and native Windows CI:
.github/workflows/ipc-3-s4-m90-independent.yml
.github/workflows/ipc-3-s4-m90-direct-field.yml

Direct module usage and actual original PresentMon
P99, average displayed FPS, slowest 1% Low and >50ms/min
per scene are documented in
docs/IPC-3.0-S4-M90-DIRECT-FIELD.md.

No S4 process launches a game, modifies a renderer,
inserts high-frequency on-Draw logging or changes
the S1/S3 DXVK receiver. Actual game performance,
noise A/A, paired AB/BA, ETW loss and selected-v4
game execution remain separate evidence gates.
This is source-locked research and ready-to-integrate
measurement support, NOT a stable release.

## P0 next field acceptance checklist

M keeps the already prepared official261 M90 same-PE
research game package for the next short matched
A/C empty→crowd flashlight off→on screening.
S4 only requires existing original log and raw
PresentMon CSV + exact scene times and client PID.

If timed C produces per-Draw M74 or M73 lines,
a config/Host source mismatch, nonzero loss,
unmatched scene workload, or no truthful actual
route, return INSUFFICIENT_EVIDENCE. Do not synthesize
missing FPS data or declare a 28fps high-pressure fix.
The first screening is a diagnostic, not
an ABBA-confirmed performance result. If A/C look
meaningfully different, use the existing M75
5-pair confirmation/3 AA/3 observer calibration
instead of designing another measurement format.

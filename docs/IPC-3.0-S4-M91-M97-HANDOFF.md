# S4 M91 / M97: real M90 field report matrix and next acceptance

2026-12-12 P0 central S4 task #24, Remote-DXVK plan 2.0.
Source: M issue #53 original real user-game log analyses, comments
7650331222 and 7650423147. S4 did NOT have the original raw
ZIP bytes in this branch. The validated input is the authored
M findings, not a rerun or newly S4-verified original Host trace.

## Source coverage and original results

M90 C profile, session 5bc02b8e-5c84-4f88-a0ca-02ddab0f0a4a,
Client PID 24888, Host PID 25912, build ID
ldb-pscs-c53-host+1f5d9b3893edf05b.
User approximate FPS empty/off/on: 177/46/33.
M Host M75 Direct 28,590,632, NativeScalar 0,
GenericScalar 108,559, total executed 28,699,191,
duplicate UID 0, Reset 1. Shader-v5 OFF.
Real original C Host log 15,419B / 163 lines; zero M74
per-Draw spam. M85 versioned Direct receipt OFF in timed
game. Thus true game v4-specific executed Draw count is
UNKNOWN, even though Host Direct is established.

M90 C+Shader-v5, session cf32e3d5-340a-4afe-bd14-86947f485246,
Client PID 26528, Host PID 19044, SAME M90 build.
User approximate FPS empty/off/on: 201/51/37.
Actual M80 v5 Host aggregate: 10,162,305 batches,
25,347,883 constant records, 11,194,597 direct Draws.
M75 Host Direct 20,198,034, NativeScalar 0,
GenericScalar 7,514, total executed 20,205,548,
duplicate UID 0, Reset 1, epochs 0/1.
The remainder 9,003,437 Direct Draws is NOT evidence
of typed-v4 execution: leave unidentified. Zero M74
hot-loop log lines, Host log 15,704B / 166 lines.

Historical A approximate 200/50/34 is from earlier
tests, but not an independently source-identified
M90 same-binary A/A control. A map-entry abnormality
is separately tracked. Therefore comparing screenshot
FPS across those records is NOT an accepted performance
test or P99/long-frame result.

M90 C also had a post-Host-shutdown Client execute AV
0xc0000005 at 0x000104b0, return frames around
necola.dll+0x1512d1 / +0x1513b3. This does NOT attribute
root cause to that module, Bridge, or DXVK.
C+v5 session reported clean shutdown; one clean session
does not cure the intermittent C teardown risk.
Both M90 C/v5 original logs show nonfatal DXT1 1x1
CreateTexture failure hresult=0x8876086c.
Keep compatibility and stability separate from FPS.

The M88 source-locked real CI and both game reports
contain zero catastrophic M74 per-Draw text messages,
compared with 1,115,489 M74 lines (~89MB) in the old
M86 C run. This establishes removal of synchronous
hot logging and is consistent with observed gross FPS
recovery; exact displayed P99 gains remain UNMEASURED.

## Runnable machine-readable S4 deliverable

- docs/IPC-3.0-S4-M91-EXISTING-EVIDENCE.json:
  source-bounded M original report facts with session
  GUID/PID/route and null fields for unavailable raw ZIP
  SHA, native shown-frame P99/1% Low and A/A baseline.
- scripts/s4_m91_field_evidence.py:
  validate original M report; generate source matrix,
  distinguish true v5 aggregate vs unidentified Direct,
  require original Host receipt before claiming S4 direct
  re-corroboration; emit M97 pre-registered protocol.
- tests/test_s4_m91_field_evidence.py:
  fail closed if stale historical A is rebranded as M90,
  route/v5 counters inconsistent, bogus PresentMon source,
  identity duplicates, or unsupported performance claims.
- .github/workflows/ipc-3-s4-m91-evidence.yml:
  Ubuntu and Windows source matrix/preregistration CI.
- scripts/s4_m90_ready_package.py:
  now embeds measurement/s4_m91.py, original issue53
  observation index, generated M91 matrix, and generated
  M97 protocol in the same source-locked official261
  M90 ZIP or independent import-only S4 module.
  Native Client/Host/DXVK and original bridge.conf
  are byte-for-byte unchanged.

Invocations after extracting M90+S4 research ZIP:

    py -3 measurement/s4_m91.py matrix --index measurement/S4-M91-EXISTING-ISSUE53-OBSERVATIONS.json --out S4-M91-REPORT.json

    py -3 measurement/s4_m91.py preregister --index measurement/S4-M91-EXISTING-ISSUE53-OBSERVATIONS.json --out S4-M97-REGISTER.json

If M later provides the EXISTING original Host bytes for
a listed session (no new game run required):

    py -3 measurement/s4_m91.py corroborate --index measurement/S4-M91-EXISTING-ISSUE53-OBSERVATIONS.json --session-id 5bc02b8e-5c84-4f88-a0ca-02ddab0f0a4a --mode C --host-log original-C-bridge-host-x64.log --out S4-M91-C-HOST.json

Unknown or mismatched original sessions are REFUSED.
M85 or M84 diagnostic capture is not timing-eligible,
even with zero M74 lines. Existing support issue #58
implemented verified gates for partial v4 source counts
and diagnosis contamination. Never take an M75 Direct
count as automatically executed texture v4.

## M97 next unified real-game protocol (pre-registered)

Follow the exact machine-readable plan inside
measurement/S4-M97-PREREGISTERED-TEST.json.
One M-owned matched experiment run, NOT independent
subnode installations or stale M86 repeats:

1. First, separate M91 stability findings: A map-entry,
   C execute AV and DXT1 compatibility. Do not mix
   stability changes with a performance treatment.
2. Calibrate three same-source A/A noise pairs.
3. Following central 2026-12-12 11:43Z decision,
   DO NOT test M89, M93 or M94 runtime variants:
   all three are stopped/no-go. Keep M90 unchanged.
4. After validating PresentMon physical displayed-frame
   source/PID/SwapChain and sample loss, run five
   balanced AB/BA same-build M90 A vs C+Shader-v5
   matched trials. Focus on crowd with flashlight ON.
5. Only if useful for attribution, run matching C vs
   C+Shader-v5; do not require another separate test
   series just to repeat an approximate FPS pilot.

Require real original PresentMon screen-residence
DisplayedTime/MsBetweenDisplayChange, no sample loss,
explicit empty/off/on boundaries, ten-second warmup,
at least 60s measured per section, Host process/UID/
Reset/actual route receipts, exact same binary DXVK
source SHA and matched graphics/scene settings.
Use S4 M75 existing full ABBA + A/A + observer
calibration rather than invent a new measurement
format. Performance goals: pressure-on P99 lower
20%, over50ms/min lower 30%, empty-scene regression
no worse than 3%, and paired direction >=80%.
Those are UNMET OR UNKNOWN targets, not a current result.

Report outcome as acceptable, insufficient evidence,
or rollback. With no actual physically displayed
frame series, performance verdict MUST remain
insufficient evidence.

Stable main, public release and current M90 runtime
are not modified by these measurement-only tools.

# S4 M90 — direct original DXVK 2.6.1 A/C field integration

**Goal:** One real M90 game-test package with S4 independent analysis already
included. Do not install a different version just for S4. M owns game
packaging, launch, user acceptance and true A/C timing. S4 owns original
file/Host/PresentMon provenance and performance/noise verdict.

The **source-locked original M90 research candidate** comes from
[real Windows M90 CI #48964711709](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964711709),
which directly reuses all four native x86/x64 Bridge/DXVK binaries
already accepted in [M88 real paired CI #48964009832](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48964009832).
Exact original source commit: 19ba6bd261cfdb4b1364b2c1bf1c7a13a6b8345d.
Exact official DXVK261 DLL SHA256:
21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86.
This is NOT historical M79 DXVK 3.2.1; never transplant its Host/DLL.

The S4 directly importable package is built automatically from the TWO
unchanged genuine Actions artifacts. It includes this ready field script
as measurement/s4_m90.py, an optional **C-v4-evidence.conf** derived
byte-for-byte from the timed C profile except ONE line,
experimental.m85RouteAudit = True, and this guide.
No changes to original M90 A/C configs, binaries or bridge.conf.
Both package and module contain a full content SHA256 manifest.

## What the original M88/M90 test actually proves

- Three genuine x86 Client → x64 Host → customized official DXVK 2.6.1
  source-paired fixture runs: A=8 NativeScalar, C=8 actual versioned v4
  Draws, C-Shader-v5=8 actual v5 Draws, Reset=1 and same eight true
  full-frame pixel hashes per mode, no UID/device mismatches.
- The M88 genuine Host logs emit **ZERO M74 synchronous per-Draw
  marker lines** after code removal. Their original M73 opt-in proof
  emits per-Draw lines in two of the synthetic modes. Those fixture
  lines must NOT be carried into game timing; unlike M74, M73 proof
  is explicitly gated by Host environment LDB_M73_ROUTE_PROOF=1 and
  cannot be proven OFF by inspecting bridge.conf alone.
- The actual unmodified M90 A and C config files differ ONLY in
  experimental.m78Profile. All API Wait and high-frequency API/command
  text logging are OFF. M84 S3 and M85 typed route audits are OFF.
  M75 minimal executed route counting continues per Draw in the x64
  Host even when its expanded summary is OFF. No A/A overhead number
  exists for this always-on counting; report UNKNOWN.
- Crucial: M85_NATIVE_RECEIVER_ROUTE_SESSION records actual v4 subtype
  only when M85 route audit is explicitly enabled.
  On normal C timed game config it is OFF. An M75 Direct total is real
  execution but cannot alone distinguish v3 resource Draw from the
  distinct v4 texture receiver. A true C timed game route classification
  stays **Direct/coarse/unattributed**, unless an independently
  linked bounded proof exists. The optional C-v4-evidence config
  enables M85 with Shader-v5=False, so a separate *diagnostic* game
  session can verify actual v4. This opt-in changes the observation
  cost and is NOT the timed C result. Avoid another game run if M can
  supply a versioned bounded v4 receipt for its existing timed C.
- Real M86 before this fix had C-mode ~1,115,489 M74 synchronous Draw
  log lines (~89 MB over 183 s) and ~5 FPS in its high-pressure
  flashlight-ON scene, vs A ~34 FPS. M88 removing hot logging is
  necessary, NOT evidence that the user's actual FPS recovered.

## M / user: use the same unified test

Prefer the already-prepared M90 game ZIP shipped by M, with
one S4 measurement-only overlay included by the M packaging workflow.
Do not separately copy any DLL. With M90 installed to its isolated
experimental game directory (VAC insecure only), fully exit game/Host
before replacing the complete bridge.conf with one named profile:

- **A** = original scalar baseline; Shader v5 FALSE; all expensive
  observers off.
- **C** = original v4 Direct candidate; Shader v5 FALSE; all expensive
  observers off. Same binary set as A and only the conf profile changed.
- **C-v4-evidence** (OPTIONAL) = identical C except M85 typed route
  counting ON; it verifies executed v4 in this diagnostic session,
  not timings and not automatically a substitute for C's real route.
- C-Shader-v5 and C-Shader-v5-evidence: deferred until A/C accepted;
  different treatment variable, do not mix their FPS into A/C.

For a short initial screening, use the same map, view/model/flashlight
conditions with existing M setup and original PresentMon collector,
capture one A and one C sequentially, each with empty →
crowd flashlight OFF → flashlight ON, and note precise scene change
timestamps. **A 1-minute-per-scene minimum** after 10s warmup
is required by the currently embedded S4 importer.
No separate S4 run/install is required. Preserve actual
original Client+Host logs, original PresentMon CSV, scene bounds,
game PID/swapchain, driver, game version and source SHA.

**Post-game one-run source review** from the extracted M90
measurement directory; the script does not launch the game:

    py -3 measurement/s4_m90.py one-run \
      --host-log "existing-Host.log" --mode A \
      --original-presentmon "A-original-PresentMon.csv" \
      --scenes "A-original-boundaries.json" \
      --client-pid <ACTUAL_CLIENT_PID> \
      --out "S4-M90-A-original-evidence"

Repeat this one command for C only if its original
CSV/Host exists. The original raw files are copied unchanged
into one SHA-bounded output directory. It produces a true displayed
frame P50/P95/P99, rate of >50 ms frames per displayed minute,
average FPS and slowest-1%-frame **1% Low FPS** for each original scene.
These are descriptive *within-run* metrics; they are NOT proof
of improvement, because a paired A/C and observer A/A/noise
protocol is still required. The log checker immediately rejects
false mode/Host identity, missing UID counts, and classifies
M73/M74 per-Draw markers as timing contamination.

If original PresentMon is unavailable, omit its flags and collect
actual Host route receipt only. **Never reconstruct P99 or 1% Low
from an in-game FPS overlay.** If true collector ETW loss was
not proven zero or rows are missing, mark the conclusion
evidence insufficient even if the numbers look good.

For direct independent Host route audit on an original log:

    py -3 measurement/s4_m90.py check-host \
      --host-log "C-original-Host.log" --mode C \
      --out "S4-C-Host-route.json"

For the true opt-in isolated native-v4 diagnosis (only if genuinely
run under the included C-v4-evidence.conf, AFTER a full restart):

    py -3 measurement/s4_m90.py check-host \
      --host-log "C-v4-original-Host.log" --mode C-v4-evidence \
      --out "S4-C-v4-verified.json"

Here only M85 actual *successful* versioned receiver counts and
matching M75 Host session/PID can prove v4. Do not infer the
same v4 receiver from operator setting or coarse Direct totals.

## Production performance adjudication remains separate

After initial screening, reuse S4's genuine M75 AB/BA reviewer,
matched five pairs, three same-binary A/A noise pairs, three
observer ON/OFF calibrations (when possible), and stable baseline.
Require exact same displayed metric semantics and collector versions,
source SHA, gameplay workload, warmed durations, no ETW loss,
actual game route, no per-Draw logs, and no changed FPS limit.

The performance goals remain high-pressure flashlight ON
P99 reduction ≥20%, >50ms/min reduction ≥30% and ordinary
scene regression ≤3% relative to the chosen matched controls.
Do not promote any CI synthetic fixture or one-run
screening to those outcomes.

**One-click M90-S4 package verification**, shipped in the
S4 READY artifact:

    py -3 scripts/s4_m90_ready_package.py verify \
      --full S4-M90-ONE-PIECE-READY.zip \
      --module S4-M90-DIRECT-IMPORT-MODULE.zip

The completed package contains original M90 research
game files without any byte modifications, including
original bridge.conf and four M90 experiment configs,
plus S4 source-locked measurement-only components.
The original user-game FPS and Client hang status remain unknown.

### Interpreting the Host timing screen

The field reviewer sets `original_game_log_clean_for_time_comparison` to
false for C-v4-evidence and for any Host log containing M84 S3 diagnostics
or an M85 receiver record, even if the operator labels the run C.
A true result only clears this log screen. It cannot establish display
timing, observer overhead or a speedup.

For C-v4-evidence, compare `M85_verified_v4_draws` with
`M85_direct_draws_not_attributed_to_v4`. A positive remainder leaves
those Direct draws unclassified. Both fields are null for timed C.

# S4 / M75 — Remote-DXVK plan 2.0 independent evidence contract

This handoff is based on the integration-branch execution plan 2.0, blob
fa736a3f0573ddff3859efc27d78abd5c29d1c2e, checked 2026-12-11.
Latest plan lives at docs/IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md in
experimental/ipc-3.0-pscs. A changed plan SHA requires fresh S4 review.

Owner: S4 on research/ipc3-s4-evidence-harness. Integration owner: M.
S4 does NOT change the shared Host entry, Client hooks, renderer ABI, release,
or main's experimental integration CI. S4 delivers an independent benchmark
adjudicator and requests low-cost telemetry from M.

## Corrected preexisting S4 real pressure CI

The original S4 real x86/x64 CI #48895655218 failed in the build, before
launch, because old pinned M73 SHA 31ebe6a placed Host-only route markers
in x86-compiled shared code (C2065 undefined symbols). It was NOT an
actual Draw/Reset/pixel failure. Main later fixed the x86 guard and then
counted the scalar Native callback as well as the generic handler.

S4 real pressure one-shot workflow now pins main SHA
53317c41248d9a318ab1c8bf94661a13152e5d5b, instead of 31ebe6a.
Its corrected exact-build real 3-mode x86→x64→custom-DXVK CI
#48901663240 **SUCCEEDED** (4 cycles × 16 Draws, middle Reset, matching
full-frame hashes and actual Host Direct/Scalar receipts). Its own output
explicitly said performance=inconclusive. Plan 2.0 now tags all verbose
S4-pressure timing as route_and_pixel_diagnostic_only regardless of
apparent QPC ratios. Never confuse either correctness or earlier
compiler failure with a measured game performance change.

## M75 measurement must NOT change the route being measured

Use two explicitly independent modes.

1. Functional/route proof: M73 detailed logs and expensive diagnostics are
   acceptable for correctness of receiver, native scalar, generic scalar,
   UID and Reset. Do not use these runs as frame-time performance samples.
2. Performance capture: Host API Wait diagnostics OFF, per-Draw text logging
   OFF, stable Client/Host/device session, compact counters and a real
   external presented-frame timing source. Present() callback interval is
   only a proxy and must not be called displayed frametime.

M should add an isolated, disabled-by-default bounded session summary of
EXECUTED Draw routes (direct/native_scalar/generic_scalar, total, duplicate
UID count and Reset epochs), emitted once at the end of the session, not one
text line per Draw. Emission and summary collection must not enter or alter
the submission path. This is a proposed M integration contract; S4 has NOT
implemented the instrumentation in the runtime.

Run an observer OFF vs summary-on A/A calibration to measure the observer
overhead and prove the execution route mix did not change. The always
available minimal route receipt is required even for observer OFF; if M
cannot implement that, route equivalence for observer OFF is unverified
and a positive performance verdict must be withheld.

## Review implementation and input

Standalone independent consumer: scripts/m75_review.py
Output: machine-readable ldb.m75.review.v1 JSON and one-page Markdown.
CI: .github/workflows/ipc-3-s4-m75-review.yml.
Unit-test fixtures are synthetic refusal controls, NOT game data.
Independently parse original x64 Host log with scripts/m75_host_attest.py
before treating session route as attested. A manually entered manifest
counter is insufficient.

Call:
  python scripts/m75_review.py --manifest capture/manifest.json
    --out-json capture/m75-results.json
    --out-md capture/m75-one-page.md

The input manifest is JSON with these properties:
- schema = ldb.m75.input.v1
- plan_version = 2.0, plan_sha = fa736a3f0573ddff3859efc27d78abd5c29d1c2e
- primary_metric = displayed_p99_and_gt50ms_per_minute
- expected_route_class = {"A":"scalar","B":"direct"} for a direct-path
  experiment, or truthful A/B route classes for the feature under test
- runs: array of original run receipt objects.

Each run receipt requires:
- id, pair (e.g. p1,p2,p3,p4,p5), position (1,2), variant (A,B);
- purpose = treatment, calibration or noise; observer_mode = summary or off;
- For a PresentMon source, provide presentmon_raw_csv and
  presentmon_provenance paths relative to this manifest, in addition to
  the standardized samples_csv. scripts/m75_presentmon_import.py generates
  the latter two artifacts from the *actual original* PresentMon CSV,
  using DisplayedTime or MsBetweenDisplayChange only; it NEVER infers
  displayed frame durations from MsBetweenPresents or FrameTime.
  The reviewer independently reopens both original and converted files,
  verifies both SHA256 digests and actual Client PID, and checks
  recorded drops, ETW event-loss status and source screen-time metric.
  No original display-tracked source means insufficient_evidence, not a
  candidate performance verdict. See docs/IPC-3.0-S4-PRESENTMON-CAPTURE-INGEST.md.
- capture_tool, collector_version and capture_source = presented_frame if
  the collector measures ACTUALLY DISPLAYED frames, otherwise present_api
  which cannot support gameplay conclusions;
- samples_csv path relative to the manifest. CSV columns:
  frame_id,section,frame_us. Scene sections must be contiguous in strict
  empty -> off -> on order, frame_id monotonically increasing.
- Optional host_log path, relative to the manifest, pointing at the exact
  original single-process x64 Host text log that contains one
  M75_ROUTE_SESSION JSON shutdown receipt. When provided, the parser
  independently checks actual backend counts, UID order, Reset generations,
  duplicate-device flags, Host PID, session GUID and observer mode against
  all declared fields, plus selected M76 profile if expected_profile is
  given. No genuine Host log means the review verdict is
  insufficient_evidence, even with otherwise perfect FPS numbers.
- sample_loss_reported integer from the actual collector. Any unexplained
  gap in frame_id increases sample loss, never vanishes.
- package_sha256, conditions_sha256, dxvk_sha256; build_sha; session_id,
  client_pid, host_pid, device_id; same_scene_and_graphics = true.
- api_wait = false; per_draw_text_log = false. In the route object,
  source = bounded_session_summary, integers direct/native_scalar/
  generic_scalar/executed_draws/duplicate_uid_count and reset_epochs=[0].
  A normal game session may have **zero** successful Reset calls; a
  separate synthetically required Reset session uses [0,1]. All received
  Reset epochs must be contiguous, start at zero, and match the genuine
  Host reset_count. Three route counts must sum to executed_draws and
  duplicate_uid_count=0.
  This receipt is not a substitute for M's independent raw UID proof.

For treatment: 5+ alternating pairs, sorted by pair ID:
  p1 AB, p2 BA, p3 AB, p4 BA, p5 AB.
With 10+ pairs, zero-pad IDs for deterministic ordering.
Both A and B use observer_mode=summary.
Target treatment may change route class, but repeated runs of the same
variant must use the same class, same build, graphics and backend.
Only the selected feature may differ, not any non-target component.

For calibration: 3+ separate same-build, same-variant pairs, one
observer_mode=summary and the other =off, with route-class AND route-mix
proportions unchanged within one percentage point.
For noise: 3+ A/A pairs of the identical same-version software,
observer_mode=summary in both.

## Criteria and metrics

- Explicitly discard first 10 measured seconds of EACH segment as warmup;
  require >=60 additional seconds of measured data per phase per run for a
  confirmatory review. Keep original frame CSV digests and every raw sample.
- Compute displayed frame P50, P95, P99, mean displayed FPS, raw >50ms
  frames and long frames per minute. Sample loss >0.5% invalidates a
  confirmatory claim.
- Matched AB/BA comparisons use p99 and long-frame rate; compute independent
  flashlight ON-minus-OFF penalties for A and B, then their difference in
  differences in milliseconds and long frames/minute. Do not add nested
  Client, Host and GPU timing scopes.
- 5+ paired trials, 3+ observer calibration pairs, 3+ same-version repeat
  pairs. If compact counters perturb high-pressure P99 by >3% or the
  observable route mix changes >1%, evidence is insufficient or invalid.
- Engineering target: >=20% lower high-load P99, >=30% fewer >50ms long
  frames per minute, direction stable in >=80% paired trials, gain greater
  than same-version noise, no repeatable >3% ordinary-scene regression.
  Additional GPU timing, input latency and x86 VA regression remain M's
  own integration acceptance responsibility; this checker does not certify
  them without matched data.
- Missing original display CSV and SHA-bound importer receipt, unknown ETW
  lost-event status, insufficient duration, observer drift,
  sample loss or missing A/A noise returns insufficient_evidence. Contradictory
  identities, counter accounting, Reset or graphics/config hashes fail closed.

A positive candidate_for_M76_review is a CANDIDATE for the main integration
and user gameplay reviewer. It is not release permission or a statement
that physically displayed frame times have been independently authenticated
beyond the supplied source's own metadata.

No raw gameplay frame samples or actual M75 low-overhead Host route-summary
artifacts have been received at the time of this handoff. Current S4 CI
demonstrates the analyzer and negative controls only. M must provide the
instrumented paired experimental package; S4 then reviews and compares
the genuine capture before an M76 long-frame conclusion is possible.


## Additional independent mechanism audit: overlapping time spans

scripts/m75_timeline.py consumes externally supplied
ldb.m75.timeline.input.v1 JSON frames with:
- session, device, integer frame/epoch, nullable uid_start/uid_end;
- spans (stage = client_publish, host_consume, dxvk_submit or gpu_execution;
  begin_us, end_us, clock);
- milestones client_published, host_consumed, gpu_completed and displayed,
  each optional as {time_us, clock};
- calibration map of non-QPC clocks with {to:"qpc",scale,offset_us,
  verified:true} ONLY when the external measurement has real proof.
  A manually asserted flag without calibration evidence is not proof.

Use:
  python scripts/m75_timeline.py --in-json actual-timeline.json
    --out-json audited-timeline.json

The output separately records per-clock interval UNION, true temporal
overlap, exclusive interval time, raw nonadditive stage totals and available
milestone-to-milestone latency. It never adds overlapping Client/Host/GPU
spans to infer speedup. Without a proven common clock for GPU and display,
those latencies are JSON null. It checks unique frame IDs within each
session/device/reset epoch and nondecreasing reset generations.

This trace-domain tool is mechanism evidence only. It is NOT a substitute
for the physically presented-frame A/B reviewer above, and S4 has not
installed a timestamp collector into the game or the Host.

The M75 CI validates 12 displayed-frame/adjudicator cases and 12 distinct
clock-domain/interval/UID/Reset cases, all using synthetic rejection
fixtures. Both tools wait for real, provenance-backed input from M; no
unmeasured stage cost is inferred or labelled zero.


## New genuine source/package closure (2026-12-11)

M77 original real seven-mode Host fixture and matched game candidate
CI #48909229849 succeeded. S4 independently re-audited TWO original
artifacts (IDs 16587667633 and 16587392925), same build SHA/source,
actual x86/x64 PE architectures, custom DXVK exports, Host route/Reset/UID
and C66 original readback proof; S4 independent CI #48911729200 SUCCESS.
No actual game P99 or FPS is inferred from these synthetic fixtures.

S4's separate original PresentMon display-time importer and revised M75
adjudicator passed Windows/Linux source CI #48912170406 and combined M75
unit CI #48912199289, respectively. The real M77 package from
#48909229849 bundles an older reviewer snapshot and does **not** contain
this new importer: M must explicitly source-lock it in a later package.


## M77 same-Direct-path attribution hazard (S4 fail-closed)

The current genuine M75 Host route recorder intentionally has three
executed-Draw counters: direct, native_scalar and generic_scalar. The
**direct** counter contains BOTH DXVK v3 resource Draw execution and
DXVK v4 non-null texture Draw execution, which use different exported
native receivers. Even a perfectly source-locked M77 texture-v4-v5
profile switch is NOT evidence that a single texture v4 Draw executed
in the actual game. M75 one-line real game summaries can distinguish
scalar-v5 against direct-v3-v5, but they cannot tell
direct-v3-v5 apart from texture-v4-v5.

The S4 reviewer now fails closed on an A/B pair whose actual Host route
classes are both direct or both scalar. A same-route feature experiment
may be reviewed only after a **separate execution-proven feature
receipt** is added to the measurement contract. The smallest M-owned
instrumentation change for the M77 texture comparison would be
monotonic, bounded counts at the existing successful v3 and v4 DXVK
receiver acknowledgment points, emitted ONCE with the M75 shutdown
summary as distinct executed_v3_draws and executed_v4_texture_draws,
including actual build, Host PID, session, device and Reset provenance.
Do not use process environment variables, Client intent, or per-Draw
text logs as substitutes for actual x64 receiver execution.

Such a new receipt requires separate version/schema and S4 validation
of direct == executed_v3_draws + executed_v4_texture_draws (or
additional explicitly enumerated Direct subclasses) with zero
unclassified Direct Draws before allowing a positive v4-v3 game
performance attribution. This is a proposal, not evidence of an
implemented runtime hook; M owns that engineering change. S4 does not
touch Host/Client render paths or source ABI. The existing ordinary
scalar-vs-direct comparison can proceed using currently accepted M75
route receipts while retaining real-game provenance requirements.

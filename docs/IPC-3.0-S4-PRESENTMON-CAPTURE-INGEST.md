# S4 · M75 actual PresentMon CSV → displayed-frame adjudication input

**Purpose:** eliminate manual conversion and avoid mistakenly treating API
Present intervals as real on-screen frame durations. This is an independent
read-only S4 ingestion tool; it does **not** start an instrumented game,
alter Host/Client/DXVK, replace M77, or claim an FPS benefit.

Source: scripts/m75_presentmon_import.py
Tests: tests/test_m75_presentmon_import.py
CI: .github/workflows/ipc-3-s4-presentmon-import.yml

## Display metrics are not interchangeable

Read original PresentMon raw CSV. Depending on its genuine CSV schema:

| PresentMon metric | What it measures | S4 use |
|---|---|---|
| v2 DisplayedTime | duration an application frame was displayed, NA when not displayed | admissible display-residency sample |
| v1 / v2.3 MsBetweenDisplayChange | interval between successive display changes | admissible display-change interval |
| MsBetweenPresents | interval between app Present calls, not screen display | explicitly REFUSED |
| FrameTime / MsInPresentAPI | source/API cadence or blocking, not independently display cadence | explicitly REFUSED |
| DisplayLatency / MsUntilDisplayed | time until first showing, not frame duration | explicitly REFUSED |
| GPUTime / GPUBusy | GPU execution/busy, not screen duration | explicitly REFUSED |

References: Intel/GameTechDev PresentMon public CsvOutput.cpp CSV headers and
v1-v2 metric generation; PresentMon README-ConsoleApplication (frame metric
definitions and NA semantics), including v2.3.1 display metric reintroduction.

This is an OS ETW-reported display event metric. It should not be called
photodiode-validated physical photon timing. Unsupported PresentMon fields
are not silently filled in.

## Capture one run with three explicit scene markers

Capture **one** original PresentMon CSV per run, fixed real
left4dead2.exe PID and swapchain. Record the raw capture-time points
for the sections in seconds on the same original CSV clock axis:

    {
      "empty_start_s": 0,
      "off_start_s": 75,
      "on_start_s": 150,
      "end_s": 225
    }

Those are **example timestamps, not actual experiment data**. Use the
original clock timestamps you observed; scene boundaries must be strictly
ordered and allow 10-second warmup plus at least 60 seconds each.
The converter cannot infer the actual moment you pressed the flashlight
or altered the zombie scene.

    python scripts/m75_presentmon_import.py \
      --presentmon-csv capture/PresentMon-original.csv \
      --scene-boundaries capture/scene-boundaries.json \
      --process-id 12345 \
      --out-csv capture/m75-displayed-frames.csv \
      --out-receipt capture/m75-original-provenance.json

12345 is a **placeholder** for your actual game ProcessID. The tool
does not guess another process or merge multiple swapchains. If the
raw file has more than one swapchain, pass a truthful
--swapchain 0x... identity from that CSV. Exact original timestamp
columns TimeInSeconds / TimeInMs / CPUStartTimeInSeconds /
CPUStartTimeInMs are supported; QPC tick values without a verified
frequency are refused. If multiple time columns exist, use the
--time-column option naming an allowed original column.

The output frame_id is a monotonic original-row ordinal for the
specific selected swapchain and PID, preserving gaps for raw frames
that were rendered but not displayed. This avoids treating an original
FrameId reset caused by device/level changes as lost screen events.
Dropped/NA rows are **excluded** from display duration measurements
but are **counted as missing/dropped evidence**, not silently treated
as fast frames or zeros.

Original PresentMon input SHA256, standardized CSV output SHA256,
capture PID/swapchain, actual timestamp field, v1/v2 display metric
identity, dropped/NA rows, missing-event counters, original scene
markers, and output row counts are saved to the separate JSON
provenance receipt. Preserve that alongside the original raw CSV.

ETW loss status fields EtwEventsLost / EtwBuffersLost /
OverflowedPresents are checked when available; nonzero reports fail
closed. If absent, provenance explicitly says their zero-loss status
is **unverified**, not false-zero. CSV with frames from a
frame-generation source is rejected when FrameType identifies a
non-Application frame (including interpolated/repeated).

## Integration with the M77 field package and M75 reviewer

Provide the generated standardized CSV path in the corresponding
M75 manifest run entry as samples_csv, along with original source
and JSON provenance receipt. Set capture_source to presented_frame
**only after** verifying the input was an actual display-tracked
PresentMon CSV, and set sample_loss_reported from the importer
receipt's sample_loss_reported_for_m75. Frame ID gaps in the CSV
are counted independently by m75_review.py; do not add those same
drops twice.

Keep independent raw x64 Host one-line M75_ROUTE_SESSION logs
for each test run. The S4 m75_host_attest.py checks game mode,
actual executed scalar/direct route, PID, session, device, UID,
Reset and bad logging, separately from this display-time parser.
This parser cannot infer Host execution from app FPS or know whether
Steam actually inherited the desired M77 environment variables.

For a valid performance verdict the FULL original game evidence is
still required: same source/PE/DXVK/graphics/game map and versions,
5+ alternating A/B pairs, 3+ identical A/A noise pairs,
3+ M75 summary-on/off calibration pairs, each with 3 scenes,
warmup, original ETW display evidence and authentic Host route.
Without M77 gameplay captures, p99 and long-frame effects remain
unknown. Neither this importer nor synthetic unit tests are a
substitute for a game test.

## Strict refusal controls

- No true on-screen interval column (e.g. only MsBetweenPresents)
  or ambiguous metrics / capture-clock axis.
- Wrong process name, PID, swapchain, unsorted source timestamp,
  malformed or absent scene boundaries.
- Non-finite, zero, negative or implausible 60-second frame duration.
- Dropped display changes falsely turned into 0-ms frames.
- Nonzero PresentMon ETW event loss or overflow status.
- Non-application FrameType when available, or an existing output
  path that could overwrite original evidence.

There is no sample real L4D2 frame timing data in this repo.


## Raw-source receipt fields in the M75 run manifest

For each individual game run, point S4's updated m75_review.py at the
unmodified original raw CSV and the importer output by setting:

    "capture_source": "presented_frame",
    "capture_tool": "PresentMon",
    "presentmon_raw_csv": "capture/PresentMon-original.csv",
    "presentmon_provenance": "capture/m75-original-provenance.json",
    "samples_csv": "capture/m75-displayed-frames.csv",
    "sample_loss_reported": 0

The paths are **examples**. Replace with actual run-relative paths and
the importer's truthful sample_loss_reported_for_m75 integer; 0 is NOT
a default to assume. Keep the existing exact per-run Host log,
client_pid, host_pid, build SHA, M77 package and DXVK SHA, scene/
graphics identity, A/B position and actual executed-route counters.

S4's updated M75 reviewer reopens BOTH original files and verifies
their SHA256 against the importer receipt. It checks that the
original PresentMon PID equals the real selected x86 Client PID,
the display metric is a true displayed interval, and dropped samples
in the manifest agree with original capture provenance. Missing
original collector evidence or unknown ETW loss status makes any
otherwise positive candidate ineligible; it is not silently promoted
from mere Present API cadence. The raw ETW origin remains externally
unauthenticated, so file checks alone are not a forensic guarantee.

**Current packaging boundary:** The original genuine M77 game candidate
artifact from CI #48909229849 bundles an *older* snapshot of S4's
review scripts; it does NOT contain this later PresentMon ingestion
or new raw-file gate. Use the S4 branch tools independently when
auditing real capture and do not represent the prior ZIP as
already updated. M alone may include this checked source in a
future matched candidate, after validating its source identity.


## Matched-run display metric and collector version consistency

An M75 A/B trial must compare the **same actual display metric** in
all treatment, observer-calibration and same-version-noise runs.
DisplayedTime (screen residency) and MsBetweenDisplayChange (display
change interval) are different quantities and may not be pooled,
even though both refer to displayed frames. The version of the
PresentMon collector must also remain the same across the whole
adjudication. The S4 analyzer now checks both original collector
metrics and collector_version in all supplied runs; mixed types or
versions return insufficient_evidence even if the A/B numerical
reduction exceeds the performance target. This avoids an A/B
illusion caused purely by choosing different display-time semantics.

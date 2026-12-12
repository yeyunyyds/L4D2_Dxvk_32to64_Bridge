# S4 · M75 real five-mode Host evidence — independent review

**Plan:** Remote-DXVK 2.0, authoritative plan blob
fa736a3f0573ddff3859efc27d78abd5c29d1c2e.

**Real evidence source:** Engineering branch
research/ipc3-m75-host-summary, SHA
4bed9507d4a6f3ff4d32791a02115f19b6c1d32d.
[Authentic M75 CI #48905949353](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48905949353)
succeeded with a genuine x86 Client, x64 Host and customized DXVK.
Actual GitHub artifact ID 16585588875, name
M75-ACTUAL-HOST-SINGLE-SESSION-ROUTE-48905949353.
The original downloaded ZIP SHA-256 was
5dbbef99590a33fe816705e17348d15d59ae7fe75ae838ead441b844005c537d.

## Real observed synthetic workload, not real game

| Execution mode | M75 Direct Draw | M75 Native Scalar | M75 Generic Scalar | Real Reset |
|---|---:|---:|---:|---:|
| ordinary-host | 0 | 8 | 0 | 1 |
| upload-v5 | 0 | 8 | 0 | 1 |
| merged-v5 | 0 | 8 | 0 | 1 |
| inplace-v5 | 0 | 8 | 0 | 1 |
| direct-draw-upload-v5 | 8 | 0 | 0 | 1 |

All five actual Host logs contain a single bounded shutdown receipt
with schema ldb.m75.host-route.v1, nonzero D3D9 device identity,
valid x64 Host PID and unique session GUID, matching their original
session-info. Both x86 and x64 processes identify the same matching
Bridge build. There are no duplicate Draw UID, multi-device or Reset
overflow flags. Every mode reports first Draw UID 43 and last 336,
Reset epochs 0 and 1. Each half contains 4 real Draw calls.

Independent S4 audit recomputes M73 actual Host scalar/direct
per-Draw proof totals and compares those against M75 bounded
end-of-session counters. Direct-v3 mode also has eight genuine
DXVK resource-bound draw-consumed receipts. Client fixture report
contains eight distinct cycle-specific full-frame hashes; the same
hashes occur in all five modes, with 4,753 colored pixels and 19
original VB/IB Unlocks per cycle.

S4 code: scripts/s4_m75_real_archive_audit.py.
Mutation tests: tests/test_s4_m75_real_archive_audit.py.
CI workflow: .github/workflows/ipc-3-s4-m75-raw-host-audit.yml.
This workflow downloads the original artifact from the exact main
CI run, without rebuilding DXVK. It tests original raw source logs,
session provenance, Host route and per-cycle pixels, plus failure
injections for duplicate receipts, tampering, scalar replay, bad
Reset, inconsistent UID range, wrong x86 bitness and different
build identity. The unaltered content is preserved when a GitHub
Actions ZIP is rewrapped; its new ZIP SHA need not be identical
to the SHA of the original artifact download.

## Observer-cost and game-performance limits

This CI provides genuine x64 Host correctness evidence, but **does
not measure M75 instrumentation overhead**.

M73 per-Draw text-route diagnostics were ON in all five runs.
All original M75 receipts report observer_mode=summary. There is
NO observer-off A/A control. More importantly, in M75's current
prototype, summary-off still performs minimal atomic Draw counters.
A comparison of end-of-session summary ON versus OFF cannot measure
the full cost against an uninstrumented Host. This residual
counter overhead remains unknown; never call it zero.

Client stdout appears in the C66 evidence JSON, not as a separate
Client stdout file in this artifact. Independent original x86
Bridge client process logs, x64 Host logs, and session-info files
are present and checked. The audit does not pretend to validate
missing unarchived stdout bytes as separate original log files.

No physically presented game frames, real L4D2 high-load P99, >
50 ms events per minute, GPU-complete timestamps, x86 virtual-
address-space availability or input latency appear in this archive.
C67 Host microtimings and direct Draw count are not frame-time
improvements.

A gameplay outcome needs M's single matched M76 experimental
bundle containing integrated M75 observer, proven run-time route,
a capture of actual presented frames, at least five paired AB/BA
experiment pairs, at least three same-build A/A noise pairs, at
least three observer-off/summary calibration pairs, and S4's
independent M75 adjudicator. Mixing different M75 and M76 binary
SHAs invalidates a comparison.

**Review status:** Original engineering real CI green; S4's
independent archive CI is a distinct acceptance gate. This is
not a stable release, not real-game performance evidence, and
not permission to merge experimental runtime code.

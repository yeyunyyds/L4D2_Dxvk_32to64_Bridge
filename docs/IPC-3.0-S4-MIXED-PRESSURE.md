# IPC3 S4 — mixed Draw + VB/IB pressure proxy (2026-12-11)

Branch: \`research/ipc3-s4-evidence-harness\`; independent S4 follow-up to
[issue #24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24).
**Only the genuine real pipeline can establish cross-process behavior.**
Source-only unit tests use invented receipts to test *rejection logic* and
must never be cited as actual Host/DXVK timings.

## New real workload (not a game FPS workload)

\`tests/ipc-3.0/s4-pressure/s4_proxy_client32.cpp\` is an actual **32-bit
Direct3D9 client executable**, not a Python timing simulator. Every sampled
synthetic frame sends, through the real Bridge Client:

- Four dynamic D3DPOOL_DEFAULT vertex and index buffer pairs, rotated as
  separate resource bindings, created/released within the appropriate Reset
  epoch.
- Per Draw: two full VB/IB DISCARDs with deliberately incorrect purple
  vertices and zero-index sentinel; **17 interleaved NOOVERWRITE patches**
  restore the actual RGB and indices; **19 original VB/IB Unlocks and
  92 source update bytes per Draw**.
- Per Draw: FVF, five render/sampler state changes, SetTexture(0, NULL),
  SetStreamSource, SetIndices, null VS/PS state reassertions, then a real
  alternating indexed/non-indexed Draw. Each Draw forces a visibility/order
  boundary; unlike C70's eight lone Draws this can create thousands of
  original cross-process commands per session.
- Per Frame: clear, begin/end scene, entire **128×128** readback and FNV-1a
  pixel hash with a distinct color determined by (seed, cycle, draw).
- One synchronous device Reset exactly halfway through, then re-creates
  all default-pool targets/resources. Any missing full pixels, stale cycle,
  x86/Host startup, or v3 receiver proof fails closed.

Default: 8 cycles × 64 Draws = **512 Draws, 9,728 logical Unlocks and
47,104 source update bytes per mode**. Each run is bounded to a maximum
of 32 cycles × 256 Draws. These are **API payload bytes, not measured IPC
wire bytes**. The real Host upload aggregator may have other overhead.

Client prints QPC API-span wall measurements for resource creation, uploads,
state/binding, Draw, readback, and total; Windows process CPU time is sampled
separately. The spans are *API call elapsed times*, including possible Client
synchronization: they **cannot** be called isolated Client serialization,
Host decode, or Vulkan GPU time. \`client_cpu_us\` may be zero at short
durations because Windows CPU accounting is coarse.

**Coverage boundary:** this first S4 pressure stage exercises null shader
state reassertions and null texture binding. It **does not** test non-null
shader/texture changes or StateBlock transitions; the S1 renderer gate must
explicitly establish those before they are added to this workload.
No synthetic run can reproduce a flashlight/high-polygon gameplay scene.

## Real execution

\`scripts/run_s4_real_pressure.py\` copies authentic built x86 Bridge Client,
x64 Host, and custom DXVK into isolated per-mode directories, requiring
\`client.targetProcess = s4_proxy_client32.exe\` so Windows' system d3d9.dll
cannot silently stand in for Bridge. It insists on a genuine x64 Host
session receipt and customized DXVK load log.

Modes:

- \`ordinary-host\`: baseline Host public D3D9 replay;
- \`upload-v5\`: real C63 Host v5 buffer upload, no direct v3 Draw;
- \`direct-draw-upload-v5\`: M71/M73 v3 resource-bound direct Draw **and**
  C63 v5 uploads in the same process; require actual M71 pre/post Reset
  consumed-receiver counts and C54/C55 bypass markers;
- optional \`merged-v5\` and \`inplace-v5\`: test C66/C68 strict coalescers.

Every mode/cycle must match all full-frame hashes and logical update counts.
For v5 modes, the genuine Host C63 aggregate must account for all original
Unlock counts and payload bytes. The opt-in M73 audit requires real public
D3D9 scalar Draw entries in ordinary/v5 modes but **none** in direct mode;
its direct DXVK receiver acceptances must span both sides of Reset. Correct
pixels cannot hide scalar fallback. Where available the C66 Host aggregate
records actual physical DXVK write count. Without a distinct wire counter,
\`ipc_wire_bytes = null\`, never estimated from source payload.

Artifacts: \`s4-pressure-evidence.json\`, Host and Client logs, binary and
Bridge config SHA-256, canonical workload-spec SHA-256, execution order, original frame-level QPC/CPU timings,
and p50/p95/p99 phase latencies. Results exclude the first frame on both
sides of Reset **only in percentile statistics**; raw cycle samples remain.
One round checks correctness; three ordered forward/reverse/forward
rounds can expose scheduling and batch-count bias but **cannot yield
an admissible performance signal**. This workflow enables per-Draw
C54/C63/M71/M73 route-proof diagnostics and text logging, which can
change the measured path. As required by execution plan 2.0, its status
is always route_and_pixel_diagnostic_only, even when diagnostic ratios
appear favorable. Any game performance decision must instead come from
the low-overhead M75 physically presented-frame A/B capture, with A/A
instrumentation overhead calibration. See
docs/IPC-3.0-S4-M75-MEASUREMENT.md.

## CI

- Fast source CI [\`ipc-3-s4-pressure-source.yml\`](../.github/workflows/ipc-3-s4-pressure-source.yml):
  compile the real Windows x86 executable using MSVC and run independent
  Python negative controls. This does not build the Host/DXVK runtime.
- Isolated authentic CI [\`ipc-3-s4-real-pressure.yml\`](../.github/workflows/ipc-3-s4-real-pressure.yml):
  one-time push gate on creation of this workflow file and optional manual
  rerun. Pins the known main integration Host at
  \`31ebe6a59c8d5a13da81130cecb96660f57328da\` (M73)
  and the public upstream DXVK source, builds real matched x86/x64 binaries,
  runs a bounded **4 cycles × 16 Draws × 3 modes** smoke test with one Reset
  and uploads raw evidence. The integration branch itself is not modified.

Manual invocation, once real binaries are available:

\`\`\`sh
python scripts/run_s4_real_pressure.py \
  --client ./s4_proxy_client32.exe \
  --bridge ./dxvk_d3d9.dll \
  --host ./L4D2Bridge64.exe \
  --dxvk ./d3d9vk_x64.dll \
  --config ./s4_bridge.conf \
  --out ./s4-pressure-evidence \
  --cycles 8 --draws 64 --seed 217 --rounds 3 --full-modes
\`\`\`

The \`--rounds 3\` option is **significantly longer** and may be run only
after the small real process proof succeeds. Any missing or contradictory
evidence is a failure, not a fallback to a synthetic simulator.

## Decision gate

An authentic green small-mode run is **the minimum** for calling S4 a
genuine high-pressure cross-process workload. No synthetic trace is
acceptable as a substitute. Actual pressure benchmarks remain *inconclusive*
if Host batch counts differ, if startup order strongly biases measurements,
or if phase timings do not isolate the same part of the actual rendering
pipeline. After this, M can combine S4, S1 and S2/S3 counters in one
full system test. The existing L4D2 real-game flashlight loss remains
unexplained until a measured actual-game A/B run.

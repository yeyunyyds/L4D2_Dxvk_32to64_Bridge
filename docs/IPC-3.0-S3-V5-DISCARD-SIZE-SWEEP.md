# S3 V5 · Genuine DXVK dynamic-VB DISCARD allocation-size boundary

**Remote-DXVK plan:** 2.0, SHA `fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**Node:** S3, downstream DXVK cost, research branch
`research/ipc3-s3-dxvk-staging`.
**Scope:** independent genuine pinned public x64 DXVK + Lavapipe only.
**Integration:** none; no shared Host/Client/protocol/v5 ABI changes.
**State:** all 14 real x64 DXVK/Lavapipe size sessions **PASS**
[#48911593372](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48911593372),
actual tested source SHA `f3b43ff3ced318ca585a29571c78513f475a3c7c`.

## What v4 established — and did not establish

[Real pinned DXVK v4 #48908511572](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908511572)
passed actual original LockBuffer/ThrottleAllocation/fence observation:
a 48 MiB DEFAULT+DYNAMIC+WRITEONLY vertex buffer, created with a
hardware-VP D3D9 device, received four original v5 DISCARD uploads
of **60 bytes** each. Original DXVK accounted four complete buffer
sizes (192 MiB), requested 4 ordinary soft flushes, and executed
3 genuine `waitForFence` calls. Observed waits ~0.162 ms total
per process using software Vulkan. Pixel output and original v5
resource updates matched, with unchanged synchronization behavior.

It did **not** establish that L4D2 ever uses 48 MiB dynamic VBs
or that this path causes P99 long frames on a real NVIDIA GPU.

## V5 independent test — fix the written source workload

Reuse **exactly** the v4 source-locked DXVK overlays and v5 read-only
`LDB_S3_DXVK_DISCARD_THROTTLE=1` receipt. No new graphics logic,
allocation strategy, external GPU calls, flags, timings or cache policy.
The ONLY intentional changing parameter is a new dynamic VB's capacity
from this bounded set:

| Fresh dynamic VB capacity | Four original DISCARDs charged | Actual uploaded VB data |
|---:|---:|---:|
| 1 MiB | 4 MiB | 240 bytes |
| 4 MiB | 16 MiB | 240 bytes |
| 8 MiB | 32 MiB | 240 bytes |
| 16 MiB | 64 MiB | 240 bytes |
| 24 MiB | 96 MiB | 240 bytes |
| 32 MiB | 128 MiB | 240 bytes |
| 48 MiB | 192 MiB | 240 bytes |

One unchanged x64 DLL, one original v5 submit, one resource per
process, four input updates with identical offset/flags/source data,
and a real 128x128 D3D9 hardware-VP triangle readback must match
the original small-VB reference. Each process first runs four
preexisting original C62 19-update pixel cycles.

Test ordering: seven size values ascending **then descending**, i.e.
14 fresh x64 DXVK/Vulkan processes with identical configuration
(`d3d9.allowDirectBufferMapping=True`) and observer ON. Full-frame
pixel hashes must be identical across all 14 processes. Preserve
source signature and actual pinned public DXVK commit.

The actual output must include both **raw** and size-grouped values:
- four original DISCARD executions (count) vs source data 240 B;
- four complete buffer `desc.Size` charges and actual peak allocation;
- original `ThrottleAllocation` count, soft `ConsiderFlush`
  requests, forced `ExecuteFlush` calls, `waitForFence` calls;
- actual QPC wall time in `waitForFence` per process, with per-size
  two-direction replication;
- identical full image hashes and all result HRESULT/UID checks.

Do **not** assume that every 96 MiB cumulative DISCARD reliably causes
a fence call. `m_stagingMemorySignaled`, previous resource use, the
driver and command-queue progress affect those branches. Always report
the **observed** first size with a wait, any non-monotonic events,
and the distinction between branch/counter activation and cost.

CI: `ipc-3-s3-discard-throttle.yml`, reusing the one genuine DXVK
build used for v4 and adding
`tests/ipc-3.0/dxvk-direct/s3_real_dxvk_discard_size_sweep.cpp`,
`scripts/run_s3_dxvk_discard_size_sweep.py`.
Primary artifact `s3-discard-size-sweep.json`, together with
the already required unchanged v4 ABBA receipt
`s3-discard-throttle-results.json`.

## Decision fence

The 30-MiB per-submit and 90-MiB in-flight constants in
the pinned public x64 DXVK are original safety guards.
Their existence is not permission to increase memory budgets,
elide fence waiting or retain IPC read pins. A positive synthetic
result is **not** a measured L4D2 P99 improvement. No ordinary
gameplay frame time, GPU completion timestamp, input latency or
VA headroom is collected here (all remain null).

**Critical M handoff:** test real workload only after collecting
a bounded DXVK `desc.Size` histogram of *actually v5-updated*
DEFAULT+DYNAMIC+DISCARD VB/IB resources in the Host-owned game package.
M's matched route and resource lifetime must be auditable; S4 must
measure presented frames. If observed sizes/frequency stay well below
the fence branch pressure, archive the allocator hypothesis.
If actual v5 Host GPU waits correlate with high-pressure long frames,
S3 can propose one bounded, safe algorithm change with explicit
VA/peak-mapped-resources and lifetime rollback testing.


## Follow-on instrumentation contract (not yet connected to DXVK)

Because true presented-frame timing is M/S4-owned, S3 additionally
prepared `s3_dxvk_discard_size_bins.h`, a **pure independent**
zero-heap C++17 helper that groups actual *resource descriptor size*
into eight fixed slots: ≤64 KiB, ≤256 KiB, ≤1 MiB, ≤4 MiB, ≤8 MiB,
≤16 MiB, ≤32 MiB, and >32 MiB. It preserves counts, full-buffer byte
sums, max resource size, and scoped actual fence-call/wait-QPC sums.
A thread-local scoped bucket restores nesting and does not attribute
fence waits outside the original active DISCARD.

[Standalone Linux GCC + x64 MSVC contract CI #48912039573](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912039573)
**SUCCESS** at SHA `92ac31eb2295628190314071a6eae8469418d79b`,
covering exact size boundaries, nested ignored-DISCARD, atomic
cross-thread accumulation and parent restoration. This CI does
**not** exercise real DXVK or game code; it proves the helper only.
The existing v4 actual-DXVK export ABI and runtime are unchanged.

Potential M-owned installation after real runtime needs are shown:
within the original DXVK DISCARD branch, record the *actual*
`desc.Size` rather than a raw v5 flag; wrap that original
`ThrottleAllocation` invocation in a scoped bucket; count any
original fence wait in the same scope. Aggregate one bounded
end-of-session read-only receipt and correlate externally with
M77 Host route and S4 genuine presented-frame long frames.
Reject any observer that changes routing or adds per-Draw logs.
Do not mistake synthetic histogram CI for real game throughput.


## Completed actual-source DXVK v5 results · same bytes, variable VB size

[Full pinned genuine x64 DXVK CI #48911593372](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48911593372)
**SUCCESS** on tested SHA
`f3b43ff3ced318ca585a29571c78513f475a3c7c`.
It passed real MSVC compilation, original C62 v3/v5 compatibility and
Vulkan pixel regression, original 48-MiB OFF/ON/ON/OFF ABBA
correctness, then **14 fresh full 128×128 pixel sessions** (one
ascending and one descending sequence). All original VB/IB pixels and
the large dynamic vertex triangle had exact hash
`68af1b8b6b256d8f`. No forced `ExecuteFlush(false)` occurred.
No GPU fence was skipped or any allocation threshold changed.

| Actual VB capacity (MiB) | Accounted 4×DISCARD (MiB) | Soft `ConsiderFlush` both orders | `waitForFence` both orders | Median actual fence-wait wall (ms) |
|---:|---:|---:|---:|---:|
| 1 | 4 | 0 / 0 | 0 / 0 | 0 |
| 4 | 16 | 0 / 0 | 0 / 0 | 0 |
| 8 | 32 | 1 / 1 | 0 / 0 | 0 |
| 16 | 64 | 2 / 2 | 0 / 0 | 0 |
| 24 | 96 | 2 / 2 | **1 / 1** | **0.0481** |
| 32 | 128 | 4 / 4 | **2 / 2** | **0.0696** |
| 48 | 192 | 4 / 4 | **3 / 3** | **0.11395** |

**Primary result:** the same **240 input bytes** across four original
v5 DISCARD calls caused a reproducible *change in original downstream
synchronization behavior* when buffer capacity changed. The first
measured soft flush occurred at **8 MiB × 4 = 32 MiB** of whole-buffer
accounting, and the first measured GPU fence wait occurred at
**24 MiB × 4 = 96 MiB**, consistent with the pinned original x64
DXVK's 30-MiB / 90-MiB throttling guards.

**Strict scope:** these are the first observed events for **this
fixed four-DISCARD, fresh-process, software-Vulkan test**, not
universal per-buffer-size thresholds. Actual branches depend on
`m_stagingMemorySignaled`, already submitted GPU work and driver
scheduling. The 48-MiB condition's two observed aggregate fence waits
were about 0.1022/0.1257 ms; compare these as actual CPU-visible
waitForFence QPC on Lavapipe, not completed GPU execution or game
presented-frame P99. Even a 48-MiB buffer and three fence calls
represent only about **0.114 ms** cumulative waiting here. We cannot
derive the in-game 28-FPS bottleneck from this result.

Unmeasured remain: actual game VB/IB DESC sizes and DISCARD rates,
the fraction that uses C62 v5, the Host consumer queue delay,
Vulkan fence waits on the user's hardware GPU, presented frames,
P99, 50-ms long-frame count, and x86 VA. **All null.**

Raw CI artifact: `s3-REAL-DXVK-DISCARD-FENCE-NOT-GAME-48911593372`;
contains actual `s3-discard-size-sweep.json`,
`s3-discard-throttle-results.json` and overlay manifest.

### Decision and M/S4 handoff

Maintain original allocation budgets and waits. This is a
**positive mechanism test, not a performance optimization**.
The next admissible real-game evidence is a bounded
end-of-session histogram of **original x64 DXVK effective
DEFAULT+DYNAMIC+D3DLOCK_DISCARD buffer `desc.Size`**
under the exact M77 host route, with the existing real
`waitForFence` calls and QPC durations attributed to those
size buckets, while S4 collects hardware-presented frame
times on the same tested matched package.

The S3 independent eight-bin C++ helper is separately
contract-tested; it is not itself proof of integrated real
DXVK or gameplay telemetry. M owns any shared Host/game
instrumentation; source-only S3 alternatives remain default OFF.
If game data show no large dynamic DISCARD pressure, archive
this path; if they show correlated waits and long frames, propose
one safe bounded mitigation and retest ordinary-scene x86 VA,
timing, Reset and original pixel behavior.

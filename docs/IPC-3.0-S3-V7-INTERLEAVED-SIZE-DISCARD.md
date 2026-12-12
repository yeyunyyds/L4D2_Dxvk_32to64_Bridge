# S3 V7 · Original DXVK v5 interleaved multi-object dynamic VB DISCARD

**Coordination:** Remote-DXVK 2.0, plan SHA
`fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**Owner:** S3, branch `research/ipc3-s3-dxvk-staging`.
**Scope:** standalone pinned public x64 DXVK, original C62 v5 upload
receiver after v4 throttle and v6 bounded original-size/fence export.
**Runtime and packaging:** default OFF; no x86 Client, Host, PSCS,
shared ABI, GPU allocator policy or stable main changes.

## Gap in earlier V6 acceptance

V6 [actual DXVK CI #48912473682](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912473682)
correctly attributed fence calls and QPC to **one size of buffer per
v5 batch**. Real Host upload C63 can submit consecutive updates to
different resources and sizes in one v5 batch. That could expose
mis-scoped or cross-object size accounting not exercised by V6.

## Independent unchanged-receiver experiment

`tests/ipc-3.0/dxvk-direct/s3_real_dxvk_discard_mixed_bins.cpp`
retains original verified 4-cycle 19-update C62 uploads and unchanged
full 128×128 pixel parity, then uses the original same x64 DXVK
receiver to submit **one six-record batch** with actual ordered
DEFAULT+DYNAMIC+WRITEONLY DISCARDS to 3 real distinct VBs:

```text
original update 0: 8 MiB VB (source ID 808), 60 bytes
original update 1: 24 MiB VB (source ID 824), 60 bytes
original update 2: 48 MiB VB (source ID 848), 60 bytes
original update 3: 8 MiB VB (source ID 808), 60 bytes
original update 4: 24 MiB VB (source ID 824), 60 bytes
original update 5: 48 MiB VB (source ID 848), 60 bytes
```

Total actual uploaded source data **360 bytes**. Every record has
the same 3 colored triangle vertices. With the same original IB
all three vertex buffers must produce exact full-frame reference
pixels after the six writes, independently of any generated
fence/scheduling overhead.

A second six-record batch with the **last offset invalid**
must be rejected **before any of the first five valid operations
are executed**; original size histogram delta must be zero.

When the observer is ON, the exact net resource statistics
are 2 DISCARD calls at each original bucket:
- index 4 (≤8 MiB) = 16 MiB accounted whole buffer;
- index 6 (≤32 MiB) = 48 MiB whole buffer;
- index 7 (>32 MiB) = 96 MiB whole buffer;
- all other indices = 0.

The **sum of per-bucket actual original fence calls and QPC
must exactly equal the old v4 true `waitForFence` counters**
for the same six-record batch. The number of actual fence
waits is **not assumed**; original DXVK's signaled staging state
and GPU progress determine it.

Three fresh full GPU/D3D9 processes ON/OFF/ON, same DXVK build and
input, full image parity. In the OFF control new histogram
counters must remain zero; original graphics synchronization still
executes unchanged.

Fast parser mutation-negative CI:
[workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-s3-discard-mixed-receipt-contract.yml)
and [real source-locked CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-s3-discard-mixed-real.yml).
**Status:** original true x64 DXVK/Vulkan full CI [#48915751843](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915751843) **SUCCESS**, tested source SHA `7e6d8e58d4af5c6bd987b565e00041aef5da3bb2`. Fast parser #48915842212 and MSVC standalone compile #48916278772 also **SUCCESS**.

## Result interpretation

A PASS would establish that the optional diagnostic is correct
under interleaved resource identities and sizes within one original
receiver submit. It **would not measure or improve** the actual
x86 Game→Host PSCS route, GPU driver hardware waiting, in-game
P99, FPS, x86 VA or end-to-end latency. Full game measurements
remain M78/S4-owned. This is not a reason to change the original
DXVK 30/90 MiB safe memory guards or reuse the negative C73
borrowed IPC lifetime path.

Once CI is green, hand only the source-locked header/export,
read-only session snapshot schema, and proof to M; do not merge
the entire heterogeneous S3 research PR.


## Actual interleaved DXVK result — all gates green

Authentic source-locked [Windows modified x64 DXVK #48915751843](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915751843)
**SUCCESS**, source SHA `7e6d8e58d4af5c6bd987b565e00041aef5da3bb2`.
Same genuine pinned public DXVK binary and full original C62 tests,
then three fresh ON/OFF/ON independent Vulkan processes.
Actual v5 six-record batch success, each original UID/HRESULT,
all 3 separate VB 128×128 full pixel readbacks equal original
`68af1b8b6b256d8f`. The malformed trailing write was
rejected before any of the five valid writes could execute.

| Mixed batch result | Observer ON #0 | Observer OFF #1 | Observer ON #2 |
|---|---:|---:|---:|
| Original valid physical v5 DISCARD writes | 6 | 6 | 6 |
| 8MiB resource writes counted in bucket4 | 2 | 0 | 2 |
| 24MiB resource writes counted in bucket6 | 2 | 0 | 2 |
| 48MiB resource writes counted in bucket7 | 2 | 0 | 2 |
| Whole-buffer 8/24/48 charge | 16/48/96 MiB | all 0 | 16/48/96 MiB |
| Actual original waitForFence count | 6 | observer 0 | 6 |
| Size-scoped fence count buckets 4/6/7 | 2/2/2 | all 0 | 2/2/2 |
| Original fence QPC ticks | 509 | observer 0 | 682 |
| Summed size-scoped QPC ticks | **509** | 0 | **682** |
| Full-frame D3D9 pixels | identical | identical | identical |

In ON modes **all original fence calls and QPC ticks reconcile
exactly** with the size-scoped histogram. Actual wall waiting on
the original 10MHz QPC was ~0.0509ms and ~0.0682ms over six
calls respectively. No original GPU wait was removed or delayed.

### Causal warning discovered by the mixed test

**8MiB resources incurred two attributed original fence waits here
but zero standalone fence waits in the earlier four-write 8MiB V5
test.** The current effective `desc.Size` bin tells us **which
original DISCARD update happened to enter `waitForFence`**.
It does NOT prove that an 8MiB resource by itself crossed a
memory threshold or caused the full preceding GPU backlog.
Original DXVK `m_stagingMemorySignaled`, allocations from other
buffers and prior flush/fence history are shared device state.
Resource-specific wait attribution is only an **observed call-site**
classification, not a resource-specific causal debt assignment.

**M78/S4 game reporting MUST NOT:**
- say “all 8MiB resources are expensive” because wait counters
  accumulate under the 8MiB bin;
- infer a universal threshold from one counter bin,
  or conflate an in-game SWVP-only no-DISCARD path with a HWVP
  positive control;
- add bucket fence delays together with inclusive Host route times
  or extrapolate these 0.05–0.07ms Lavapipe waits to game frame P99.

In the actual game, compare per-frame *aggregate* effective DISCARD
bytes, total DXVK wait time, Host queue age, route coverage and
real displayed long frames. A size histogram assists diagnosis,
not causal attribution without a paired experiment.

Raw artifact:
`s3-REAL-DXVK-DISCARD-MIXED-SIZES-NOT-GAME-48915751843`
(GitHub Actions artifact ID `16590809356`), contains
`s3-size-mixed-real.json`, `s3-size-bins-real.json`,
the source-locked overlay manifests and DXVK compilation logs.
No actual L4D2 game FPS, hardware GPU completion or user
hardware wait was measured. The V6 export remains default OFF,
read-only and source-locked.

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
**Status at initial draft:** parser #48915842212 **GREEN**;
full true x64 DXVK run #48915751843 running, not yet accepted.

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

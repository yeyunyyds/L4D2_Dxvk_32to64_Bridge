# S3 Remote-DXVK plan 2.0 — dynamic VB DISCARD allocation/fence observer

**Status:** implemented as an isolated source-locked prototype, actual
DXVK CI pending. Research branch `research/ipc3-s3-dxvk-staging`.
Release/main/Host/Client/x86 protocol/DXVK v3-v5 ABI remain unchanged;
all new execution observation is **default OFF**.

## Higher-leverage hypothesis

Public pinned `D3D9DeviceEx::LockBuffer` on a direct-mapped
`D3DLOCK_DISCARD` increments `m_discardMemoryCounter` by **the whole
buffer descriptor `desc.Size`**, not the current update length,
before calling `ThrottleAllocation()`. Original x64 DXVK uses:

- `MaxMemoryPerSubmission = 30 MiB`, potentially requesting flush;
- `MaxMemoryInFlight = 90 MiB`, potentially forcing
  `ExecuteFlush(false)` and `waitForFence`.

Those are original safety/forward-progress guards, **never disabled**
in this experiment. A small v5 input update into a large dynamic VB
may still incur significant DISCARD backing-slice accounting.
A Vulkan queue/fence synchronization is a plausible source of long
Host consumer stalls, but **the actual L4D2 load remains unmeasured**.

## Implementation

`s3_dxvk_discard_throttle_probe.h` is an independent bounded
read-only `LDB_S3_DXVK_DISCARD_THROTTLE=1` observer. The script
`scripts/prepare_s3_dxvk_discard_throttle.py` requires the original
pinned public DXVK checkout plus C45/C48/C50/C51/C62 overlays.
The receiver adds a per-thread synchronous v5 scope, and the
existing original DXVK LockBuffer/ThrottleAllocation code increments
scoped counters for:

- DISCARD map calls and **whole-resource** bytes accounted;
- total throttle evaluations and maximum observed staging allocation;
- requests for `ConsiderFlush`, forced `ExecuteFlush(false)` count
  and inclusive QPC wall duration;
- `waitForFence` count and inclusive QPC wall duration.

It does not modify which branch executes, any Vulkan flag/threshold,
LockDevice ordering, QI/COM ownership, resource memory, HRESULT/UID,
hostLocal pointer provenance, or synchronous fail-stop behavior.
`LdbDxvkS3ThrottleStatsV1` is a separate read-only x64 export with
size/version check; the existing DXVK v5 upload receiver is unchanged.

## Deterministic test and safety gates

The independent MSVC x64 test builds real customized DXVK, uses
real Lavapipe Vulkan and D3D9 resources, runs four regular 19-update
real pixel cycles (baseline pre-Reset resource recreations), then
creates one **48 MiB DEFAULT+DYNAMIC vertex buffer** containing the
same small triangle at its beginning. Four original
`D3DLOCK_DISCARD` v5 updates to the *same* resource each provide
only `sizeof(Triangle)` source bytes. Thus:
- original accepted input: **4 × 60 B = 240 B**;
- original DXVK DISCARD counter should account
  **4 × 48 MiB = 192 MiB** after the positive-control submit;
- the real Draw and full 128×128 readback must be byte-equal to
  the original smaller-resource triangle.
- with the observer ON only: expect one real additional v5 submit,
  exactly four original DISCARD+ThrottleAllocation evaluations,
  at least one flush request (soft or hard) and actual GPU fence wait,
  with peak allocation accounting greater than 90 MiB. Forced
  `ExecuteFlush(false)` is optional: an ordinary soft flush can
  advance `m_stagingMemorySignaled`, meaning no hard flush is needed.
- with observer OFF: zero observer counters, but identical pixels
  and the same original DXVK execution logic.

Important test detail: the pinned public DXVK
`CanOnlySWVP()` (D3D9 device created with
`D3DCREATE_SOFTWARE_VERTEXPROCESSING`) changes DISCARD to
NOOVERWRITE in LockBuffer. The positive-control test explicitly uses
`D3DCREATE_HARDWARE_VERTEXPROCESSING`, for this synthetic fixture
**only**, to exercise true DISCARD. This does **not** change L4D2's
vertex-processing mode or the packaged game.

Four fresh processes OFF→ON→ON→OFF (ABBA); full pixel fingerprints
must match. Artifacts include `s3-throttle-overlay.json` and
`s3-discard-throttle-results.json`.

## Strict interpretation

A positive test confirms only that actual original DXVK has a
whole-buffer DISCARD accounting/fence-wait branch. It **does not**
prove that 48 MiB dynamic VBs exist in the user's gameplay,
that other workloads hit the 30/90 MiB thresholds, that the NVIDIA
driver exhibits the same behavior as software Vulkan, or that
this branch explains the flashlight/crowd P99.

No x86→x64 Bridge/Host CPU, presented frame, source IPC bytes or
GPU completion duration is measured in this isolated fixture.
Do not remove `ThrottleAllocation`, relax memory limits, omit
GPU waits or add unbounded buffering to improve synthetic timings.
If M/S4 later observe real Host consumption stalls with corresponding
large DISCARD pressure, S3 can nominate one targeted optimization
and validate normal-scene latency/VA and exact pixel semantics.
If actual pressure is absent, archive this as a negative candidate.

## Real pinned public DXVK first run: actual fence, no forced flush

[CI #48907403685](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48907403685)
successfully passed source overlays, real x64 MSVC DXVK compilation,
v3/v5 interface checks, Lavapipe installation and original C62 real
pixel regression. The newly added **48 MiB, four-DISCARD** step
produced this genuine v5 Host-independent receiver receipt:

```text
enabled=1 v5_before=16 v5_after=17
discard_calls=4 discard_buffer_bytes=201326592 throttle_calls=4
soft_flush=4 hard_flush=0 fence_wait=3
peak_alloc=201327126 forced_flush_qpc=0 fence_wait_qpc=1616
caller_qpc=1986 frequency=10000000
```

Thus **four 60-byte source updates** caused **192 MiB** of
real DXVK DISCARD allocation accounting, four soft
`ConsiderFlush` requests and **three genuine `waitForFence` calls**.
The 1616 QPC ticks on a 10-MHz timer correspond to about **0.1616 ms
cumulative actual fence waiting** for this synthetic workload.
This is not a game FPS measurement and must not be extrapolated to
L4D2 high-pressure frames.

The first strict test **failed intentionally** because it incorrectly
required `hard_flush>=1`; the original DXVK instead chose
`soft_flush=4` and the signaled-staging accounting advanced,
avoiding hard `ExecuteFlush`. It was a **test expectation error,
not an implementation or rendering failure**. The first
observer-OFF round passed exact full pixel parity; observer-ON
four-cycle original images all had hash
`68af1b8b6b256d8f`, 4753 colored pixels; the 48 MiB
positive-control rendered the same triangle before the overly
strict assert rejected the run. Nevertheless **the full 4-process
ABBA test was not complete** at this point; do not mark the workflow
GREEN until the corrected strict fence and pixel gate passes
all four processes.

The corrected gate requires a counted real DISCARD and GPU fence
wait after exceeding 90 MiB, accepts either original soft or hard
flush execution, retains disabled-zero and exact pixel parity,
and does not modify actual DXVK synchronization code.

### Implications and exclusions

This test confirms that a whole-buffer dynamic DISCARD path can
trigger CPU-visible DXVK GPU fence waiting even when source v5
payloads are tiny. It **does not** prove that game workloads
use 48 MiB dynamic VBs or cause such waits, or that a standard
NVIDIA driver has the same latency behavior as Lavapipe.
Actual current-game Host UID/queue age, resource size/flag mix and
per-frame P99 remain unknown and require M/S4 integration.
No new performance path should disable synchronization or raise
budgets based solely on this positive-control example.

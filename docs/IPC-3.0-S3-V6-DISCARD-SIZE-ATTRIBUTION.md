# IPC3 S3 V6 · Genuine DXVK effective DISCARD size and fence attribution

**Plan:** Remote-DXVK 2.0 @ `fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**Owner:** S3 independent Host+DXVK downstream research;
M owns the common Host/Client, package and real game,
S4 owns independent displayed-frame performance adjudication.

## Real-source result

[Actual x64 public DXVK CI #48912473682](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48912473682)
**SUCCESS**; actually tested code SHA
`0a350f3989a874721ed2c1efe78ca260eb8cccbc`.
Pinned official public DXVK source, C45/C48/C50/C51/C62 receiver,
original S3 v4 read-only `ThrottleAllocation` probe and additive S3 V6
source-locked size-bin overlay. All genuine x64 MSVC compilation,
old v3/v5 export, Vulkan/Lavapipe, C62 original dynamic VB/IB
and direct Draw pixel controls pass. **No custom x86 game/Host entry,
protocol or original v5 ABI changed.**

Eight genuine probe-ON fresh processes selected 1,8,24,48 MiB
DEFAULT+DYNAMIC hardware-VP vertex buffers in ascending then
descending order, followed by one probe-OFF 48 MiB control. Each process
submitted exactly 4 original `D3DLOCK_DISCARD` v5 source updates of
60 B each and read back the original full 128×128 triangle image.
Every image hash is `68af1b8b6b256d8f`, with original ID,
HRESULT, resource lifecycle and complete-pixel parity preserved.

| VB capacity | 8-bin index | Original per-4-write `waitForFence` calls | Histogram attributed calls |
|---:|---:|---:|---:|
| 1 MiB | 2 | 0 | 0 |
| 8 MiB | 4 | 0 | 0 |
| 24 MiB | 6 | 1 | 1 |
| 48 MiB | 7 | 3 | 3 |

Both size-order replicates match exactly. The source fixture also
demands **identical per-bin total whole-buffer bytes** (`4×desc.Size`)
and **bit-for-bit QPC tick conservation** between the original
v4 `waitForFence` sum and this new size-scoped receiver. Every
non-selected size bin must have zero delta. The ninth
`LDB_S3_DXVK_DISCARD_THROTTLE=0` process renders equal pixels,
and **all new histogram counters remain zero**.

[Complete 14-process V5 size sweep](IPC-3.0-S3-V5-DISCARD-SIZE-SWEEP.md)
separately established that the original DXVK soft flush first appeared
at 4×8MiB=32 MiB, and fence wait at 4×24MiB=96 MiB in *that*
single-threaded Lavapipe workload, with only ~0.048/0.070/0.114 ms
aggregate fence waiting at 24/32/48MiB. These are **not**
universal hardware thresholds or game P99 frame times.

Raw v6 GitHub Actions artifact:
`s3-REAL-DXVK-DISCARD-SIZE-BINS-NOT-GAME-48912473682`,
containing `s3-size-histogram-overlay.json` and
`s3-size-bins-real.json`.

## Runtime interface and implementation boundaries

- `experiments/ipc-3.0/dxvk-direct/s3_dxvk_discard_size_bins.h`
  contains eight fixed aggregate bins, atomic count/byte/fence
  counters and a nested thread-local size scope. It needs no
  per-Draw event log or heap allocation.
- `scripts/prepare_s3_dxvk_discard_size_histogram.py` is
  **source-locked after the independently passed v4 overlay**. It
  counts the original effective `D3DLOCK_DISCARD` branch **after
  D3D9 has applied its original flag corrections**, not simply a
  raw v5 flag. It scopes only the original `ThrottleAllocation`
  and reuses the existing fence QPC result (no extra timer).
- New additive read-only export on *modified x64 DXVK*
  `LdbDxvkS3DiscardSizeHistogramV1` accepts
  `(ldb_s3_bins::Snapshot*,sizeof(Snapshot))`, checks size/version 1
  and reads counters. Original v3/v4/v5 receivers and x86 wire layout
  are **unchanged**.
- Original opt-in switch `LDB_S3_DXVK_DISCARD_THROTTLE=1` enables
  V4 + V6 receiver counters; **default OFF**. There is no change to
  original 30/90MiB throttling, `ExecuteFlush`, fence waits,
  COM ownership, resource offsets, normal fallback, or stable main.
- Fixed size bins by **actual original DXVK `desc.Size`**:
  index 0 ≤64KiB, 1 ≤256KiB, 2 ≤1MiB, 3 ≤4MiB,
  4 ≤8MiB, 5 ≤16MiB, 6 ≤32MiB, 7 >32MiB.
  Sum/count original whole-resource sizes; do not confuse
  them with source upload lengths or physical original PSCS bytes.
- Snapshot fields use independent relaxed atomics and are not
  a multi-column atomic transaction. M should take a bounded
  **quiescent end-of-session snapshot** (or otherwise record
  concurrent-write uncertainty), and key deltas to Host PID,
  device/reset generation, original route and exact DLL/build SHA.

## M77/S4 one-test handoff, not a new field-test request

Only if M selects this optional experimental DLL after matched
route/Reset and observer A/A parity: at session shutdown collect
one complete versioned size/fence receipt, with original
C62 v5 physical update/byte counts, M75 executed Draw routes,
exact Session/Host PID, reset epoch, binary SHA and S4 actual
**displayed-frame** P99 / >50ms-per-minute in the existing
empty → crowd light-OFF → crowd light-ON field experiment.

**Coverage:** V6 observes ONLY original x64 DXVK `C62 v5`
buffer updates actually executed through this instrumented receiver.
It cannot observe other scalar buffer paths or general D3D9
Draw/Present/GPU completion. A zero V6 histogram may mean the
path was inactive rather than the game had no dynamic VB/IB
or GPU stalls. The original M75 coarse `direct` route class
must not silently conflate DXVK v3 vs v4 Draws.

**Unmeasured:** real L4D2 workload, hardware GPU fence QPC,
present-to-display frame P99, actual x86 VA and observer overhead
in gameplay. All remain `null`. Do not use the synthetic
data as evidence to enlarge DXVK budgets, skip synchronization,
defer replies, extend borrowed IPC ownership or change release
defaults.

**Decision:** the size/fence attribution **mechanism** is now independently
verified, so S3 should stop speculative staging/cache/allocator
modifications until M/S4 real-game route and original resource-size
data determine whether a material downstream bottleneck exists.


## Important M78 field-vs-fixture device BehaviorFlags confounder

The exact pinned public DXVK `D3D9DeviceEx::LockBuffer` code
**removes `D3DLOCK_DISCARD` before the charged-discard branch**
when `CanOnlySWVP()` holds:

```cpp
if (desc.Pool != D3DPOOL_DEFAULT || CanOnlySWVP())
  Flags &= ~(D3DLOCK_DISCARD | D3DLOCK_NOOVERWRITE);
```

The original charged-discard branch runs only **after** this test.
Some existing M77/M78 x86→Host D3D9 device fixtures use
`D3DCREATE_SOFTWARE_VERTEXPROCESSING`; those tests may execute
original v5 VB/IB updates correctly but show **zero** V6 histogram
`discard_calls` and fence waits **by design**. They cannot serve as
the V6 nonzero original-DISCARD positive-control workload. V6
already independently verified nonzero counters with a deliberately
hardware-vertex-processing D3D9 device and 24/48 MiB
DEFAULT+DYNAMIC resources (CI #48912473682).

M must read one genuine original
`GetCreationParameters().BehaviorFlags`/SWVP flag along with
session/Host PID/Device ID/Reset generation and exact custom DXVK
build identity to interpret a zero counter from its synthetic
fixtures or actual game. Do not force HWVP/MT or change device
BehaviorFlags in order to artificially make this observer active:
that would violate same-path A/B comparability.

**No real user-game BehaviorFlags are established by source-only
fixture code**; actual game device flags remain unmeasured until M78.
This is a *measurement-route confounder*, not evidence for or
against FPS recovery. Precise M-owned implementation issue:
[Issue #20 comment](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20#issuecomment-7641893655).

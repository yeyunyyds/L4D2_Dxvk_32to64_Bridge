# IPC3 S3 · Plan 2.0 · Actual DXVK stage decomposition

**Source of truth:** `experimental/ipc-3.0-pscs/docs/IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md`,
plan SHA `fa736a3f0573ddff3859efc27d78abd5c29d1c2e` (2026-12-11).

**Node:** S3. **Scope:** public, pinned x64 DXVK + original C62 v5 uploads;
Host and Client unchanged, GPU completion and gameplay not measured.
**Build:** S3 research branch, opt-in `LDB_S3_DXVK_STAGE_PROBE=1`;
default off. **Do not merge or claim game FPS from synthetic tests.**

## Why this replaces broad speculative optimizations

- C71/S3: stack descriptors eliminate a transient Host allocation in C63,
  and its own MSVC tests pass. No measured end-to-end gain.
- C72/S3: exact per-batch typed COM cache passes genuine x64 DXVK tests.
- C73/S2: semantically overlapping per-batch COM cache, independently
  switchable and with different cache capacity. **Do not combine with C72/S3**
  until ABBA with identical DXVK version, input and routes establishes a
  reproducible net gain beyond probe noise. Prefer one gated implementation.
- C73/S3: borrowed published-last Unlock; genuine Host and x86 Client build
  passed; full 8-frame ON/OFF pixels match; **the borrowed path had zero
  pre-/post-Reset actual Host receipts** in
  [#48896342266](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48896342266).
  The paired-process test failed its crucial execution gate. Do not present
  this as a working zero-copy implementation or scale it until real workload
  hit frequency is established.
- The older C69/C70 report showed Host flush QPC totals orders of magnitude
  larger than nested merge + submit; process startup/scheduling exposure can
  dominate. This is insufficient basis for a new queue or IPC rewrite.

## S3 probe: a genuine public DXVK v5 receiver

`scripts/prepare_s3_dxvk_stage_probe.py` source-locks the actual pinned
public DXVK receiver after the C45/C48/C50/C51/C62 overlays, instruments
C62's receiver and *real* `D3D9DeviceEx::C62ApplyNativeBufferUploads`,
and exports an independent read-only
`LdbDxvkS3ReadStageStats`. The public DXVK v5 submit ABI is unmodified.

- `receiver_qpc` is inclusive, includes marker/ownership/preflight,
  execution and receiver release, plus probe overhead.
- `marker_qpc`: DXVK device marker QueryInterface.
- `preflight_qpc`: all resources/type/device/size checks, including
  the selected existing S3 C72 cache.
- `apply_qpc`: full call into original DXVK C62 apply body.
- `device_wait_qpc`: obtaining the ordinary DXVK device lock.
- `device_held_qpc`: body within that device lock, before destructor.
- `lock_buffer_qpc`, `memcpy_qpc`, `unlock_buffer_qpc`: nested
  original D3D9 LockBuffer/copy/UnlockBuffer calls. All byte counters are
  per *physical DXVK v5 write*, not original x86 IPC transport bytes.
- `thread_cpu_100ns`: per-receiver-call `GetThreadTimes` CPU consumption,
  separate from wall QPC. Thread CPU timer resolution may be coarse.
- No per-write text logs; a bounded stack-local timer scope rolls up into
  atomic counters at the end of each v5 submit. Probe OFF skips QPC/CPU
  acquisition and leaves all counters zero.

**Do not sum nested phases:** `device_held` includes Lock/copy/Unlock;
`apply` includes wait+held; `receiver` includes preflight+apply.
Subtracting these for missing components is also imperfect due to probe
overhead, RAII and scheduling. Percentages are diagnostic, not root-cause
proof until independently replicated.

## Test design

`tests/ipc-3.0/dxvk-direct/s3_real_dxvk_stage_profile.cpp` calls the
*actual* modified DXVK v5 export, creates/replaces real DEFAULT+DYNAMIC
VB/IB resources, performs 19 ordered DISCARD/NOOVERWRITE writes per
successful batch, verifies full 128x128 pixels against D3D9 scalar and
rejects three invalid batches per cycle. 24 independent cycles per process.

`scripts/run_s3_dxvk_stage_profile.py` executes four independent processes
OFF/ON/ON/OFF with the same DLL and exact test. Every run must produce
24 identical full-frame hashes; each instrumented run must show 24 accepted
and 72 preflight rejected submissions, 456 actual Lock/copy/Unlock
operations and exact copied-byte conservation. It records raw round-wise
counts and frequencies in `s3-stage-results.json`, not only a success word.

There is no Reset in this **24-resource-cycle DXVK-only** test: each cycle
replaces VB/IB and validates resource lifetime. Real paired-process
Reset already has independent C62/C63/M71 tests. This must never be
misrepresented as a Reset benchmark.

## Current result and next decision

Until real CI completes, status is **implemented / CI not yet established**.
No in-game P99, no >50ms long-frame count, no Vulkan GPU completion,
no Host CPU timing. All these unknowns must remain `null`.

If preflight and device-lock consumption is only a small share, stop
developing more caching/locking micro-variants. If any stage dominates,
first compare the stage time to uninstrumented caller QPC and repeat
the same input with existing S2 C73 opt-in cache before selecting the
single downstream implementation. M alone integrates shared Host/Client
and creates real-game experimental packages; S4 independently validates.

## Minimal M handoff — not implemented by S3

S3 does not modify M's shared Host entry or Client dispatcher. To complete
the full Host + DXVK attribution in M's paired-process integration, M can
optionally query the read-only `LdbDxvkS3ReadStageStats` export before and
after a synchronous v5 call (checking version and struct byte size) and
capture the *same Host thread* QPC and GetThreadTimes at four boundaries:
1. resource-ID lookup/type/GetDevice in the Host map;
2. validated shared input -> Host-owned C63 staging memcpy/arena;
3. receiver v5 call entry -> return, including all DXVK work and waiting;
4. Host end-of-published-read credit/queue completion.

Record **disjoint** Host-exclusive boundaries, plus DXVK nested counters as
children of receiver submission; a pending batch can span multiple Host
packets, so never assign a full flush time to each original packet. Persist
session, Host pid, device/reset generation, published sequence/UID interval,
physical buffer write count/byte count, original IPC bytes and each config
flag. If v5 submissions can occur concurrently on other threads, cumulative
snapshot *deltas are not per-call proof*; use a per-call scoped receipt under
the existing Host serialization instead of forcing a new global device lock.

S4's actual presented-frame P99, 50-ms long-frame count and GPU/device
completion have independent time sources; do not infer them from QPC draw,
Present-return or the DXVK v5 receive timestamp. Any stage without measured
data must remain `null` in merged evidence.

The S3 probe instrumentation adds QPC and thread CPU calls. A probe-ON
wall-time increase by itself is not an algorithm regression; the probe-OFF
caller QPC plus independent overhead/noise bounds is the control. If a
specific stage truly dominates, S3 will select **one** isolated optimization
and rerun the same measurement. Until then no speculative lock removal,
larger queue or extra batched-write scheme is nominated.

## First actual-DXVK ABBA receipt (S3 profile v1, 2026-12-11)

[Real pinned-DXVK CI #48902031225](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48902031225)
**PASS** for full DXVK compile, original C62 pixel test, stage overlay,
and 4-process OFF/ON/ON/OFF eight? **24-cycle per process** full
128x128 pixel parity. Raw artifact:
`s3-ACTUAL-DXVK-V5-STAGE-PROFILE-NOT-GAME-48902031225`.

- OFF caller v5-success timings: 0.0756, 0.0813 ms / 24 calls.
- ON caller v5-success timings: 0.1506, 0.1622 ms / 24 calls.
- All four modes: 24 success batches, 24 pixel-cycle matches,
  19 VB/IB updates per valid batch and 72 wholly rejected input
  submissions per process. ON profile count: 456 physical Lock/Unlock,
  2,208 actual copied bytes. No evidence of an improved intrinsic CPU path.
- **Important first-pass instrumentation flaw:** the original
  `receiver_qpc` (0.2713 and 0.3102 ms in ON modes) aggregates
  **24 successes plus 72 intentionally rejected preflight calls**.
  Comparing that number to the 0.1506/0.1622 ms external caller time
  around **only successful** submits would violate inclusive-scope
  accounting. It must NOT be treated as a DXVK timer regression or
  bottleneck ratio.
- ON caller took roughly 2x OFF in this tiny synthetic workload.
  The probe's per-record timers have material overhead. The receiver
  thread CPU delta was below `GetThreadTimes` resolution (zero),
  which is **unavailable**, not proof of zero thread CPU.
- S3 profile receipt v2 separates successful/rejected descriptor
  attempts, receiver wall, and preflight QPC, and rejects impossible
  same-scope totals; the retest is still an independent gate.

**Decision:** no performance optimization selected from v1; do not
estimate real L4D2 time savings or stage percentages from these
unmatched or probe-distorted durations.

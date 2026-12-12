# IPC3 · S3 stage v3 — actual DXVK mapped-buffer staging branch control

**Plan:** Remote-DXVK 2.0, authoritative plan SHA
`fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**Owned by:** S3 independent pinned-public-DXVK upload staging.
**Branch:** `research/ipc3-s3-dxvk-staging`.
**Runtime defaults:** unchanged; `LDB_S3_DXVK_STAGE_PROBE` is OFF.

## Hypothesis to test, not to assume

The pinned public DXVK `D3D9CommonBuffer::DetermineMapMode` selects
`D3D9_COMMON_BUFFER_MAP_MODE_DIRECT` for **DEFAULT+DYNAMIC** buffers when
`d3d9.allowDirectBufferMapping=True` (the documented default); it
selects backed `BUFFER` mode if that option is explicitly disabled.
Only the latter can reach DXVK's
`D3D9DeviceEx::C62UnlockBufferUnlocked → FlushBuffer`, when dirty
DEFAULT buffer data is not deferred to Draw.

`D3D9DeviceEx::FlushBuffer` includes `ThrottleAllocation`,
`AllocStagingBuffer`, a **second CPU memcpy** of a dirty range,
`EmitCs` of an eventual Vulkan buffer copy, and tracking/flush hints.
This second CPU copy is **conditional**, not inherent to all C62
Host→DXVK v5 uploads. `EmitCs` records a command, and is **not**
proof of Vulkan queue submission or completed GPU execution.

## Independent implementation

On top of previously passed v2 receiver/preflight/LockBuffer telemetry,
v3 counts under the same bounded one-v5-call local scope:

- direct-map vs BUFFER-mode `UnlockBuffer` after lock count reaches zero;
- actual `FlushBuffer` entrances; successful staging alloc calls/bytes;
- staging CPU memcpy calls/bytes; subsequent `EmitCs` calls.

It does not alter buffers, resource ownership, locks, ABI, shared Host
entry, x86 Client, or ordinary DXVK fallback. Counters are zero when
`LDB_S3_DXVK_STAGE_PROBE` is not enabled. On probe enabled:
`buffer_mode_unlocks + nonbuffer_mode_unlocks == v5 actual unlocks`,
and all completed FlushBuffer calls must have matching staging alloc,
staging memcpy and CS recording counts. Reject invalid/partial batches
without replay. `LdbDxvkS3ReadStageStats` is read-only, size/version
checked, v3; v5 itself unchanged.

## Same workload, independent positive control

Pinned [public DXVK](https://github.com/doitsujin/dxvk) x64 DLL
with the C45/C48/C50/C51/C62 overlays, same v5 ABI and same test:

1. `DXVK_CONFIG="d3d9.allowDirectBufferMapping = True"`
   (default-compatible **direct-map test**).
2. `DXVK_CONFIG="d3d9.allowDirectBufferMapping = False"`
   (**forced-backed path as diagnostic control ONLY**).

Each map mode runs **OFF→ON→ON→OFF**, four separate x64 processes,
24 exact full 128×128 readback cycles/process (19 physical
DISCARD/NOOVERWRITE writes per successful batch), 72 wholly rejected
preflight calls/process, identical fixed upload bytes/IDs/flags/Draw,
resource recreation, and full-frame pixel equality. Both config
variants must render identically and preserve v5 receipts. The direct
mode's added staging copy count must be zero; the buffer variant must
execute 456 `FlushBuffer` and subsequent `AllocStagingBuffer`,
`memcpy`, `EmitCs` paths per observer-ON process. The positive
control ensures missing timestamps do not mean the probe never ran.

**Data:** `s3-stage-results.json`,
`s3-buffer-stage-results.json`, `s3-mapping-parity.json`
attached to the
[S3 v3 actual DXVK workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-s3-dxvk-stage-profile.yml).
Status: **source implementation and CI submitted; actual dual-mode run not
yet confirmed at this document version**.

## Interpretation and constraints

This is deliberately NOT an A/B benchmark recommending a different
DXVK device configuration. The two variants intentionally select
different GPU memory mapping/staging implementations; timings are
software-Vulkan synthetic wall-clock and affected by sampling.
Different Vulkan drivers, memory types or `cachedWriteOnlyBuffers`
can change the real CPU byte-write cost despite equal pixel output.
Even a perfect forced-backed positive control does not establish
that real L4D2 Host v5 gameplay used backed mode.

If default-map actual counter is zero, stop treating extra
`FlushBuffer` staging as an unconditional mainstream cost. Focus
next on **actually measured** Host consumer stalls/queue age,
the single mapped-buffer memcpy and original DXVK commands, or
whatever M75/M76 + S4 identify. Do not introduce new queue capacity,
GPU lock bypass, risky shared-pointer lifetime, or v5 ABI.
Any stage not observed (GPU submit completion, game Present-to-display,
Host memory copy CPU, per-frame latency) remains **null**.

## Actual pinned public DXVK result — validated

[Real modified x64 DXVK eight-process CI #48906089850](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906089850),
tested code SHA `5ecc7e9b4ae6e427a1b5bb59b0f601d34b3edd16`: **SUCCESS**
for pinned public source, C45/C48/C50/C51/C62 overlays, real
v3/v5 ABI, original C62 pixel parity, both DXVK map modes and exact
full-frame parity **192 cycles total** (4 processes × 24 cycles × 2
mapping modes). Test readbacks all matched.

| Per probe-enabled process (24 accepted v5 batches, 72 rejected) | DIRECT (default-compatible) | forced BUFFER |
|---|---:|---:|
| Physical v5 updates / Lock and Unlock calls | 456 | 456 |
| Original v5 CPU memcpy bytes | 2,208 | 2,208 |
| After-Unlock DXVK FlushBuffer calls | **0** | **456** |
| Secondary staging CPU memcpy bytes | **0** | **2,208** |
| Secondary staging allocation calls | **0** | **456** |
| DXVK buffer-copy `EmitCs` requests | **0** | **456** |
| Full 128×128 image hashes | equal | equal |

All rejected preflight batches performed zero writes, and ON/OFF
routing/accepted count remained unchanged. Each mapping mode had
two probe-enabled and two probe-disabled executions (ABBA).
Raw `s3-stage-results.json`, `s3-buffer-stage-results.json`,
`s3-mapping-parity.json` are attached to the CI artifact.

This verifies the **conditional existence** of the secondary
CPU staging memcpy and the collector's positive control. Under
DEFAULT+DYNAMIC + default direct mapping it is zero and should not
be treated as an unconditional v5 bottleneck. On an intentionally
backed mapping it occurs once per completed Unlock in this synthetic
workload, with equal original input and pixels.

OFF caller medians were ~0.0567 ms for direct vs ~0.16085 ms for
forced-buffer over 24 successful calls; ON probe medians ~0.1405
and ~0.2265 ms, respectively. **DO NOT turn this into a hardware/game
speedup claim:** the configuration intentionally changes DXVK GPU
memory/staging implementation, the test uses Lavapipe software
Vulkan, and the observer itself has significant fixed overhead.
`EmitCs` is a CPU command-stream enqueue, not a GPU completion
or timestamp. Real game P99, real game cache modes, Host CPU and
Vulkan GPU completion remain `null`.

**Disposition:** retain the existing default DXVK mapping, do not
optimize an absent extra staging copy on the mainstream C62 v5
path. The next meaningful risk to verify is the separate whole-
buffer DISCARD counter / DXVK `ThrottleAllocation` and fence
path (30 MiB per-submit, 90 MiB in-flight x64 thresholds), but
this is only a source-level hypothesis until bounded activation
and real game long-frame evidence exist.

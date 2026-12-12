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

# S3 plan 2.0 · Official DXVK v2.6.1 global staging vs effective DISCARD

**Engineering owner:** S3 independent downstream DXVK research.
**New baseline chosen centrally:** official doitsujin/dxvk
`2b1a284f8453baa2bd193709b67e5183074c74ba`
(tag v2.6.1), per main plan 2.0
`fbd705b987510905f16bea974133e279c6067944`
and central decision commit
`654e993556da59511b189ca760b855e2e0394b47`.
**New independent branch:**
`research/ipc3-s3-dxvk261-global-staging`, created from
`experimental/ipc-3.0-pscs`. **No Client, Host, PSCS,
v3/v4/v5 ABI, game install, stable-release or ordinary app
behavior changes.**

## The original-source change that invalidates old S3 30/90MiB claims

Previously passed S3 V4–V7 synthetic 48MiB/DISCARD/fence tests
were on a different, now-historical upstream source
`167f9de161a4f1b71a5e53f6202ac3d241952ae1`
(old custom 3.2.1). That source's original D3D9
`LockBuffer` could increment
`m_discardMemoryCounter += desc.Size` and invoke
`ThrottleAllocation()` on an effective dynamic
`D3DLOCK_DISCARD`. The original allocator then used roughly
30MiB per-submit / 90MiB in-flight pressure guards.

**Official DXVK v2.6.1 source is not that architecture.** The
original `LockBuffer` still has effective
`D3DLOCK_DISCARD` after original D3D9 corrections and performs
`DiscardMapSlice`, but it **does not** add full descriptor size
to `m_discardMemoryCounter` or invoke `ThrottleAllocation`
because those old members/paths are absent. Instead,
`D3D9DeviceEx::WaitStagingBuffer()` looks at
`m_stagingBuffer.getStatistics().allocatedTotal`.
Its x64 `StagingBufferSize` is **4MiB**, with
`MaxStagingMemoryInFlight = 4MiB×16 = 64MiB`
(16MiB on 32-bit hosts), and eager-flush request threshold
of `MaxStagingMemoryInFlight/3` (x64 ≈21.33MiB).
Only the original **texture upload path
`UpdateTextureFromBuffer`** and the original **backed-map
buffer `FlushBuffer`** explicitly call
`WaitStagingBuffer` in this original source. The actual fence
occurs when staging `allocatedTotal` exceeds in-flight guard,
not solely because a dynamic VB `desc.Size` is large.

Original effective-buffer DISCARD on direct-mapped DEFAULT
+DYNAMIC+WRITEONLY VB can execute without a `WaitStagingBuffer`
call at all; `d3d9.allowDirectBufferMapping` defaults true
on this upstream. Forced backed mapping is a **test-only control**
to validate the distinct original `FlushBuffer` + staging
allocation behavior, **not** a proposed game configuration.

This is a **source-level confirmed difference**, not yet a
benchmarked or displayed-frame comparison.

## Actual S3 v2.6.1 isolated deliverables

- `experiments/ipc-3.0/dxvk261/s3_dxvk261_global_staging.h`:
  fixed atomics and TLS route-tagged original fence counters.
  Original effective mapping DISCARD calls and descriptor
  bytes are separate from original staging allocation
  requests and logical upload bytes. Every exported field is
  read-only. Global native D3D9 coverage **includes** public
  scalar D3D9 calls; unlike old V6, it is not gated to the
  optional custom C62 v5 callback.
- `scripts/prepare_s3_dxvk261_global_staging.py`:
  source-locked clean official upstream v2.6.1 only, no stack
  of old C45/C62 injection. Instruments original call sites
  while retaining the same two original staging wait calls,
  same original Vulkan `waitForFence` function call,
  same `DiscardMapSlice`, original shader/Draw behavior,
  all original flush/allocator thresholds and API semantics.
  Diagnostic opt-in: `LDB_S3_DXVK261_OBSERVER=1`, **OFF by
  default**. It adds a read-only x64 diagnostic export
  `LdbDxvkS3StagingV261StatsV1`, independent of any v3/v4/v5
  ABI. It refuses wrong public upstream, dirty originals,
  duplicate overlay and source-anchor drift.
- `tests/ipc-3.0/dxvk261/s3_real_dxvk261_native_staging.cpp`
  and `scripts/run_s3_dxvk261_native_staging.py`: original
  real D3D9 CreateDevice/DEFAULT+DYNAMIC VB Lock/Unlock/Draw
  and full 128×128 pixel tests. Five independent modes:
  HWVP+DIRECT observer OFF/ON, HWVP+backed observer ON,
  SWVP+DIRECT observer ON, HWVP+DIRECT repeat ON.
  Same binary and triangle, all pairs require correct
  resource/input identity and frame hash. The backed-map
  case must show original **staging bytes** independent of
  original **effective direct DISCARD map** count. A SWVP
  case must show original SWVP-only DISCARD masking.

## Tests and interpretation

[Independent real official upstream **source-only**
CI #48939338487](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939338487)
**SUCCESS** on tested commit
`f2fe5d6d85c2ad80ad8cbd7b2babb24c31691026`.
It actually checked out public v2.6.1, pinned HEAD, applied
source overlay, checked absence of old discard counter and
retention of original `WaitStagingBuffer` / `waitForFence`,
and rejected duplicate/dirty source via negative cases.
**It does NOT compile or render x64 D3D9.**

Windows MSVC compile + Linux strict receipt parser:
[fast gates](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-s3-dxvk261-fast-contract.yml).
Genuine official x64 DXVK build and original D3D9
HWVP/SWVP/DIRECT/backed same-frame five-process proof:
[real CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-s3-dxvk261-real-d3d9.yml).
These actual compile/runtime results **must** be explicitly
reported by their real CI completion and tested SHA; source-only
green is not enough to import into M79.

### Strict decision and current user-game blocker

Neither source-only success nor future genuine Lavapipe pixel
parity measures real L4D2 Host queue, GPU completion, hardware
driver wait, displayed-frame P99 or FPS. M79's real game
`AppHangB1` is an independently observed **Client
unresponsive/closed** WER classification, not proven caused
by DXVK, the earlier 1×1 DXT1 CreateTexture INVALIDCALL,
or any original GPU fence. S3 is not changing shared Client
wait/reply logic or attempting to repair that hang without a
hung-thread stack or other correlation. The first M79 A
session used native scalar D3D9 and old package build; it
cannot be relabeled as an official v2.6.1 probe observation.

Once S3 actual 2.6.1 build/pixel controls succeed and M/S1
have a separately fully accepted same-source Host/receiver,
a **separately versioned**, bounded shutdown summary on
the **actual loaded 2.6.1 DLL** may be reviewed by M/S4.
Do not mix DLL versions, import the old S3 V6 export name,
force D3D9 device VP flags, change the 64MiB staging guard,
skip an original fence, claim a 28FPS gain, or ask for a
standalone extra game install. Old source results remain
historical evidence rather than current numerical forecasts.


## Completed real official DXVK v2.6.1 image and staging proof

[Authentic x64 MSVC public DXVK v2.6.1 real Vulkan/Lavapipe
CI #48939509054](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939509054)
**SUCCESS**; actual tested code SHA
`3e160c832e188b1cedec86a679df9162806982bd`.
Custom `d3d9.dll` was compiled from the exactly pinned official
upstream with the **independent S3 global read-only observer only**:
no custom C45/C62/v5 receiver, no x86 IPC or Host.

Five fresh same-binary **original public D3D9** processes,
each with exactly 2 × Lock(D3DLOCK_DISCARD) / memcpy /
Unlock operations on a 1MiB DEFAULT+DYNAMIC+WRITEONLY VB,
one original DrawPrimitive, and exact 128×128 D3D9 color
readback. Every mode drew **4,753** colored pixels and identical
full-frame FNV hash `68af1b8b6b256d8f`.

| Actual CreateDevice / MapMode / observer | Original effective direct-mapped DISCARD calls | Logical original DISCARD descriptor bytes | Actual original `AllocStagingBuffer` requests | Requested staging bytes | Original `WaitStagingBuffer` checks |
|---|---:|---:|---:|---:|---:|
| HWVP + DIRECT / OFF | **0 recorded** | 0 recorded | 0 recorded | 0 recorded | 0 recorded |
| HWVP + DIRECT / ON | **2** | **2 MiB** | **0** | **0** | **0** |
| HWVP + BACKED / ON | **0** | **0** | **2** | **2 MiB** | **2**, Buffer path |
| SWVP + DIRECT / ON | **0** | **0** | **0** | **0** | **0** |
| HWVP + DIRECT / ON repeated | **2** | **2 MiB** | **0** | **0** | **0** |

These are actual **D3D9 original code-path counts** from DXVK,
not synthetic counter initialization. Both probe-ON DIRECT sessions
agree, and the OFF reference produces identical pixels and zero
recorded counters. Full invalid export pointer/size rejection passed.
Each route sum reconciles with the original staging Wait count.
Original HWVP/SWVP CreateDevice BehaviorFlags are read and
verified, not guessed from external configuration.

**Interpretation**: Under this small fixed workload, direct dynamic
mapping uses original `DiscardMapSlice` without entering
`WaitStagingBuffer` at all; forced backed map takes a
2 × 1MiB staging upload path with `WaitStagingBuffer`
checks even though the external source wrote only 2 × 60 B.
SWVP masks the effective DISCARD, so zero logical direct-DISCARD
counters does not mean no per-Draw vertex copy later.
These results are local to this pinned upstream, exact D3D9
flags, forced config test and software Vulkan environment.
No actual GPU fence wait fired in this small workload.
Neither 2MiB logical descriptor size nor 2MiB staging request
means that physical VRAM consumption or CPU copy time is known.

Raw GitHub Actions artifact:
`s3-OFFICIAL-DXVK261-GLOBAL-STAGING-NOT-GAME-48939509054`
(artifact ID `16602141467`), including real per-process output,
overlay source identity and compiled Meson logs.

Fast independent original MSVC C++ compile and receipt
mutation-negative tests [#48939545368](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939545368)
**SUCCESS**, source-only original pinned source check
[#48939338487](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939338487)
**SUCCESS**. This completes the **standalone S3 global staging
observation mechanism** on the new official upstream; S1
receiver port and M Host integration remain distinct future
gates.

### Another original CPU path outside the staging probe

Inspecting the SAME official v2.6.1 `D3D9DeviceEx::UploadPerDrawData`
shows software-vertex-processing and selected system-memory VBs
can copy original bound buffer vertex ranges via
`AllocUPBuffer(totalUpBufferSize)` into a **separate UP ring**
before the Draw. This path does **not** necessarily call
`WaitStagingBuffer` and does not increment the direct
mapping DISCARD counter. The new independent S3 child
`research/ipc3-s3-dxvk261-updraw` aims to test that
original source path with separate read-only counters
and native D3D9 pixel proof. A zero staging Wait cannot
exclude this per-Draw CPU copy, GPU driver work, or other
original DXVK stalls. Do not add both totals as independent
GPU memory, and do not call any of these displayed-frame
P99 or a measured speedup.

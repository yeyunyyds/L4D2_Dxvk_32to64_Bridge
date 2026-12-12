# S3 official DXVK v2.6.1 · distinct per-Draw bound-buffer UP copy path

**Plan:** Remote-DXVK 2.0, central official baseline decision
`654e993556da59511b189ca760b855e2e0394b47`.
**Source:** exactly pinned public upstream DXVK tag v2.6.1,
commit `2b1a284f8453baa2bd193709b67e5183074c74ba`.
**Owner:** S3 independent original x64 DXVK downstream research.
**Branch:** `research/ipc3-s3-dxvk261-updraw`, child of
`research/ipc3-s3-dxvk261-global-staging`.
No game Source SDK code or shared LDB Host/Client edits.

## Original code semantics — not speculative rendering

The original public DXVK v2.6.1 `D3D9DeviceEx::UploadPerDrawData`
is called for Draw with bound VBs or IBs. It can decide to
upload a temporary buffer when the bound source comes from an
original D3DPOOL_SYSTEMMEM+D3DUSAGE_DYNAMIC buffer or from the
software-vertex-processing path. It computes
`totalUpBufferSize` from the **actually needed vertex and
index ranges**, obtains **a separate `AllocUPBuffer` slice**,
then copies vertex/index data via original `std::memcpy`
or element-stride-aware loops and binds the new UP slices.
This is distinct from all of:
- `LockBuffer`'s post-D3D9-flag effective
  `DiscardMapSlice` whole-buffer logical descriptor size;
- `FlushBuffer`'s actual `m_stagingBuffer` copy path
  and its original `WaitStagingBuffer()` threshold checks;
- GPU completion or physically displayed frames.

The S3 original global staging probe in the parent branch has
already [compiled and passed five actual D3D9
full-frame controls #48939509054](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939509054):
HWVP DIRECT=2 effective DISCARD map calls but 0 staging;
HWVP backed=0 effective direct map, 2×1MiB staging requests;
SWVP DIRECT=0 effective DISCARD and 0 staging.
**These zero SWVP counters do not imply zero draw-side CPU copy.**
The corresponding actual game Device BehaviorFlags remain unknown.

## Independent additive UP observer

`scripts/prepare_s3_dxvk261_per_draw_up.py` is an exact pinned
upstream source lock after the already source-accepted parent
global staging observer. Only one original
`auto upSlice = AllocUPBuffer(totalUpBufferSize);` site
gets an opt-in, atomic logical byte receipt. The original
allocation and memcpy count/order, return behavior, Draw,
lock, shaders, staging memory and fences are unchanged.

Additive x64 export:
`LdbDxvkS3UPPerDraw261StatsV1`, schema version 1;
opt-in `LDB_S3_DXVK261_UPDRAW=1`, **OFF by default**,
independent of the global staging toggle. Snapshot counts:
- original bound VB/IB UP draw calls and exact *requested*
  UP logical total bytes;
- separately original bound vertex bytes and index bytes,
  conserving `total == vertex+index`;
- original calls only in SWVP and positive VB/IB involvement;
- max one-Draw requested UP bytes.

Counters are fixed relaxed atomics and a **quiescent** snapshot
is preferable when eventually installed in a matched Host.
There is no per-Draw event output, new heap allocation,
GPU API wait, extra copy, or original renderer policy change.

## Standalone exact offline validation

Original public D3D9 test `s3_real_dxvk261_native_staging.cpp`
now reads BOTH x64 exports. It captures UP counters immediately
around one original `DrawPrimitive`, in addition to the
parent's exact two public VB Lock/Unlock observations.
Five independent same-binary modes:
HWVP DIRECT diagnostic OFF/ON, HWVP forced backed ON,
SWVP DIRECT ON, and repeated HWVP DIRECT ON. All must
produce the exact same full 128×128 colored triangle.

**Expected original copy for the tiny SWVP example:**
three 20-byte screen-space colored vertices = **60 bytes**
of bound-VB UP allocation once for one Draw, 0 index bytes.
HWVP DEFAULT+DYNAMIC bound VB should require **no**
UP-per-Draw copy. Both could independently incur other
graphics processing; this measures a logical request only,
not cost in milliseconds.

The separate wrapper `run_s3_dxvk261_per_draw_up.py`
is fail-closed on invalid/bad-size exports, unexpected
Device BehaviorFlags, UP byte inconsistencies,
SWVP/HWVP branch violations, and pixel differences.

[Real official v2.6.1 clean source overlay CI
#48940166793](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48940166793)
**SUCCESS** at tested SHA
`1c0a987aa13be0227bddd2ef809606a1e71cc047`.
Original count of `AllocUPBuffer` and `std::memcpy`
sites unchanged; original wait/fence signatures retained;
duplicate overlay rejected.

[Independent actual MSVC x64 C++ compile plus Linux strict
UP receipt negatives #48940467639](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48940467639)
**SUCCESS** at source SHA
`7fc84b298cbbd7386a7f32c4708a8df740245be7`.
An earlier run #48940341109 failed because the **test
file** used an escaped literal newline between two include
statements; the exact issue was fixed in the new source
and that MSVC gate turned green. Not a DXVK source bug.

[Full genuine x64 DXVK compile + Vulkan original D3D9
five-process real UP copy and full-pixel
CI #48940467647](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48940467647)
**COMPLETE SUCCESS**, tested source SHA
`7fc84b298cbbd7386a7f32c4708a8df740245be7`.
One exact official x64 DXVK v2.6.1 D3D9 binary, independently
compiled via MSVC with only S3 V8+V9 isolated read-only
overlays, real Vulkan/Lavapipe, **five fresh original
public D3D9 processes**, each two real 60-byte
DEFAULT+DYNAMIC VB Lock/memcpy/Unlock writes and
one original DrawPrimitive. Exact 128×128 raster
pixel hash `68af1b8b6b256d8f` in **all five**
processes (4,753 actually colored pixels).

| Real original D3D9 mode | Effective DISCARD (mapping) | Original staging allocation requests | Original per-bound-Draw UP requests |
|---|---:|---:|---:|
| HWVP DIRECT OFF | 0 **recorded** | 0 **recorded** | 0 **recorded** |
| HWVP DIRECT ON | 2 | 0 | 0 |
| HWVP BACKED ON | 0 | 2 (each 1MiB logical staging request) | 0 |
| SWVP DIRECT ON | 0 | 0 | **1, exactly 60 bytes bound VB** |
| HWVP DIRECT ON repeat | 2 | 0 | 0 |

The SWVP UP ring request is **60 logical bytes**, all
from the original 3×20-byte bound vertices, **zero index
bytes**. HWVP cases have zero UP requests and SWVP
does not enter the original staging or effective-DISCARD
observer for this test. Bad snapshot pointer/size rejected.
Original D3D9 `BehaviorFlags` checked for exact SWVP/HWVP
mode, no forced behavior changes to any user's actual game.

Same binary original PE SHA256
`b069e2025a4be78eec2ce30fc3709c83f8544926b43e7d1e636433afaee1ce1e`.
Original CI artifact
`s3-OFFICIAL-DXVK261-UP-PER-DRAW-NOT-GAME-48940467647`,
GitHub Actions artifact ID `16602980775`, contains
`s3-dxvk261-updraw-real.json` and manifests.
This is **actual official v2.6.1 code execution + full
raster correctness**, not a game/HW GPU wait cost measurement.
The observer reads the original amount requested by
`AllocUPBuffer`; it is not a timer, independent GPU
buffer allocation count or proven game bottleneck.

## Integration boundary

S1 exclusively owns full custom v3/v4/v5 receiver migration
and original 2.6.1 source parity; M owns matching Host
and x86 Client integration and session/Reset provenance,
S4 independently validates displayed P99/long frames.
S3 does not claim any real game behavior or use the
old custom 3.2.1 allocator experiments as official
v2.6.1 evidence.

Even if positive in genuine Lavapipe, a single 60-byte
SWVP reupload is not a measured high-poly game bottleneck.
One in-game counter summary may only be considered
after M captures genuine game VP flags and matched
route, source SHA, and confirmed observer A/A overhead.
Do not force software/hardware vertex-processing,
modify UP memory capacity, disable fences or change
stable release defaults.

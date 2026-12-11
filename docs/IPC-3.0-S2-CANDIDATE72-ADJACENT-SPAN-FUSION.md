# IPC 3.0 S2 Candidate 72 — Host-owned zero-copy adjacent NOOVERWRITE fusion

**Isolation:** `experimental/ipc-3.0-s2-c72-span-fusion` based on the
`experimental/ipc-3.0-pscs` M71 tree; release `main` is untouched.
This is an S2 parallel research candidate, not a default-on runtime change.

## Bottleneck targeted

C63 already batches x86 dynamic VB/IB Unlock commands and copies their payload
once into a packed, Host-owned byte arena. Its DXVK v5 receiver still normally
runs one D3D9 Lock/copy/Unlock per update. C66/C68 can collapse a restrictive
DISCARD initialization followed by NOOVERWRITE patches within the initialized
region, but unrelated real-world NOOVERWRITE streams need not satisfy that rule.

C72 targets a **different** safe subset: two or more consecutive updates of
the same exact Host-local VB/IB resource, both `D3DLOCK_NOOVERWRITE`, with
perfectly adjacent logical offsets **and** physically adjacent Host-owned bytes.
It replaces those descriptors with one larger descriptor pointing into the
existing arena. No additional arena copy, allocation, reordering or byte
mutation is performed.

## Safety and explicit limits

- Full preflight proves a packed source arena: total byte lengths, exact
  pointer provenance, nonzero ID and resource, typed VB/IB, bounded offsets,
  recognized flags and maximum v5 sizes. Invalid input never changes outputs
  or the original arena.
- Merge never crosses DISCARD, ordinary lock, a gap, an overlap, another
  resource, COM identity change, or the 64-KiB v5 single-update limit.
- A C63 barrier before Draw/Destroy/Reset remains required; C72 is **not**
  authorized to cross an original Host command boundary.
- The x86 wire format and DXVK v3/v4/v5 ABI are unchanged. The source is
  always Host-local; there is no cross-process pointer forwarding.
- On successful *synchronous* native v5 execution, the Host may acknowledge
  the original logical updates. A partial native submit remains fatal, with
  no scalar replay. This header does not itself alter production Host routing.
- Fusion reduces the number of DXVK Lock/Unlock calls only in eligible
  workloads. It does not eliminate Client→Host IPC or the initial data copy,
  nor demonstrate gameplay FPS improvement.

## First gate

`test_c72_adjacent_nooverwrite_fusion.cpp` exercises the real C63
`Pending::flushWithArena` source, ephemeral-producer-buffer independence,
a seven-to-three mixed-resource positive case, strict rejected-pointer and
flag cases, 64-KiB limits, 4,000 deterministic randomized ordered buffer
replay comparisons, and fail-closed partial execution.

The Windows x64 CI workflow `ipc-3-c72-s2-span-fusion.yml` compiles and runs
the actual native headers with MSVC. This gate **passed** in
[Actions #48893288149](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893288149).

The separate `prepare_pscs_c72_host.py` overlay is runtime opt-in only under
both `LDB_C63_BUFFER_UPLOAD_V5=1` and `LDB_C72_ADJACENT_FUSE_V5=1`,
with `LDB_C66_MERGE_UPLOAD_V5=0`; the C66/C68 modes remain unchanged.
It instruments original vs actual physical writes and bytes, and strict
pre/post-Reset Host receipt markers after successful native submission.

The distinct `run_c72_s2_real_bridge_adjacent.py` runner uses three true
x86 Client/x64 Host/modified DXVK modes (ordinary Host, C63 v5, C72 v5),
requires eight full raster hashes across Reset to match, checks the actual
x64 Host and DXVK, requires byte-volume parity and a lower physical
DXVK update count in C72, and rejects any C72 receipt in other modes.
The Windows CI workflow is `ipc-3-c72-s2-real-bridge.yml`.

**Validation status (2026-12-11):** CPU owned-arena safety **PASS**.
Real paired-process [Actions #48895187038](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48895187038)
**SUCCESS**: the original 32-bit Bridge Client, real 64-bit Host and
modified x64 DXVK completed all eight full-frame pixel readbacks across an
actual Reset in the three separately launched modes: ordinary Host replay,
C63 upload-v5, and C72 adjacent-v5. The original run log contains
`C72_S2_VERIFIED_REAL_PROCESS_MODE adjacent-v5 frames=8 pre=True post=True`
and the terminal
`C72_S2_ACTUAL_X86_X64_DXVK_RESET_PIXEL_AND_WRITE_PARITY_PASS`.

**Measured synthetic workload:** original 152 logical VB/IB Unlocks
became **129 actual DXVK v5 updates** in C72 mode: 23 fewer updates,
approximately **15.13% fewer update calls**. Original/actual bytes
remain 736/736: this optimization does not remove the initial x86→x64
transfer, does not reduce byte volume, and has no demonstrated FPS
improvement. The separate real x86/x64 Host Release compile CI
[#48895665596](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48895665596)
also passed. Keep gameplay flag OFF; next require time-split and same-scene
foreground benchmark before claiming actual performance benefit.

**Earlier CI history:** first cross-process attempt #48893589331 failed
because the C72 header was missing from frozen source-identity accounting;
this was repaired without disabling the SHA256 gate.
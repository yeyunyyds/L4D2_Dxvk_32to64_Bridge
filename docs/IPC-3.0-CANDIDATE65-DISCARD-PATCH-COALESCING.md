# IPC 3.0 Candidate 65 — Conservative dynamic VB/IB DISCARD + NOOVERWRITE patch coalescer

**Branch:** `experimental/ipc-3.0-pscs`; **status:** isolated CPU semantic model and real **x64 DXVK drawing test step** passed, **NOT enabled in the x86 Client or the real Host**. Neither `main`, normal release, nor existing DXVK v3/v4/v5 API was changed for this candidate.

## Why C65 is separate from C62/C63

C62 already proves the real x64 DXVK v5 receiver can apply 19 ordered dynamic VB/IB Lock→copy→Unlock updates under a single device lock, and keep full Draw pixels identical to ordinary D3D9. C63/C64 is the separate live x86 IPC→Host integration and its real multi-Unlock batch proof.

C65 targets the remaining **per-update DXVK staging/upload work**. Under strict visibility barriers, repeated tiny NOOVERWRITE edits to a buffer can sometimes be applied to the first DISCARD's known initialized CPU bytes **before** its one eventual upload. For the original C64/C62 synthetic sequence there are 19 write records: a complete DISCARD on each of VB and IB, then 17 small NOOVERWRITE patches that remain entirely inside the first initialized byte region. Candidate C65 conservatively produces just **two** final DISCARD writes (VB and IB), preserving their exact final bytes for that sequence.

This is a **conditional coalescing proof**, not an assertion that every in-game buffer update is eligible or that discards are harmless in general.

## Exact restrictions

`experiments/ipc-3.0/dxvk-direct/c65_discard_patch_coalescer.h` accepts a short immutable batch **with no Draw, readback, resource state change, Reset, destroy, or synchronization between updates**. For each original resource ID/kind, the FIRST record must be a `D3DLOCK_DISCARD` write establishing all bytes that the coalescer will later modify. Every following record for that resource must be `D3DLOCK_NOOVERWRITE` and completely contained in that initial known-written range. It cannot extend the interval, change resource kind, carry unsupported flags, or start another DISCARD epoch. The algorithm owns all output bytes; it does not keep pointers into reused IPC data/shared memory. If any record is unsupported it rejects **the entire candidate**, leaving the original unmerged v5 route available.

It is deliberately more restrictive than real D3D9 semantics so no uninitialized shadow bytes are synthesized. The real Host must still enforce all C63 queue/barrier/resource-epoch guarantees before ever invoking this candidate.

## Verified evidence

- [C65 CPU-only Win32 MSVC model #48765502128](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48765502128) fully green. Original 19 ordered writes and 2 merged writes give byte-for-byte identical VB and IB storage. Negative tests reject repeated DISCARD, out-of-range patches, missing initial DISCARD, unsupported flags and identity-kind drift.
- [Actual x64 customized DXVK C65 test step within #48765458436](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48765458436) completed **success**. `test_c65_real_dxvk_merge.cpp` creates genuine D3D9 dynamic DEFAULT VB/IB objects, renders the original 19-Update public D3D9 Lock/Unlock baseline and a separate 2-Update direct v5 receiver version, and compares **the entire 128×128 pixel readback** across four fresh-resource life cycles. This is true DXVK rendering, not just CPU array equality.
- The overall run #48765458436 had **additional C64 paired-process steps in progress** when the C65 step was checked. A passing C65 step does not establish C64 real Host multi-Unlock aggregation.

## Remaining work

First make C64 prove genuine multi-record batches across the original x86 Client IPC wire in its real x64 Host, before/after Reset, with strict Host receipts and full-frame hashes. Then integrate C65 as an **independently opted-in candidate** only for C63 buffered updates satisfying all its data/epoch/barrier restrictions. Revalidate old Host→DXVK v5 unmerged versus merged mode in real paired-process tests and measure delivered updates, staged bytes, CPU cost and actual same-scene low FPS. A synthetic 19→2 result is an existence proof, **not** an observed game-wide reduction or measured FPS speedup.

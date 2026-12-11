# IPC 3.0 C62 — real DXVK dynamic VB/IB update batch (experimental)

**Branch:** `experimental/ipc-3.0-pscs`. **Status:** independent x64 DXVK prototype; real Client/Host integration not yet implemented. Main/release untouched; no installer produced. This design follows the earlier high-pressure finding of extremely frequent small VB/IB Lock→Unlock operations, not the already-verified C54–C61 State/Draw/Texture path.

## Original data path and bottleneck

The pinned **public, permissively licensed** Bridge Client's `LockableBuffer::lock` gives the x86 application a shadow, reserved IPC data region, or shared-heap slice. `unlock` sends the original resource handle, offset, length, lock flags and byte payload; its optimized mode already avoids some x86-side shadow copies. The original x64 Host handler for `IDirect3DVertexBuffer9_Unlock` and `IDirect3DIndexBuffer9_Unlock` looks up a buffer in `gpD3DResources`, then calls public `IDirect3D*Buffer9::Lock`, `memcpy`, `Unlock` **for each update**.

DXVK's public buffer Lock/Unlock wrappers both acquire a `D3D9DeviceLock` via `D3D9DeviceEx::LockBuffer/UnlockBuffer`. In backed mapping mode, a DEFAULT-pool `Unlock` also reaches `FlushBuffer`, which copies staged bytes and schedules a CS `copyBuffer`. In direct-map mode there may be no such copy; mapping mode, GPU timing and flags determine the result. Thus it would be incorrect to assume every Unlock produces exactly two full CPU copies, or that removing locks automatically removes staging and IPC overhead.

## Candidate C62: single-lock ordered upload batch

`scripts/prepare_c62_dxvk_buffer_uploads.py` source-locks to the same public DXVK revision used by C51. It extracts the exact implementations `C62LockBufferUnlocked` and `C62UnlockBufferUnlocked` from the public methods while leaving the original public D3D9 Lock/Unlock wrappers fully functional. The prototype `D3D9DeviceEx::C62ApplyNativeBufferUploads` acquires **one lock for the entire batch** and runs each update in original order: DXVK LockBuffer's original DISCARD/NOOVERWRITE logic → one exact byte copy → DXVK UnlockBuffer's original dirty range/staging handling. The single lock protects the entire sequence.

`c62_upload_receiver.h` introduces **separate ABI v5**, leaving previously proven DXVK v3 and experimental texture v4 intact. Its upload descriptors are x64-local, never IPC packets, and contain original resource ID, type VB/IB, offset, length, flags, a Host-local COM pointer and a Host-owned data pointer.

`c62_dxvk_buffer_upload_receiver.cpp` performs whole-batch typed `QueryInterface`, strong COM retention until return, matching `IUnknown` device identity, real descriptor bounds, D3DPOOL_DEFAULT+D3DUSAGE_DYNAMIC gating, and conservative flags. It rejects missing/stale/wrong-type/foreign-device/invalid-bounds batches **before any upload**. Limits: 128 updates, 64 KiB each, 1 MiB total. Failure after any mutation reports partial failure and forbids scalar replay. **This does not yet implement x86 IPC payload packing or collection in the live Host.**

## Actual DXVK equivalence test

`test_c62_real_buffer_upload.cpp` creates a real customized x64 DXVK D3D9 **multithreaded** device and tests four cycles of fresh VB/IB objects. Each cycle:

1. Produces two equivalent sets of dynamic DEFAULT buffers, baseline and experimental.
2. Sends 19 ordered updates (2 initial DISCARD, 9 two/four-byte NOOVERWRITE edits, and 8 single-byte NOOVERWRITE edits) including DISCARD initial allocation and 1–4 byte NOOVERWRITE edits, interleaved across VB/IB.
3. Baseline uses normal public D3D9 Lock→memcpy→Unlock per update; experimental uses **one C62 v5 batch** with the same ordered data.
4. Draws a genuine indexed triangle using each resource set and compares entire 128×128 readback buffers and colored pixel counts, not just return codes.
5. Rejects wrong resource kind, foreign device and late out-of-bounds record with `executed=0`, and releases both resource sets.

`test_c62_v5_exports.cpp` checks that both v3 and v5 are real exports, each negotiates its own fingerprint and rejects the other ABI.

**Fast x64 MSVC source build:** [CI #48760612220](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48760612220) passed; real DXVK live test is a separate build.

## What must follow if the live x64 proof passes

- Bridge transport adapter to collect **sequential, bounded** legacy Unlock payloads with correct per-record UID, resource epoch, offset, byte lifetime and order. Stop batching at any Draw, readback, SetStreamSource/Indices dependency, destroy, Reset or other semantics-changing command. Never send pointers across IPC.
- A matched x64 Host dispatch to v5 with fallback *only before any update is applied*. Maintain ordinary server command replies and diagnostics; protocol/capability negotiation must be explicit.
- A real x86 Client→Host→DXVK v5 A/B run with dynamic VB/IB updates **followed by** Draw and Reset. Confirm bytes, pixel hashes, absence of stale resources, Host v5 receipts and no hangs.
- A high-pressure same-scene FPS/CPU benchmark separating Client/IPC, Host upload, DXVK and GPU costs. C62's single lock reduces **lock transitions** in the prototype, but it does **not yet eliminate per-update memcpy, DXVK staging transfers or x86→x64 transport**. Actual improvement magnitude cannot be inferred until those measurements exist.

Avoid claiming performance gains based on successful synthetic pixels alone. Do not enable C62 in release or claim full dynamic VB/IB optimization until the actual game and host tests pass.

## Actual build gates, 2026-12-11

[Fast MSVC CI #48760612220](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48760612220) passed with `C62_SOURCE_LOCKED_NATIVE_VB_IB_BATCH_PROBE_PASS` and `C62_ACTUAL_MSVC_X64_BUFFER_UPLOAD_TEST_COMPILE_PASS`. This confirms the x64 standalone export/pixel probe sources actually compile. [Isolated modified-DXVK CI #48760466986](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48760466986) passed all C45/C48/C50/C51/C62 pinned source overlay steps, rebuilt actual DXVK x64 and passed the export negotiation step before entering the Lavapipe real-GPU test. **Do not mark live buffer-pixel equivalence successful until the C62 real DXVK Draw step completes.**

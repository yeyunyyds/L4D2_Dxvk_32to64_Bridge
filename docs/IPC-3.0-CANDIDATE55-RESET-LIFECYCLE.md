# C55 — real Bridge x86→x64 DXVK v3 Reset/lifetime barrier

**Experimental-only, default OFF, no L4D2 game install or FPS claim.**

## What has been added

- A separate x86 program `test_c55_real_bridge_lifecycle.cpp` loads the **actual** Bridge Client DLL. Unlike C52, no test-owned PSCS channel or x64 Host simulator exists: the original Client launches the matched, actual x64 `L4D2Bridge64.exe` and its customized DXVK v3.
- Sixteen real D3D9 Draw calls alternate indexed/nonindexed input, each recreating **fresh** default-pool vertex and index buffers and releasing them after unbinding. A synchronous `IDirect3DDevice9::Reset` divides the first eight from the second eight. The user RT/systemmem readback surface and held default backbuffer references are all released **before** Reset and recreated afterward.
- Every run captures both the colored-pixel count and a deterministic FNV-1a hash over **every one of 16,384 32-bit render-target pixel values** for each frame. Independent normal Host replay and optional direct-v3 runs must produce the same 16 hashes, not just the same non-background count.
- Two distinct Host proof gates: `C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS` confirms at least one actual resource-binding DXVK v3 Draw; **`C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS`** is emitted only if the same real Host successfully completed its real D3D9 Reset and then accepted a **new** resource-binding DXVK v3 Draw. Both must be absent from ordinary replay and present with direct-v3 on. Neither generic pixels nor a pre-Reset direct Draw can satisfy the post-Reset gate.
- The CI step uses the **exact same build** of the pinned custom DXVK DLL and the actual three-role Bridge binaries that passed C54. Evidence is uploaded even on failure; the experimental branch does not affect main.

## Proven / not proven

C54 has passed [real paired-Bridge CI #48741666240](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48741666240): each mode rendered four actual frames, each reporting `colored=4753`, and the Host bypass receipt was checked. The C55 code and CI gate have now been submitted, but **C55 execution should not be called successful until the separate full-frame-hash and post-Reset receipt both appear in a green run**.

C55 exercises release and create of fresh IDs through the original real Host maps, but **does not assert that the numerical source ID is reused** (Bridge handles can be monotonic). It does not yet cover concurrent releases racing active shared batches, cross-device COM object misuse, non-null shader objects, textures, shader constant payloads, StateBlock captures or game FPS. If Reset cannot complete, investigate which actual user/Host references remain before weakening this test; do not hide the failure behind the old renderer.

## Architecture next

The structural performance objective remains to remove the repeated per-record Host D3D9 frontend replay. C51→C55's resource+Draw path does not by itself cover the dominant unsupported state families, and C55 is a correctness gate before expanding those families. Do not revert to state dedup micro-optimization or release unvalidated modified DXVK binaries.

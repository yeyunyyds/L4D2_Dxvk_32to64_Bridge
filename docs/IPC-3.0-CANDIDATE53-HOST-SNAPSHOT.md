# C53 — one exact resource-ID snapshot source for production Host and x86→x64 test

**Scope:** `experimental/ipc-3.0-pscs` only; no main, backup or release change. Runtime remains default OFF (`LDB_C51_DXVK_RESOURCES=1` opt-in) and the DXVK v3 ABI remains unchanged.

## Architectural change

C51 already added a real x64 Host path that bypasses per-record Host D3D9 SetStreamSource / SetIndices / SetShader / Draw replay, but the independent C52 x86→x64 pixel test hand-filled the DXVK `ResourceRef` array. That left a correctness gap: the process test never exercised production Host's original-ID → Host-local COM map lookup.

C53 moves that lookup to `c53_host_resource_snapshot.h`, a bounded, typed, source-shared implementation called from BOTH the real Host overlay (`prepare_pscs_c53_host.py`) and the C52 process test. The real Host passes **the original** `gpD3DResources`, `gpD3DVertexShaders` and `gpD3DPixelShaders` tables. It borrows the existing original Native batch bytes and resolves each distinct (resource ID, type) only once into Host-local COM interfaces. Missing or malformed entries are rejected **before any DXVK execution**; an applied-batch failure remains fatal and is never replayed.

The shared snapshot does not create a lifelong cache, new IPC channel, additional reader, second UID stream, custom renderer or a second state engine. The DXVK v3 receiver retains responsibility for final COM type, device identity, full-batch validation and one-lock internal Draw/state execution.

## Distinct evidence gates

- **C52 real joined process:** a genuine x86 PSCS publisher sends the unchanged Native byte sequence inside an isolated PSCS Generic test envelope. The real x64 process resolves the resource maps with this new shared source and executes the actual customized DXVK v3 receiver. Tests check indexed/nonindexed rendered pixels, cross-process replies and UID rollover. That harness is NOT the production L4D2 client or Bridge server.
- **C53 real Host compile:** `ipc-3-c53-host-snapshot.yml` prepares the frozen upstream Bridge source, applies C46→C50→C51→C53 after the original Native overlay, and compiles all three original Bridge roles. Only x64 Host gets the experimental C46 compile flag. The new header participates in the exact source/build ID; its SHA-256 and default-off opt-in are verified. Unit tests reject missing/mutated Host mapping code.

**Status:** Source-level integration is implemented. Do not infer a full game/production-client session, full resource lifetime coverage, Reset safety, GPU speedup or FPS increase until both C52 and C53 CI are actually green and a separate joined *real Bridge Host* command-route run is completed.

**Next engineering gate:** genuine x86 Bridge Client creates the resource IDs via the normal D3D9 API; genuine x64 Bridge Host creates Host-local objects in its normal resource tables and receives PSCS Native Draw records; custom DXVK v3 executes them, with Reset / release / same-ID reuse barriers. Only after that should texture and variable shader constant families be migrated into larger Native→DXVK Draw batches. Avoid further RenderState dedup microtuning.

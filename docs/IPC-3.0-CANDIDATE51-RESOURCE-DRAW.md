# C51 — DXVK internal resource-bind to Draw execution

**Experimental branch only:** `experimental/ipc-3.0-pscs`; default OFF, not a release and no game FPS claim. This is the next vertical slice after C50 pixel parity on actual DXVK.

## Original 32-bit resource IDs, new 64-bit direct binding

Original PSCS Native lane 4 records stay exactly unchanged: `SetStreamSource` (opcode 148, four dwords: stream, original resource ID, offset, stride), `SetIndices` (152, one), `SetVertexShader` (140, one) and `SetPixelShader` (155, one). State and Draw opcodes and per-UID HRESULT remain identical to C50.

The original Host `gpD3DResources`, `gpD3DVertexShaders` and `gpD3DPixelShaders` already map source resource IDs to x64-local DXVK COM interfaces. C51 snapshots **distinct (resource ID, kind)** references once for each bounded Native Draw batch under the original reader lock; no raw pointer goes through x86 IPC, and no per-command Host D3D9 setter or Draw is required for an eligible batch. The x64-only `ResourceRef` sidecar is a local ABI v3 parameter; it remains valid for exactly the synchronous receiver call. Missing or invalid mappings fall back before consumption. Resource create/destroy, Reset, Get and unsupported operations remain on existing Host paths.

DXVK's `LdbDxvkQueryResourceDrawBatchV3` checks the entire record prefix and every resource type, `QueryInterface` result and COM device identity before performing ANY setter or Draw; accepted references are temporarily held until completion. The existing DXVK `SetStreamSource`, `SetIndices`, `SetVertexShader` and `SetPixelShader` method bodies are extracted into internal unlocked functions, alongside the already proven C50 RenderState, SamplerState and Draw internals. All operations run in original order under one device lock with per-UID HRESULT results. A partially executed failure cannot be replayed. Old C45 v1 and C50 v2 receivers remain unchanged.

## Verification

[C51 DXVK x64 software-Vulkan tests](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c51-dxvk-resource.yml) compile the pinned modified DXVK DLL and rerun C47 and C50 real-device tests; C51 adds true resource switching: the baseline draws with the correct vertex/index buffers while the Native test starts with deliberately degenerate alternative buffers. Only the C51 resource-ID operations can rebind the correct buffers. It compares all 16,384 rendered pixels in both indexed and nonindexed variants; it also tests missing ID, wrong kind and malformed suffix as **preflight reject without any execution**.

[C51 matched Host Release tests](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c51-host-resource.yml) validate the exact frozen source hash, unique matched build ID, actual x64-only compile flag and default-off toggle `LDB_C51_DXVK_RESOURCES=1`. Original x86 Client and x86 Host are unaffected by this opt-in.

**Current boundary:** Passing the DXVK DLL test and Host build separately is not a full Client→Host→DXVK process test. This remains an experimental pre-release path pending joined interprocess execution, resource lifetime/recycling tests, all active render states, ShaderConstant payloads, StateBlocks, Reset and identical-load CPU measurements. It is neither safe to distribute nor evidence of actual game FPS gain.

## Architecture decision

C51 **does not remove redundant state calls**. It reduces the Host replay layer by resolving each unique resource once per batch and applying bindings + draws inside DXVK. Persistent resource registration could later replace per-batch Host mapping, but only if throughput evidence shows this intermediate lookup cost is meaningful. Do not conflate a safe source-level resource snapshot with a complete lifelong DXVK resource registry. Stable main, backups and production releases remain unmodified.
## Verified real DXVK resource-binding milestone

[C51 actual DXVK x64 CI #48736042409](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48736042409) passed: pinned-source MSVC build, exported ABI, prior C47 state UID rollover, C50 indexed and nonindexed Draw pixel comparisons, and **C51's new actual resource-ID to DXVK object to Draw path**. The C51 test begins with deliberately degenerate alternative VertexBuffer and IndexBuffer objects; only Native resource IDs 21 and 22 rebind the correct objects. Both `indexed=0` and `indexed=1` returned `C51_REAL_RESOURCE_DRAW_PIXEL_PARITY_PASS` with **16,384/16,384 pixels matching** and **4,753 rendered non-background pixels**. A malformed suffix, missing reference and mismatched kind were rejected with zero executed records. Shader binder entrypoints were compiled and `nullptr` VS/PS binding tested; **non-null shader object binding remains untested**.

The independent Host builds exercise original PSCS Client/Host source, but not yet a live joined process/real game. Successful DXVK-side pixels are proof of the internal resource binding mechanism, not game FPS improvements. Follow-up required: publish a matched Host CI result, then validate a single 32-bit Client→64-bit Host→DXVK process run and full per-record replies, resource lifecycle and Reset barriers.


## Verified matched Host three-role build

[Windows Host+Client and portable contract CI #48736881227](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48736881227) **passed all three jobs**. Actual x64 Host, x86 Client and x86 Host MSVC Release binaries compiled and linked, and the package checked each binary's PE architecture, embedded matched build ID, source commit SHA-256, compiler command definitions and experimental/default-off flags. The frozen build ID is `ldb-pscs-c51-resource+e71b8e15ea3ea7ed`; its versioned receiver is `LdbDxvkQueryResourceDrawBatchV3` and opt-in is `LDB_C51_DXVK_RESOURCES=1`. The earlier CI failure after all three binaries linked was only that the installer documentation had not existed at the earlier checked-out commit; the complete following CI rerun passed after adding it.

**Combined evidence:** real customized DXVK x64 C51 resource+Draw pixels pass, and real matched three-role Host/client build passes. **Not yet tested:** executing this resource+Draw fast path across actual x86 Client→x64 Host processes together, shader object non-null binding, texture bindings, shader constants, lifetime/reset and performance. These require separate gates before any game installation or performance claim.

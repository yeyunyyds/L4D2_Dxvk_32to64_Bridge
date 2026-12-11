# C52 — Joined x86 PSCS → x64 process → real DXVK v3 validation

**Status:** experimental, default OFF; no game deployment or FPS claim. Stable `main`, backups, IPC wire protocol and production binaries are unchanged.

## Actual boundary crossed

Unlike C51's separate DXVK pixel test and separately compiled Bridge roles, C52 launches **two real Windows processes**: a 32-bit executable publishes the original 16-byte-header PSCS Native command records and a 64-bit executable reads the same bytes over the existing PSCS shared-memory `Channel` / `StreamWriter` / `StreamReader`. The x64 test then resolves original resource IDs 21/22 to **Host-local** DXVK vertex/index buffer objects and calls the tested `LdbDxvkQueryResourceDrawBatchV3` on a real patched DXVK D3D9 device.

The Native payload is carried in a bounded Generic envelope **only for this test harness**, because the portable `pscs-core/stream.h` accepts the pre-Native lane set. The Native records **inside that envelope remain unmodified**, and the receiver reads the borrowed shared-memory byte pointer synchronously before credit release. The harness does **not** replace the real Bridge's native publisher/reader. The resource map in this isolated Host is explicitly populated by the test, not loaded from the production `gpD3DResources` table.

The test exercises both DrawPrimitive and DrawIndexedPrimitive with actual vertex/index buffer rebinding from deliberately degenerate alternate objects, null shader binding, RenderState and SamplerState, real DXVK rendering on Lavapipe software Vulkan, with RT readback, full 128x128 pixel comparison with public D3D9 calls, cross-process result delivery and UID wrap through 0. Both the session and reply-credit lifetime are observed. Two unique-session process pairs must pass.

## CI evidence and go/no-go

[DXVK resource workflow](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c51-dxvk-resource.yml) now additionally builds the same C52 source separately for x86 and x64 under actual MSVC, using the extracted frozen PSCS core and **the precise modified DXVK DLL compiled earlier in the same job**. `scripts/run_c52_interprocess.py` records all process output and exits, requires both pixel parity cases and all nine per-record UID/HRESULT replies, and uploads structured evidence even on failure.

**Go to C53 only after green CI**: make the *actual Bridge x64 Host* load the matching DXVK DLL and consume a real x86 Client Native publication (no Generic harness envelope or manually populated test resource table). Then test create/destroy, same-ID recycling, foreign-device reject, StateBlock/Get/Reset boundaries, shader constants, textures and full state coverage. Partial execution remains fatal; no old-path replay is allowed after an applied batch.

**Not proven by C52 alone:** actual gameplay startup, real Bridge Host map/command-router wiring, texture and non-null shader paths, fault/recovery semantics across real Reset, meaningful CPU reduction, or FPS improvement. Do not distribute experimental x86/x64/d3d9 artifacts as a game install until those gates pass.

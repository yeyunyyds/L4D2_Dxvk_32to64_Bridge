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

## Verified x86-to-x64 joint-process execution (2026-12-11 UTC)

[C52 CI #48740619556](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48740619556) reached the actual process test and its **C52 step passed**. The log contains `C52_X86_TO_X64_TO_DXVK_PROCESS_PARITY_PASS 2`: two independent fresh-session x86 Client and x64 Host process pairs. In each pair the original nine-record Native state/resource/Draw batch crossed the real PSCS shared-memory channel, and DXVK v3 rendered both ordinary and indexed primitives at 128×128. There were **four** `C52_INTERPROCESS_DXVK_PIXEL_PARITY_PASS` lines (each `pixels=16384`) and **four** `C52_X86_CLIENT_UID_REPLY_PASS` lines (`count=9`). Both processes confirmed bitness 32/64. This proves joined process execution, actual DXVK draw pixels and per-UID response routing in the independent C52 harness.

Prior C52 workflow failures at #48739394777 and #48739522551 were **test preparation** failures caused by a shallow checkout that lacked frozen source history; `fetch-depth: 0` restored the baseline patch extraction. Those failures did not execute the actual C52 rendering test and are not DXVK runtime regressions.

**Remaining boundary:** C52 still does not load the actual `dxvk_d3d9.dll` and spawned production `L4D2Bridge64.exe`. C54 is a new test for this exact gap; do not conflate passing C52 with real Bridge Host/resource-map/Reset correctness or FPS improvement.

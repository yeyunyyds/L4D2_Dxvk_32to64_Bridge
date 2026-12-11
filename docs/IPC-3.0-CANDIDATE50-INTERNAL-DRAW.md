# C50 — Direct internal DXVK State-to-Draw vertical slice

Scope: experimental/ipc-3.0-pscs, default OFF, NOT a game release. Stable main, backups and C45 v1 export unchanged.

## DXVK architecture

The new LdbDxvkQueryDrawBatchV2 export uses original PSCS Native records with exact 16-byte headers and fixed payload widths: RenderState 105/2 words, SamplerState 117/3 words, DrawPrimitive 129/3 words, DrawIndexedPrimitive 130/6 words. Full-buffer preflight checks device ID, Native lane, lengths, UID result capacity, allowed commands and existence of at least one Draw before any operation runs. Malformed input returns Unsupported with zero execution. PartialFailure always forbids old-path replay.

On the pinned public DXVK commit 167f9de161a4f1b71a5e53f6202ac3d241952ae1, the original public D3D9 Draw bodies are extracted into C50DrawPrimitiveUnlocked and C50DrawIndexedPrimitiveUnlocked. Their existing UploadPerDrawData, PrepareDraw and EmitCsCmd implementation remains unchanged. C50ApplyNativeDrawBatch holds one device lock and executes existing C48 internal states plus those Draw bodies in original order. It generates DXVK-owned CS commands, not cross-process serialization of C++ object pointers.

## Bridge Host integration

The C50 Host source overlay runs strictly after the native and C46 overlays. The same reader mutex, borrowed Native byte block, UID/HRESULT validation, response router and credit ownership remain. The eligible prefix requires at least one Draw. The optional environment opt-in is LDB_C50_DXVK_DRAW=1; the x64 Host alone uses the inherited C46 feature compile gate, with a new v2 capability handshake and distinct matched-build ID. If the v2 export is absent, original Host replay retains ownership. PartialFailure is fatal, never a replay.

## Measurable gates

DXVK CI: https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c50-dxvk-internal-draw.yml

Matched Host CI: https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c50-host-draw.yml

The GPU-backed C50 test renders a 128x128 colored triangle to a real D3D9 render target. Public COM DrawPrimitive / DrawIndexedPrimitive vs v2 native state+Draw are compared pixel-for-pixel, with a non-background pixel threshold. It also rejects a malformed suffix before mutation and checks per-record HRESULT/UID rollover. This proves more than a DLL export or setter-only microbenchmark when it passes.

## Important unfinished work

Until CI actually passes, this remains source-level work, not a proven runtime milestone. Even a passing standalone DXVK test is NOT equivalent to a complete in-game Client→Host→DXVK run. Resource-ID→DXVK object mapping for shaders, buffers and textures, ShaderConstant payload handling, StateBlock, Get/Reset barriers, replies, exception boundaries and lifetime are required for full architectural bypass. There is no game FPS gain claim and no production package.

C49 is archived as a read-only observer and is not a prerequisite for C50.

## First actual build milestone (2026-12-10 PT)

[C50 matched Host CI #48732776519](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48732776519) completed **successfully across all three jobs**: Windows/Linux receipt tests and the actual x64 Host, x86 Client, x86 Host MSVC Release build. The bundle identity is `ldb-pscs-c50-draw+44cc7c59ef4ad692`; SHA-256/PE architecture/actual compiler role and default-off v2 capability were checked. The first Host CI failed on a script-only exact-string patch seam matching four Status enum occurrences, which was fixed; subsequent full CI passed. No in-game run has been performed.

[C50 DXVK Draw CI #48732296813](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48732296813) has successfully compiled the pinned customized DXVK x64 DLL and passed C45 v1 export negotiation, prior to software-Vulkan pixel tests. The Draw-bytes/path result must be taken from that final test, not inferred from successful linkage.


## C50 first GPU-check attempt: CI harness issue, not a DXVK Draw result

[CI #48732296813](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48732296813) successfully compiled real modified DXVK x64, loaded its C45 ABI, created real Lavapipe-backed D3D9 devices, and passed the C47 state tests in both ordinary and D3DCREATE_MULTITHREADED modes. The new Draw pixel test was **not executed**: it could not compile because its new PowerShell step had not loaded VsDevCmd (`cl: The term 'cl' is not recognized`). An attempted quick workflow fix also produced invalid YAML when JavaScript String.replace interpreted `$'` in a PowerShell regex as a replacement token; this was corrected by rebuilding from the last known-valid workflow and using literal callback-based replacement. The subsequent workflow [#48733740538](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48733740538) now explicitly boots MSVC and preserves the built DLL artifact before software-driver tests. **No Draw pixel-equivalence conclusion is drawn from the failed attempt.**

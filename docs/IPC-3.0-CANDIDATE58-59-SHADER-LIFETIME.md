# IPC 3.0 C58–C59: actual non-null shader lifetime

**Scope:** `experimental/ipc-3.0-pscs` only. C54, C55, C56 and C57 previously passed. Main/release untouched; Direct v3 default OFF.

## C58 — original x64 DXVK receiver, actual VS+PS
`tests/ipc-3.0/dxvk-direct/test_c58_real_shader_lifetime.cpp` loads the **exact same customized x64 DXVK d3d9.dll** as C51. It dynamically compiles small original HLSL `vs_3_0` and `ps_3_0` shaders using Windows D3DCompiler, creates real non-null `IDirect3DVertexShader9` and `IDirect3DPixelShader9`, and draws an interpolated-color triangle. Then it clears both shaders and the VB/IB stream bindings and submits an original Native PSCS state→VB/IB→nonnull VS/PS→indexed Draw batch to the real internal DXVK v3 receiver. It demands **full pixel-buffer equality** against conventional D3D9 calls and a successful per-record UID/HRESULT. Four consecutive cycles allocate fresh VB, IB, VS and PS COM objects, reuse the same four **numeric resource IDs**, then unbind and Release the old objects. It also verifies that deliberately marking a pixel shader resource as vertex-shader kind is preflight-rejected, `executed=0`.

This isolates the real DXVK COM-side shader resource validator and internal replay removal. It is not a paired x86/x64 Host test.

## C59 — original x86 Client + production x64 Host + customized DXVK v3
`tests/ipc-3.0/dxvk-direct/test_c59_real_bridge_shaders.cpp` runs as a **real synthetic x86 D3D9 game program** loading the unmodified matched Bridge Client DLL, which launches the actual x64 Bridge Host process. It compiles and sends real non-null VS/PS shader resources through original Bridge commands and renders with real Native PSCS shader binding + Draw. Each of eight frames creates/uses/unbinds/releases fresh VB, IB, VS, PS and declaration objects. After four cycles the actual Bridge performs a synchronous `IDirect3DDevice9::Reset`, followed by four further fresh shader lifetimes.

`scripts/run_c59_real_bridge.py` compares ordinary Host D3D9 replay against optional DXVK v3 with identical real custom-DXVK binaries. It REJECTS a wrong target process before launch, then requires a genuine `bridge-host-x64.log`, the `role=host-x64 bits=64` session entry, custom DXVK load, the C54 pre-Reset v3 resource-Draw receipt and the C55 post-Reset v3 receipt (only in direct mode). The **full 128×128 RGBA pixel hash** and colored count must match on all eight frames. Pixels alone never authorize a pass.

### Prove vs not prove
Mark C58 passed only on `C58_REAL_DXVK_FOUR_SHADER_CREATE_BIND_DRAW_RELEASE_CYCLES_PASS` in a green CI; mark C59 passed only on `C59_ACTUAL_BRIDGE_VS_PS_CREATE_RELEASE_RESET_DIRECT_V3_PARITY_PASS` in a green CI. Both require real DXVK shader creation. The tests don't cover shader constants, textures, multithreaded Release/Draw races, DeviceLost/failing Reset, complex engine shaders or in-game FPS. C59 **does** cover the real Client x86 API and Host x64 ID→COM mapping; C58 independently tests the DXVK v3 typed Shader resource preflight. All data originate from original HLSL created for this experimental test. No L4D2 game-source code is copied or referenced.

### C59 strict same-batch shader receipts

The original C54/C55 generic direct receipts alone cannot distinguish a VB/IB Draw batch from the **non-null shader** batch. C59's real production Host source overlay now emits two **separate experimental opt-in** logs only after the matching DXVK v3 receiver reports the full native Draw prefix was consumed and its resource sidecar contains **both** typed `VertexProgram` and `PixelProgram` with nonzero IDs:

- `C59_REAL_HOST_NONNULL_VS_PS_DXVK_V3_BYPASS_PASS` — the first successful non-null-shader Draw **before** an actual successful Host Reset.
- `C59_REAL_HOST_POST_RESET_NONNULL_VS_PS_DXVK_V3_BYPASS_PASS` — a new successful non-null-shader Draw **after** the Host Reset.

The test runner requires both receipts in the real x64 Host log **only** for the opt-in v3 mode; both must be absent in the ordinary Host replay. The receipts are disabled unless `LDB_C59_NONNULL_SHADER_PROOF=1` and the direct v3 path itself is enabled; no main/release implementation changes. No combination of fixed-function Draw pixels and C54 generic receipts is now sufficient for C59.


### Verified x86/x64 shader compiler prerequisite and destructor ordering

[Fast Windows CI #48755527135](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48755527135) completed SUCCESS with all four receipts: `C58_REAL_MSVC_X64_SHADER_TEST_COMPILE_PASS`, `C58_HLSL_VS3_PS3_REAL_COMPILER_PASS`, `C59_REAL_MSVC_X86_SHADER_CLIENT_COMPILE_PASS`, `C59_X86_HLSL_VS3_PS3_REAL_COMPILER_PASS`. Both x64 and x86 builds compiled the actual original HLSL into legacy D3D9 shader tokens using the Windows D3DCompiler DLL and exited with process code zero. The first version of this check printed the HLSL success marker but then exited with a process failure: `FreeLibrary(d3dcompiler_47.dll)` was executed before `ID3DBlob` destructors, which invoked COM implementation code in an unloaded module. C58/C59 now release BOTH shader bytecode Blobs before unloading their compiler DLL in **both the compile-only and normal runtime paths**. Full paired-Bridge Shader Draw/Reset runtime remains a separate, mandatory gate.

The [C53 matched Host CI #48754902803](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48754902803) also passed 3/3 jobs after the C59 strict same-batch Host receipt injection, including actual matched x64 Host and x86 roles. This verifies the Host logging source compiles; it does **not** replace the C59 live runtime proof.

### C58 first real-DXVK runtime data (2026-12-11)

[CI #48754407244](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48754407244) compiled and ran the actual modified x64 DXVK and emitted **four** `C58_REAL_DXVK_NON_NULL_VS_PS_LIFECYCLE_PARITY_PASS` markers with `cycle=0..3`, `colored=5305` and identical full-frame hash `f4dadaaf6e85daa5`. It also emitted `C58_REAL_DXVK_FOUR_SHADER_CREATE_BIND_DRAW_RELEASE_CYCLES_PASS`. The **job overall FAILED** because the process crashed at exit after printing success: the D3DCompiler DLL had been unloaded before its compiled bytecode ID3DBlob objects were released. That bug is corrected in C58/C59 (release both COM Blobs before `FreeLibrary`), independently verified by fast CI #48755527135 in both x86 and x64 processes. The first DXVK run is thus positive evidence for shader-create/bind/direct-Draw pixel parity **but is NOT a green C58 lifecycle receipt**. The corrected full DXVK runtime CI is the decisive separate gate.

### Post-fix DXVK Shader lifetime confirmed successful at job-step granularity

In [CI #48755526870](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48755526870), the `C50 real-state Draw baseline and C51 resource-ID direct binding pixel parity` job step (which compiles, loads and executes C58 on the actual customized x64 DXVK) finished with **conclusion=success** after the explicit `ID3DBlob`-before-`FreeLibrary` correction. This verifies the previous shutdown failure no longer prevents the real DXVK shader parity step from returning success. Subsequent C52/C54/C55/C59 paired-process job steps have independent status and cannot be inferred from the C58 result.

## Verified full real paired-Bridge result — C58 + C59 (2026-12-11)

[Full Windows CI #48755526870](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48755526870) completed **SUCCESS**. The logs independently contained `C58_REAL_DXVK_FOUR_SHADER_CREATE_BIND_DRAW_RELEASE_CYCLES_PASS`, real paired-Bridge C54/C55 passes, and `C59_ACTUAL_BRIDGE_VS_PS_CREATE_RELEASE_RESET_DIRECT_V3_PARITY_PASS`.

Actual C59 x64 Host receipts were `C59_VERIFIED_REAL_X64_HOST mode=ordinary-host pre=False post=False` and `C59_VERIFIED_REAL_X64_HOST mode=direct-v3 pre=True post=True`, where pre/post refer to **the same successful DXVK v3 Native Draw prefix containing both non-null typed VS and PS resource references** before and after a genuinely successful Host Reset. Every cycle 0..7 emitted a full-frame hash parity receipt (`f4dadaaf6e85daa5`) with `colored=5305`. Unlike the original C55 unbridged false positive, the runner required the real x64 Host log and custom backend startup proof.

**Scope now proven:** actual 32-bit Client Shader create/bind/unbind/release, actual 64-bit Host resource ID→COM lookup, direct DXVK v3 non-null vertex/pixel Shader binding and indexed Draw, device Reset and fresh Shader lifetimes after it. **Still unproven:** shader constants, DeviceLost/failing Reset, multithreaded concurrent release, textures via direct SetTexture and game FPS.

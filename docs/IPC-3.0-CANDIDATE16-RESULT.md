# Candidate 16 — first matched eight-API native game package: verified

This is a **test-only artifact provenance record**, not a stable release or a
v1.3.8 promotion. It is not a statement that the real game already runs.

## Frozen build identity

- Exact source commit: `acc34a0e492095b6beae92b12f43156dab06dd18`
- Stable parent baseline: v1.3.7, `70bb218ddc62d4ec70d26ee6470884627195e7a5`
- Build ID: `ldb-pscs-native-dev+4fb6321b616a58bb`
- ZIP: `l4d2-bridge-pscs-native-dev-4fb6321b616a58bb.zip`
- ZIP SHA256: `dae75329abc150cd048d1251bd17f78231e4b867d663f019b89c44fa1f87e63c`
- CI: [48521486864](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48521486864) **success**
- Artifact: [16392387356](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48521486864/artifacts/16392387356)
- Outer Actions artifact SHA256: `f6b050ff31c05628a8dabb6d3e5026b2ece81976944f7731183d332e72e904ba`
- Current artifact expiration: 2027-03-10T10:06:19Z (not permanent binary retention).

This CI checked a per-source hash of actual Client, Host, Bridge Command,
transport and lease implementation; compiled matched x86 Client, x64 Host and
x86 Host with MSVC 14.29 Release, verified PE role and actual binary build IDs,
ran 32/32 startup process pairs and 468/468 native/generic/upload/RPC process
regressions under the final identity; verified a single matched package and
all three component file SHA256 hashes in BUILD-INFO.json.

Eight actual native calls: SetRenderState, SetStreamSource, SetSamplerState,
SetIndices, SetVertexShader, SetPixelShader, DrawPrimitive,
DrawIndexedPrimitive. This is the first *native lifecycle* game package,
distinct from the PSCS compatibility v1.3.8 fallback. No native shader
constant upload conversion yet. It preserves the existing x86↔x64 split,
generic fallback and memory lease ownership.

## Promotability and outstanding risks

Candidate 17 fixed-CPU synthetic matched benchmark
[48522197354](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48522197354)
showed ratios native/compat state C8=1.121, C16=0.962, C32=0.703,
and mixed C8=1.107, C16=0.972, C32=0.731. C32 is a real
reproduced regression in that benchmark. Host cycles fell substantially
while Client cycles rose; wake and publication attribution remains under
investigation, not proven. No actual L4D2 FPS, frametime, VA, GPU,
crash, shader visual or online VAC safety validation has occurred for this
package. Do not claim improved game performance.

Use only the instruction file
[docs/IPC-3.0-PSCS-NATIVE-TEST.md](IPC-3.0-PSCS-NATIVE-TEST.md) and
the three-binary rollback procedure for offline tests. Keep stable main
and frozen `backup/v1.3.8-pscs-compat` untouched. Source commit and workflow
remain available when the Actions artifact expires; future rebuild checksums
might differ due to toolchain environment and are not presumed identical.

No release tag, automatic update or main merge has been performed.

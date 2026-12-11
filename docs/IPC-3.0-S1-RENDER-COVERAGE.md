# IPC3 S1 — isolated render coverage handoff (2026-12-11)

This document describes S1's independently authored tests and additive
research overlay. It is **not** proof of actual L4D2 FPS, not a release,
and is not an authorization for main-node integration.

## Isolation

Branch: `research/ipc3-s1-render-coverage`.
All work is confined to new `scripts/s1_*`, `tests/ipc-3.0/dxvk-direct/s1_*`
and a branch-only CI workflow. The existing public DXVK C45/C48/C50/C51
overlays, C51 v3 export/header, shared Host code, x86 Client, production
wire protocol, `main` and the M integration branch are untouched.
Original v3 remains independently queryable; experimental v4 is an
additional, opt-in, x64-local-only export.

## Implemented experimental artifacts

* `scripts/s1_prepare_dxvk_texture_v4.py` applies C61's already
  source-locked single-lock texture setter extraction after the tested
  pinned C45/C48/C50/C51 overlays, then installs a separate v4
  `SetTexture -> resource bindings -> indexed/nonindexed Draw` executor
  in *disposable pinned public DXVK source*. This is not a game patch.
* `tests/ipc-3.0/dxvk-direct/s1_v4_texture_stateblock.cpp` adds a
  D3D9 StateBlock Apply **barrier** outside the direct batch, a single
  direct batch containing `SetTexture(0,null)` followed by
  `SetTexture(0,texture)`, four fresh resource lifetimes, full
  128x128 pixel parity, UID replies, wrong-kind preflight and malformed
  trailing-data rejection with `executed=0`. StateBlock itself is
  **not** yet an optimized native opcode.
* `tests/ipc-3.0/dxvk-direct/s1_shader_constant_pixels.cpp`
  creates real non-null VS/PS and uses actual VS register c5 and PS c2
  to change rendered output. Ordinary D3D9 constant setter calls
  immediately before a v3 direct Draw are compared with the normal
  Draw, and a deliberately wrong constant must change pixels.
  **ShaderConstants do not yet have a direct receiver opcode**.
* `.github/workflows/ipc-3-s1-render-coverage.yml` builds a pinned
  public x64 DXVK/MSVC DLL, checks v3+v4 exports separately and runs
  the above against Lavapipe, with dedicated workflow scope.

## Verified first independent real DXVK gate

GitHub Actions [S1 CI #48893483187](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893483187) is **SUCCESS** at source SHA `e226a7c5e0b415bef6756d909cacbc652a5757cf`. This is a real x64 custom DXVK / Lavapipe / MSVC execution, not a source-only check. It recorded:
- `C61_REAL_DXVK_V3_AND_V4_SEPARATE_EXPORT_ABI_PASS`.
- Four `C61_REAL_DXVK_TEXTURE_V4_DRAW_PIXEL_PARITY_PASS` events, each 128×128 full-frame match with 4,753 colored pixels and hash `6b50508d8d5f004b`.
- Four `S1_REAL_DXVK_TEXTURE_V4_STATEBLOCK_PIXEL_PARITY_PASS`, null/rebind, malformed preflight and `executed=0`.
- Four `S1_REAL_DXVK_SHADER_CONSTANT_DEPENDENT_PIXEL_PARITY_PASS` events, plus negative control.

**Important boundary:** those initial shader constant pixels use ordinary D3D9 setters before the v3 direct Draw. This gate proved constant-sensitive rendering, NOT direct constant submission.

## Next S1 v5 shader-constant direct proof (experimental, distinct from green v4)

An independent `LdbDxvkQueryShaderTextureDrawBatchV5` capability is being
developed, with ABI 5 / fingerprint `0x51515635` and the pinned original
Bridge VS/PS float constant opcodes 142/157. A bounded record holds the
original `(StartRegister, Count, Count*float4)` values; values are parsed
and preflight-checked before any native setter/Draw. The DXVK internal
execution under the batch device lock uses the existing true
`SetShaderConstants<...>` method, not another public D3D9 call. No
production source or v3/v4 receiver was modified.

The new `s1_v5_shader_direct_pixels.cpp` fixture writes deliberately wrong
public VS/PS constants, submits correct values in one native Draw batch,
then checks full pixels and `Get*ShaderConstantF` state. A variant with
mutated *native constant payloads* must paint different pixels. Invalid
constant count must reject with `executed=0`; v3/v4/v5 exports must all
remain independently negotiable. **Not validated until a green exact-head
real MSVC+DXVK+Lavapipe job including the v5 executable**.

## Evidence interpretation / known gaps

A successful C61 source overlay does **not** prove the DLL compiles or
that texture pixels are equivalent. Only a green, exact-head Windows
workflow including live v4 export and all three executable probes
establishes the independent x64 DXVK S1 gate. Early CI
#48893063685 was blocked by a Windows Ninja-relative
`glslangValidator.exe` path; CI #48893280813 exposed a Meson
`-j` argument ordering error. Both are infrastructure/compiler-command
issues, not evidence that rendering or the v4 implementation is correct.
The isolated S1 workflow is the authoritative status source.

Unproven: genuine paired x86 Client/x64 Host dispatch of v4 texture
commands; direct shader constants; native StateBlock protocol;
failing Reset/device loss and concurrent release; all texture kinds
and multiple texture stages; any game/frametime improvement. Existing
C60 paired-Bridge Reset pixels still used **legacy** SetTexture.

## Minimal integration proposal for M (not applied)

1. Do **not** alter `LdbDxvkQueryResourceDrawBatchV3` or existing
   DXVK v3 ABI. Negotiate separate `LdbDxvkQueryTextureDrawBatchV4`
   with ABI=4 and fingerprint `0xC6106963`; require exact match.
2. For opcode 113, retain the existing `(Stage,ResourceId)` x86
   payload. Host snapshots a typed x64-local `IDirect3DBaseTexture9`
   COM reference (kind 5), same-device identity and bounded lifetime.
   Never send native COM pointers through IPC.
3. Before submitting any batch, perform full preflight; preserve
   per-record UID/HRESULT, contiguous Draw order, null binds,
   Reset/resource-generation fences and original fallback **before**
   native execution. Never replay a partially executed batch.
4. StateBlock Capture/Apply/Release and six shader-constant setters
   remain ordered scalar barriers until independently versioned
   direct receiver functionality and real pixels prove equivalent.
5. Integration only after M's true two-process receipt and a matched
   ordinary-vs-direct workload, then a single combined actual game
   run. Synthetic pixel parity or elapsed QPC time is not game FPS.

Source license boundaries: only pinned publicly available DXVK and
public NVIDIA Bridge definitions; no proprietary or game source.

# S1 · official DXVK 2.6.1 native v3/v4/Shader-v5 port evidence

## Version identity and exact scope

- Official `doitsujin/dxvk` release **v2.6.1**: `2b1a284f8453baa2bd193709b67e5183074c74ba`.
- Source-only gate [CI #48938833930](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48938833930): **SUCCESS**. Exact pristine upstream SHA, three original D3D9 source files and negative wrong-repository guard.
- Full original-overlay source dry-run [CI #48939154031](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939154031): **SUCCESS** on the exact pristine 2.6.1 checkout, six unmodified original-ABI overlay stages, source symbols and six stage manifests. Source-only; no C++ compiler, Vulkan or game FPS claim.
- Real MSVC x64 + genuine software Vulkan + v3/v4/Shader-v5 [CI #48939133285](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939133285): **RUNNING when this receipt was authored**, result unknown. Do not treat source success as build or pixel acceptance.
- S1 new official-v2.6.1 research-only scripts: `scripts/s1_261_c45.py`, `s1_261_c48.py`, `s1_261_c50.py`, `s1_261_c51.py`, `s1_261_c61_extract.py`, `s1_261_texture_v4.py`, `s1_261_shader_v5.py`. Legacy scripts and their original pin `167f9de1` are UNTOUCHED.

## Concrete source migration

The original D3D9 `D3D9DeviceEx::QueryInterface` implementation
changed since older custom 3.2.1: in official 2.6.1 an explicit
`bool extended = m_parent->IsExtended() && ...` separates the
`*ppvObject = nullptr` assignment from the original IUnknown
dispatch. S1 C45 official-2.6.1 adapter adds the internal
`ldb_c45::DeviceMarker` check *before* the official `extended`
conditional, preserving the public behavior and returning the
original same-device COM object. All other verified original setter,
Draw, resource-binder, SetStateTexture and Meson anchor checks
remain exact and fail closed on drift. No size/UID/HRESULT, device
lifetime or ABI contract was weakened.

The order is strictly C45 Query v1 → C48 single-lock state →
C50 Draw v2 → C51 typed VB/IB+shader v3 → C61 real texture v4 →
S1 VS/PS constant float v5. Texture-v4 and Shader-v5 each use an
independent capability negotiation. **S1 Shader-v5 is not the
separate C62 VB/IB Upload-v5 ABI.** Source manifests record the
original official source SHA and edited-file hashes.

## Required actual acceptance (DO NOT conflate stages)

1. Original official 2.6.1 `d3d9` compiles in MSVC x64 after the
   research overlay and exports all expected native C45, v3/v4/v5
   capability entrypoints. Must reject wrong version/fingerprint.
2. Actual D3D9 + software Vulkan renders full reference pixels for
   independent stage0/1 texture, typed texture identity,
   nonnull VS/PS float c5/c2, original VB/IB, continuous two Draws
   in one native packet and authentic StateBlock Capture/Apply.
3. Real `IDirect3DDevice9::Reset` with release/rebuild/resources
   and recycled x64 resource IDs preserves pixels and correctness.
   Malformed state/resource/float vector overflow and wrong-device
   cases reject the entire packet with `executed=0`; no state
   mutation before scalar fallback.
4. The 18-record six reversed-order static and 18-record actual
   alternate-two-texture plus VS/PS-constant churn CPU submit
   reviewers both pass. There are no actual Host, x86 Client IPC,
   real-game, GPU timestamp or physical Present metrics in this
   standalone fixture; game FPS/P99 must remain null.

## Next stage if and only if complete real CI passes

Submit exact 2.6.1 tested source/manifest/ABI details to M as
default-OFF optional Shader-v5 receiver. M owns real x86
Client→x64 Host/modified-DXVK execution and UID exclusive Draw,
real texture StateBlock/Reset and full Host fallback-before-execution
proof. S4 must independently attest actual matched physical
presented frames and the M79 field package. M79 AppHangB1 is
a distinct Client process issue without thread stack; S1 port
does not fix the hang or authorize replacing installed M79 DLLs.
No stable release or default-on flag.

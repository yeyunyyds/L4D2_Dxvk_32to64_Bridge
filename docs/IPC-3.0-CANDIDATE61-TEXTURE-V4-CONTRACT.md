# IPC 3.0 C61 — isolated v4 SetTexture resource ABI contract

**Status: contract-only, not connected to the production Client/Host/DXVK runtime.** The existing proven DXVK v3 interface, runtime default OFF and `main` are unchanged.

## Why version 4, not an implicit change to v3?

The pinned permissively licensed public Bridge command list gives `IDirect3DDevice9Ex_SetTexture` native opcode **113** (the immediately preceding v3 SetRenderState opcode is 105). Its original scalar payload is two 32-bit words: `Stage` and original x86 `ResourceId`. The texture ID must be resolved to a Host-local COM object; an x86 pointer must never cross the process boundary. Adding this to the v3 receiver's opcode/ResourceRef expectations without upgrading the query fingerprint would permit mismatched builds and silent protocol misinterpretation.

C61 defines the **distinct** `Abi=4`, `Fingerprint=0xC6106963`, and `TextureKind=5` in `c61_bridge_receiver_contract.h`. The previous `ldb_c51` ABI=3 and its query/export layout remain intact. The future receiver must export and negotiate a separate versioned capability, validate the entire Draw-containing Native prefix before changing state, and keep v3 as a proven fallback.

## Tested source contract (does NOT claim DXVK draw)

`c61_host_texture_snapshot_contract.h` extends the tested C53 per-batch x64 Host ID-map algorithm to distinguish typed Texture bindings from VB/IB and shaders. In `test_c61_texture_abi_contract.cpp`, actual x64 MSVC code tests:
- Original two-word SetTexture packet shape, opcode and ABI fingerprint separation.
- Unique typed resource refs for texture and VB/IB; repeated SetTexture deduplication.
- Missing/deleted Host texture ID must reject before execution.
- Same numeric texture ID reused with a different object pointer must be resolved **afresh** for every batch.
- Cleared Host maps after an abstract Reset epoch must reject old texture IDs.
- Legal `SetTexture(stage, nullptr)` must create no COM-resource sidecar entry.
- Malformed/trailing Native bytes rejected.

Pointers in this test are **identity tokens** rather than live COM objects; no QI/GetDevice/refcount is performed. It is thus a proof of the SOURCE MAP and a versioned ABI contract only, not a real Host→DXVK SetTexture execution or texture lifecycle completion.

## Required implementation to activate C61 (not completed here)

1. x64 DXVK v4 receiver: typed QI of `IDirect3DBaseTexture9`, `GetDevice` COM identity check, scoped AddRef/Release, per-record UID/HRESULT, all-or-nothing preflight, and extraction of DXVK's original `SetTexture` implementation under the existing single device lock.
2. Original x86 Client Native SetTexture publisher with 2-word payload, matching Host v4-only Native drain and capability negotiation. Preserve exact generic fallback, order, reply, UID and Reset fences.
3. Actual paired-process textured full-frame parity and Host opt-in **texture-specific** DXVK v4 execution marker. C60's legacy SetTexture + direct v3 Draw pixels cannot satisfy this condition.
4. Check cube/volume texture compatibility, multiple stages, null bind, failed Reset, malformed records, texture ID reuse and concurrency; do not enable by default or report FPS improvements prematurely.

C60 establishes ordinary two-process 2D texture create/upload/bind/Draw/release/Reset equivalence and the distinct C61 contract is strictly non-runtime. The actual v4 implementation should proceed only from a verified C60 baseline.

## Real source-locked DXVK single-lock extraction: validated (NOT runtime)

The genuine pinned public DXVK `D3D9DeviceEx::SetTexture` **does not directly hold the lock**. It calls `SetStateTexture`, which acquires a `D3D9DeviceLock` itself. Calling it from inside C51's existing one-lock state→Draw executor would therefore nest a device lock and is not an acceptable v4 implementation.

New `scripts/prepare_c61_dxvk_texture_unlocked.py` source-locks to the same pinned DXVK Git revision as C45/C51 and extracts the ORIGINAL `SetStateTexture` body into `C61SetStateTextureUnlocked(StateSampler, pTexture)`. The public `SetStateTexture` still takes the original device lock and delegates to the extracted body; a future v4 receiver can invoke that body under the already-held batch lock. This retains the original texture state tracking, FFPixelShader dirtiness and cube/mip state handling, rather than reimplementing partial state logic.

[Actual pinned-source extraction CI #48756854628](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48756854628) passed **both** jobs. Logs contain `C61_PINNED_DXVK_SET_TEXTURE_SINGLE_LOCK_EXTRACTION_PASS` and `C61_PINNED_DXVK_TEXTURE_SETTER_SOURCE_EXTRACTION_CONTRACT_PASS`. It also reran the full x64 Host resource v4 contract suite successfully. This is proven exact **source transformation**, not a compiled DXVK v4 receiver and not actual SetTexture direct execution. The transform is intentionally not added to C51/C59 or any production build chain yet.

## Confirmed pinned public Bridge client/server packet shape

The pinned permissively licensed NVIDIA DXVK-Remix Bridge source shows that `Direct3DDevice9Ex_LSS::SetTexture` sends exactly `ClientMessage(Commands::IDirect3DDevice9Ex_SetTexture, getId())` followed by `send_many(Stage, (uint32_t)pD3DObject)`. The pinned Host handler reads `Stage`, `pHandle`, and resolves `gpD3DResources[pHandle]` to a Host-local `IDirect3DBaseTexture9*` before calling `pD3DDevice->SetTexture`. The client wrapper handles non-null 2D, cube and volume textures and legal null bindings. Therefore, the C61 two-word `(stage, resourceId)` Native layout is grounded in **existing original public Bridge packet semantics**, not an invented new x86 payload. Pointers remain Host local after map lookup. No private or game-source reference is required.

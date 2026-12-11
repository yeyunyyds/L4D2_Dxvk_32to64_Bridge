# IPC 3.0 C60 — real paired-Bridge 2D texture lifecycle baseline

**Scope:** experimental/ipc-3.0-pscs only. Existing DXVK v3 ABI, production default OFF, main/release unchanged. Source is original C60 synthetic tests, not game-source code.

## What C60 exercises
`test_c60_real_bridge_texture.cpp` loads the actual 32-bit Bridge Client DLL, which spawns the actual 64-bit Bridge Host EXE and loads the same modified x64 DXVK v3 as C54–C59. It creates a fresh **D3DPOOL_DEFAULT / D3DUSAGE_DYNAMIC** `IDirect3DTexture9` for each cycle, locks level zero, uploads an original 2×2 red-blue checker, and binds it on stage 0 of a fixed-function triangle Draw. It uses explicit texture-stage state, point sampling and wrap clamping. Each cycle then reads the actual 128×128 render target and requires both red and blue sampled pixel counts above 150, besides a non-background triangle, before unbinding and releasing the texture.

Four resource allocation/upload/bind/readback/release cycles occur before the actual synchronous `IDirect3DDevice9::Reset`; another four allocate fresh textures afterward. New VB/IB are also created and released in every cycle. The real x86 Client, Host and modified DXVK are required: `run_c60_real_bridge_texture.py` validates an exact target-process config, a real x64 Host session entry and actual Host/DXVK backend logs, including the C54 v3 resource+Draw bypass receipt and C55 post-Reset v3 Draw receipt in opt-in mode only.

The normal replay and optional direct-v3 modes must have **identical** eight full-frame hashes, colored/red/blue counts and successful client process exits. All tests reject a missing Host receipt even if pixels look good.

## Important boundary: texture binding is NOT yet direct

C60 deliberately sends `IDirect3DDevice9::SetTexture` through the original Host D3D9 command path. That command interrupts the otherwise contiguous Native resource→Draw prefix, after which VB/IB and Draw resume the tested v3 direct path. C60 proves that **old texture binding and new direct Draw can coexist** across 2D texture lifetime and a real device Reset. It does **not** prove that DXVK consumes SetTexture inside one internal batch.

A separately versioned extension (candidate C61, with explicit v4 negotiation rather than retroactively changing the working v3 ABI) is needed to remove this remaining per-texture Host replay. At minimum it must support original x86 resource IDs; bounded Host map snapshots; DXVK same-device typed COM QI; 2D/cube/volume texture compatibility or explicit fail-closed type gating; null unbinds; Draw-containing preflight; and full pixel comparison. Until that is proven, never describe SetTexture as optimized.

## Evidence gates

- Fast x86 MSVC program compile + Python runner syntax/config receipt.
- Actual x86→x64 Host CI `C60_REAL_BRIDGE_TEXTURE_LIFETIME_RESET_DRAW_PARITY_PASS`, plus eight `C60_FULL_FRAME_HASH_PARITY_PASS` records.
- No FPS, game-runtime stability or timing conclusion from this synthetic test.
- Unsupported textures, device-loss/failing Reset and multi-threaded Release/Draw races remain untested.


## Actual passing 2-process run (2026-12-11)

[Real C60 Windows CI #48756253293](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48756253293) finished **SUCCESS**, including the independent earlier C58/C59 tests. The actual x64 Host receipt validator printed `C60_VERIFIED_REAL_X64_HOST mode=ordinary-host pre=False post=False` and `mode=direct-v3 pre=True post=True`; both scenarios completed the genuine D3D9 Reset and recreated all original checker textures afterward. Each of the eight real full-frame hashes matched between modes: `6b50508d8d5f004b`, each with `colored=4753`. The runner also demanded significant actual red and blue texture sample counts for both modes, not just generic colored pixels. Terminal record: `C60_REAL_BRIDGE_TEXTURE_LIFETIME_RESET_DRAW_PARITY_PASS`.

This establishes original Bridge Client→Host 2D D3DPOOL_DEFAULT dynamic texture create, Lock/Unlock upload, sampler binding, Draw, unbinding, release and Reset/resurrection with a direct **v3 Draw** path, **not** direct `SetTexture`. The latter still runs via the ordinary scalar Host renderer until independent v4 tests pass and its publisher/Host routing is implemented.

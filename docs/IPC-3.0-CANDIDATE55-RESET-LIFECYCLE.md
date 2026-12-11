# C55 — real Bridge x86→x64 DXVK v3 Reset/lifetime barrier

**Experimental-only, default OFF, no L4D2 game install or FPS claim.**

## What has been added

- A separate x86 program `test_c55_real_bridge_lifecycle.cpp` loads the **actual** Bridge Client DLL. Unlike C52, no test-owned PSCS channel or x64 Host simulator exists: the original Client launches the matched, actual x64 `L4D2Bridge64.exe` and its customized DXVK v3.
- Sixteen real D3D9 Draw calls alternate indexed/nonindexed input, each recreating **fresh** default-pool vertex and index buffers and releasing them after unbinding. A synchronous `IDirect3DDevice9::Reset` divides the first eight from the second eight. The user RT/systemmem readback surface and held default backbuffer references are all released **before** Reset and recreated afterward.
- Every run captures both the colored-pixel count and a deterministic FNV-1a hash over **every one of 16,384 32-bit render-target pixel values** for each frame. Independent normal Host replay and optional direct-v3 runs must produce the same 16 hashes, not just the same non-background count.
- Two distinct Host proof gates: `C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS` confirms at least one actual resource-binding DXVK v3 Draw; **`C55_REAL_HOST_POST_RESET_DXVK_RESOURCE_DRAW_BYPASS_PASS`** is emitted only if the same real Host successfully completed its real D3D9 Reset and then accepted a **new** resource-binding DXVK v3 Draw. Both must be absent from ordinary replay and present with direct-v3 on. Neither generic pixels nor a pre-Reset direct Draw can satisfy the post-Reset gate.
- The CI step uses the **exact same build** of the pinned custom DXVK DLL and the actual three-role Bridge binaries that passed C54. Evidence is uploaded even on failure; the experimental branch does not affect main.

## Proven / not proven

C54 has passed [real paired-Bridge CI #48741666240](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48741666240): each mode rendered four actual frames, each reporting `colored=4753`, and the Host bypass receipt was checked. The C55 code and CI gate have now been submitted, but **C55 execution should not be called successful until the separate full-frame-hash and post-Reset receipt both appear in a green run**.

C55 exercises release and create of fresh IDs through the original real Host maps, but **does not assert that the numerical source ID is reused** (Bridge handles can be monotonic). It does not yet cover concurrent releases racing active shared batches, cross-device COM object misuse, non-null shader objects, textures, shader constant payloads, StateBlock captures or game FPS. If Reset cannot complete, investigate which actual user/Host references remain before weakening this test; do not hide the failure behind the old renderer.

## Architecture next

The structural performance objective remains to remove the repeated per-record Host D3D9 frontend replay. C51→C55's resource+Draw path does not by itself cover the dominant unsupported state families, and C55 is a correctness gate before expanding those families. Do not revert to state dedup micro-optimization or release unvalidated modified DXVK binaries.

## Failed first real-gate run and false-positive prevention (2026-12-11)

The first [C55 CI #48745684696](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48745684696) did **not** pass. Both test processes printed all 16 readback frames (each `colored=4753`, identical full hash `10b4dc659320d365`) and successful `Reset`, but **neither process launched the actual x64 Bridge Host**. The retained evidence archive contained `bridge-client.log` and a client-only `session-info.txt`, but NO `bridge-host-x64.log` or `role=host-x64` session entry. The isolated C55 runner had mistakenly reused C54's config with `client.targetProcess = c54_game_client32.exe`, while the process launched was `c55_game_client32.exe`. Without an exact target match, the client did not enter the paired Bridge, so its apparently valid D3D9 results were an **unbridged false positive** and do not prove Reset lifetime safety.

**Fix:** C55 now uses its dedicated `c55_bridge.conf` with the correct target executable. The runner refuses a mismatching target process *before launch* and requires exactly one real `bridge-host-x64.log`, a `role=host-x64 bits=64` session startup entry and a successful customized `d3d9vk_x64.dll` Host load. Direct-path receipts must appear **inside the actual Host log**, not in arbitrary Client text. This cannot be bypassed by good pixels alone; both replay and direct modes must create distinct real x64 Host processes.

Prior C54's [passing run #48741666240](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48741666240) is **independently valid**: its actual archive includes both `bridge-host-x64.log`, `role=host-x64` session entries and the DXVK v3 resource Draw bypass marker in the direct-v3 Host. Do not merge C54's proven results with C55's originally failed lifecycle gate. C55 remains *unproven* until the corrected run passes.

## Corrected **passing** actual paired-Bridge execution (CI #48752298246)

The corrected [C55 Windows CI run](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48752298246) completed SUCCESS. This run required exact matching `client.targetProcess`, real x64 Host startup and customized DXVK backend. The Host logs confirmed `C55_VERIFIED_REAL_X64_HOST mode=ordinary-host pre=False post=False` and `mode=direct-v3 pre=True post=True`. Both modes completed actual Host Reset and resource rebinding, each generated 16 Draw readbacks, and **all 16 full-frame hashes matched** (`10b4dc659320d365`, `colored=4753`). The suite emitted `C55_ACTUAL_BRIDGE_RESET_RESOURCE_REBIND_POST_RESET_DXVK_V3_PASS`. Independently, [CI #48752465862](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48752465862) repeated and passed the full C55 suite after C57 test addition. Unlike the earlier false positive, this evidence shows the actual paired x86 Client/x64 Host, not unbridged system D3D9. Scope: VB/IB default-pool regular Reset; not DeviceLost or concurrent destruction.

# M71 — Combined real x86 Client → x64 Host → DXVK v3 Draw + v5 VB/IB upload

**Experimental integration branch only**: `experimental/ipc-3.0-pscs`; `main`, release packaging and default runtime remain unchanged. This is an evidence gate, **not** a gameplay FPS claim.

## What was already proven (do not repeat it)

- C54 actually ran x86 Client → x64 Host → custom DXVK **v3 resource-bound Draw**, with Host bypass receipt and real pixels; [CI #48741666240](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48741666240).
- C55 extended this Draw path over a genuine Reset/recreate barrier.
- C64 actually ran x86 Client → x64 Host → DXVK **v5 dynamic VB/IB upload**, 152 logical Unlocks in eight 19-update batches across Reset, with full-frame hash parity; [CI #48870130400](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48870130400).
- C66/C68 proved restricted 152→16 physical upload reductions, not gameplay acceleration; [C68 CI #48889245842](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48889245842).

**Missing experiment:** prior C66 four-mode paired runner deliberately set `LDB_C51_DXVK_RESOURCES=0` for every mode. Thus C54's direct Draw and C64's v5 upload had never been independently attested **in the same Host process and eight-cycle workload**. C70's irregular synthetic CPU measurement is a separate question and must not block this.

## M71 exact changes

1. `scripts/prepare_pscs_c53_host.py` emits `M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED` and `M71_REAL_HOST_POST_RESET_V3_RESOURCE_DRAW_CONSUMED` **for every successfully accepted Host v3 resource-bearing Draw batch**, only when `LDB_M71_HOST_PROOF=1`. These receipts are after DXVK has consumed the records and never occur on Host fallback. The Reset side is determined by the actual Host's successful Reset barrier.
2. `scripts/run_c66_real_bridge_merge.py --with-m71 --with-c68 --diagnostic-scheduling` appends a fifth mode, `direct-draw-upload-v5`, to the existing ordinary/C63/C66/C68 comparison. Its real x64 Host has `LDB_C51_DXVK_RESOURCES=1` and `LDB_C63_BUFFER_UPLOAD_V5=1` **simultaneously**, as well as scoped proof switches. M71 demands at least four accepted v3 resource+Draw batches before and after Reset, C54 and C55 bypass receipts, and true C63 multi-Unlock receipts on both sides of Reset. The ordinary and upload-only controls explicitly set all Draw proof flags to zero and must contain no M71/C54/C55 bypass receipt.
3. Reuse exactly the existing eight-cycle actual x86 synthetic D3D9 application, real Host executable and customized x64 DXVK. It creates/recreates real dynamic DEFAULT-pool VB/IB, writes 19 ordered DISCARD/NOOVERWRITE patches each cycle, binds the resources, renders indexed/nonindexed triangles, reads the complete 128×128 render target and performs a real Reset midway. Every mode must agree on all eight full-frame hashes and the expected raster shape; a client error, missing actual Host, missing x64 backend, missing bypass receipt or unequal pixels is a hard failure.
4. **One full push CI** now covers the original four modes plus M71; the separate C70 forward/reverse/forward study remains optional on manual dispatch.

## Strict interpretation

- **Not completed until CI turns green** with the fifth mode, real Host dual-receiver receipts, 8/8 full-frame parity and Reset. No standalone DXVK export or build-success shortcut.
- A green CI proves *synthetic* joint Host replay bypass for Draw and v5 per-Update public Lock/Unlock dispatch avoidance; it does **not** prove that all L4D2 shader constants, texture states, StateBlocks or draw variants are eligible. Ineligible operations still take the original safe Host path.
- It also does not demonstrate a frame-rate increase, eliminate x86 Client serialization, or imply zero-copy x86→x64 pointers. C63 still owns transferred bytes and preserves original wire/replies. Draw and upload operations must remain ordered; partial v3/v5 execution is never scalar-replayed.

## After M71 turns green

**M72 (correctness & coverage):** inspect any remaining Host scalar fallback for the exact M71 fixture, add the minimal missing state/barrier variants, and selectively integrate S1 independent real DXVK coverage. No large runtime switch by default.

**M73 (cost separation):** one matched synthetic execution should account for Client encode/publish, Host dispatch/lookup, public Host replay versus direct receiver, DXVK CPU work and Vulkan submission. Report nested timings explicitly rather than summing overlapping spans, and require repeated warm runs before performance inference.

**M74 (game validation):** only after the semantic gate, ship one opt-in experimental test package for **one** consecutive game recording: empty scene → high-pressure infected flashlight off → same pressure flashlight on, with unified logs and FPS/frametime/1% lows. Neither C70 nor the M71 CI substitute for this.

## Current verification ledger

- Source/runner/CI modifications: **committed**.
- True M71 combined fifth-mode CI: **running / result not yet established at document creation**.
- In-game result / FPS improvement: **not tested**.

# C54 — actual Bridge Client → Host → customized DXVK execution, no game needed

**Experimental-only.** The objective is structural proof that the original two-process Bridge has entered the DXVK v3 direct Native resource-Draw receiver. C54 is not a new IPC protocol, a second Host engine, a game release, a diagnostic benchmark, or evidence of FPS improvement.

## Live end-to-end path

The 32-bit `test_c54_real_bridge_client.cpp` executable explicitly loads the **actual compiled** `dxvk_d3d9.dll` and calls its D3D9 COM API. The normal Client process initialization should launch **the actual matching** `L4D2Bridge64.exe`. The Host's ordinary device and resource creation commands populate `gpD3DDevices` and `gpD3DResources`; ordinary Native SetState, SetStreamSource, SetIndices, shader bind and Draw commands then follow the real PSCS reader, `ldb_c53::build` lookup and DXVK receiver v3. The Host loads the **same pinned customized DXVK x64 DLL** that passes C51/C52 independent real-device tests.

C54 is intentionally different from C52: it uses **no test-owned PSCS envelope and no hand-created Host DXVK resource map**. Instead it validates real Bridge initiation, real device/resource creation, an actual Host command loop, both primitive and indexed Draw, GPU/soft-Vulkan RT readback, and disposal/recreation of buffer resources in four cycles.

## Strict default-off comparison

`scripts/run_c54_real_bridge.py` launches two completely separate temporary application roots, using identical matched C53 binaries, exact DXVK v3 and minimal `c54_bridge.conf`. One run has `LDB_C51_DXVK_RESOURCES=0` (normal Host replay), the second has `=1` (optional DXVK direct path). Each must successfully render and read back four actual triangles. The Host's isolated source overlay logs `C54_REAL_HOST_DXVK_V3_RESOURCE_DRAW_BYPASS_PASS` **only** when the real Host has successfully consumed a Native Draw batch **with at least one resolved Host-local resource binding** and the one-shot proof environment switch is enabled. The marker must be absent in the replay control and present in the opt-in run. Merely finding good pixels from the fallback path cannot pass.

The test is appended to the same pinned DXVK Windows CI job **after** C52 cross-process DXVK proof, so the compiled backend is the exact same DLL. It builds all three matched Bridge roles from the exact frozen code and emits a separate experimental evidence artifact. A failed compile, startup, rendering, readback, timeout, direct-path receipt or missing Host logs fails the run.

**Current status:** C54 is source/CI integration, not yet a passed runtime. Preserve stable `main`, backup branches and all official releases. No installation in a player's game directory. C54 needs to pass before using it as justification for changing shader constants or texture binder architecture, and before any FPS estimates.

## Next technical decisions

If C54 passes, extend the real-Host test to cover Reset and resource ID recycling, unknown/foreign device rejection and non-null shader binding. If the Host only falls back, inspect the Native record boundary and actual intercepted commands rather than claiming direct execution. Only when actual coverage is confirmed should shader constants and texture binding join the same DXVK State→resource→Draw boundary; leave IPC2 production and the current stable bridge untouched.

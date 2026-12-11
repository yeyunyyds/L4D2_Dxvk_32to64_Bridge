# Candidate 32 — close Host generic-state DXVK timing blind spots

**Experimental, opt-in diagnosis only.** Does not change official/main or the frozen compatibility backup. Does not change IPC message layout, number/order of game commands, resource lifetime, D3D9 arguments, HRESULT handling, GPU draws, or user-visible renderer configuration. No performance uplift has been measured or claimed.

## What was wrong with earlier attribution

Candidate29 showed that certain Host API categories from an empty-scene Candidate23 diagnostic log had **no recorded `backend_call` subphase**. The remaining Host handler time was marked `unattributed`. It would be incorrect to call those hours of accumulated calls **pure Host replay overhead**, because the actual D3D9/DXVK COM calls were *inside the unattributed bucket*.

The existing classifier in `api_wait_commands.h` maps:
- `RenderTargetBinding`: `SetRenderTarget`, `SetDepthStencilSurface`.
- `TextureBinding`: `SetTexture`.
- `ShaderConstant`: vertex and pixel `Set*ShaderConstantF/I/B` — six combinations.

All **nine** corresponding generic Host dispatch calls in the pinned NVIDIA Bridge source were plain `pD3DDevice->Set*(...)` calls, without the existing `l4d2_api_wait::backend` timing helper. They all feed DXVK exactly once and none are among the eight PSCS Native direct opcodes.

Therefore a large `unattributed` share for these groups is a **diagnostic coverage gap**, not proof that Client/Host duplicated DXVK work.

## Implementation

`scripts/prepare_pscs_host_state_backend_probe.py` runs after the exact PSCS Native overlay and Candidate30 buffer-copy probe, **before** the matched build identity is frozen. It:

1. Fail-closes on missing, duplicated or already-instrumented Host state callsites.
2. Wraps the nine **existing** COM call expressions in the established default-off helper, e.g. `l4d2_api_wait::backend([&]() { return pD3DDevice->SetTexture(...); })`.
3. Preserves the calling statement, original argument expressions and their order, optional-response handling and HRESULT path. It never calls the COM method a second time.
4. Updates the generated Native overlay's source hash manifest, ensuring matched binaries take a new source-dependent build identity. It does not modify `patches/l4d2-bridge.patch` or stable source.

The C30 buffer probes remain additive: `host_buffer_prepare`, `host_buffer_copy`, and successful-upload size histograms, while `backend_call` also records Host D3D9 calls in these previously uninstrumented generic state families.

## Evidence and limits

The source-only C32 unit tests verify exactly nine wrappers and reject source seam drift or double wrapping. The [Candidate32 Windows CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-host-state-backend-probe.yml) also runs C30 default-off diagnostics tests, original VB/IB Lock/Unlock semantics, matched native Client32/Host32/Host64 IPC suites, and production game x86/x64 Release compilation.

No old log can be retroactively reclassified into backend time. The older empty-scene data remains useful for command counts but **cannot tell how much of these categories was DXVK**. A later trace from the C32 probe, if any, can report `backend_call` and residual `unattributed` separately; these are accumulated thread-wall times **not GPU time, frame critical-path time or CPU cycles**. A diagnostic-ON capture may perturb the very small per-call costs.

For real performance comparison, x86 native DXVK versus LDB x64 must render equivalent work in the same high-load scene and driver/setting conditions. Unmatched earlier screenshots cannot prove all of the difference comes from IPC or Host command replay.

## Decision

The safest next step is to **finish the diagnostic gap closure** rather than optimize the PSCS protocol again. If the Host generic-state category's backend cost dominates, investigate how DXVK x64 processes state calls or whether actual work differs from native x86; if the residual and Client waiting dominate, investigate command buffering, scheduling and upload ownership, using one common high-load window. No default change should be made based on existing idle-only evidence.

# LDGF D3D9 command trace — isolated Bridge research branch

This is **not** a production LDB update, not a game renderer-phase
callback and not a FidelityFX source. It only traces calls received
by the 32-bit Bridge Client from the actual game's D3D9 API
entry points. This implementation does not import or reference
any game engine implementation.

## Scope

The opt-in trace records an integer-only sequence of attempted
`BeginScene`, `EndScene`, `SetRenderTarget(0)`,
`SetDepthStencilSurface`, `Clear`,
`DrawPrimitive`, `DrawIndexedPrimitive` and UP variants,
`Present`/`PresentEx`, and `Reset`/`ResetEx`.

Each D3D9 device Present/PresentEx **attempt** emits at most one
bounded text record with sequence ordinals, call counts, resource
binding event positions, and balanced/unbalanced scene calls.
The schema-2 receipt additionally reports completed Begin/End scene
cycles, Draw attempts in the most recently completed scene, the
maximum Draw attempts in a completed scene, and the last EndScene
ordinal. These are still Client API-attempt statistics, **not**
world/HUD/viewmodel classification or native GPU execution. The
statistics reset at each Present or Reset.
Direct calls to an additional swapchain's `Present` bypass these
device-method counters and can therefore leave missing records.
The present Client observer is intentionally NOT a complete
swapchain/global Present recorder. It does not
intercept actual GPU queue completion, identify main world versus
HUD, identify a Vulkan image, read shader resources or
infer source render authority. A D3D9 method might fail after
the observer receives it. Multi-threaded Client calls are
accounted for per-producer-thread, not globally ordered.

The output is **at most 64 Present-attempt rows per thread**.
Do not use an enabled command trace for FPS benchmarking: even a
bounded synchronous log append at Present can change CPU-side timing.

There is no per-Draw logging, no thread, timer, network transport,
COM hook, dynamic allocation or additional game/Bridge IPC.
Default is completely OFF. When enabled the log is
`LDBCommandTrace.log` beside the loaded x86 Client DLL
(normally the game's `bin` directory), not the x64 Host.

Even a record showing many draws followed by a particular
Depth/RT bind **cannot** establish the pre-HUD world render
boundary or genuine depth pixel contents. Its explicit
`native_gpu_executed=0 world_verified=0 prehud_verified=0
depth_pixels_verified=0 sdk_dispatch=0` fields are intentional.

## Experimental source overlay

The branch starts at the independently pinned custom Host
adapter commit `84784fada8eebb864a4a63d4cbc8df3e4a1dc2ee`,
not the production LDB release branch. The base Bridge patch
is not changed.

To instrument a dedicated source checkout, not a game install:

```powershell
python scripts/prepare_bridge.py
python scripts/apply_ldgf_d3d9_command_trace.py --check
python scripts/apply_ldgf_d3d9_command_trace.py
```

The overlay rejects the wrong upstream commit, an unapplied or
changed base patch, missing D3D9 method anchors, and partial prior
instrumentation. It copies two small observer headers alongside the
pinned Client D3D9 translation unit and inserts one conditional
integer observation call after each existing healthy-Bridge guard.
The original Bridge command payloads, protocol, return values,
call order and error propagation are otherwise untouched.

The overlay operates only in the already prepared
`.deps/dxvk-remix` *source checkout*. To remove just the
overlay, without removing the underlying LDB base patch:

```powershell
python scripts/apply_ldgf_d3d9_command_trace.py --remove
```

Build the isolated custom Bridge Client/Host together using
its existing build instructions. Do not replace the official LDB
Client or Host or publish mixed binaries. For manual offline
diagnostics run a separate nonproduction game installation,
with non-secure gameplay (e.g. `-insecure`), and only then set:

```powershell
$env:LDGF_BRIDGE_D3D9_COMMAND_TRACE = "1"
```

The environment variable must be set **for the game Client
process before launch**. Restoring it to disabled and restarting
removes all hot-path observation overhead except the tiny
research compile-time guard. No security or VAC guarantee is
made for experimental builds.

## Next evidence gate

Pair independent x86 Client API attempt records with the
custom Host's actual D3D9/DXVK command processing using
separate, explicitly verified ordinal/UID domains. Do not
assume a Client Begin/EndScene sequence equals one L4D2 frame
or that the last Draw before Present is the world/HUD boundary.
A true renderer-phase producer still needs independent
authentication before private GPU Depth copies or SDK Dispatch.

No public LDB release, main branch, game binary, GPU image
ownership or FSR3 Dispatch is changed by this research tool.

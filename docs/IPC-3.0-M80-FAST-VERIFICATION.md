# M80: two-track DXVK verification without repeated compilation

The M80 change set is **x86 Client + x64 Host**, not a DXVK renderer change.
The S1 Shader v5 receiver, same DXVK 3.2.1 pinned base, and M79 Buffer/Image
OOM protection were **already compiled and tested** in genuine Windows/Vulkan
run [48926084682](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48926084682).
M80 CI performs pinned source-locked overlay preparation but reuses that
exact original built DLL, subject to SHA256 verification:

```
cbd622cb3fe3d54e05cf267df757da0b0898efc0161ab36de81f26a3b4010121
```

The entire source-compatible DLL is extracted from action artifact
`M79-OOM-GUARD-S1-S4-RESEARCH-48926084682`, nested in
`m79-oom-guard-unified-RESEARCH.zip`, then staged as
`dxvk-c45/build-c45/d3d9.dll`. CI rejects missing or modified bytes.
The S1 v5 ABI, texture+shader pixel parity, M79 genuine OOM recovery,
M74 v4, C62/C65 real Vulkan, and x86/x64 Bridge runs still run on the
**actual pinned x64 DLL**, not a mock or stub.

**Any subsequent change to the DXVK-side overlays invalidates this reuse**
and must use manual `workflow_dispatch: rebuild_dxvk=true`, or update
the pinned artifact/hash only after genuinely rebuilding and passing every
DXVK test. This fast mode cannot claim a new DXVK build.

The new M80 x86 native wire is gated by `LDB_M80_SHADER_V5=1`,
max 14 float4 vectors per call; scalar fallback is intact. The real
paired test independently checks normal scalar vs versioned v5,
eight actual Draws across Reset, full-frame pixel equality, and
Source S2 / Host S3 counters. This is **not yet a game-performance proof**.

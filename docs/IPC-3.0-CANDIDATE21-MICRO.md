# Candidate 21 — bounded native Host decode micro-optimization

Status: experiment only. No main/fallback/release promotion and **no FPS claim**.

## Proven baseline and observed performance

Candidate 20 corrected-source build `a4e6c22cca4242972fa1f0603c761e13862c9358` passed:
- [Full Native/generic/upload/RPC and matched experimental package CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48538562883): 468/468 cross-process cases, 32 startup cases, x86 Client / x86+x64 Host Release build, 3-file matching package identity and SHA verification. Build ID `ldb-pscs-native-dev+f30a334b22ea236e`.
- [Paired native hot path CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48538562909): full regression/build gates and 96 scalar-transport matched observations.
- Candidate 20 within-run native/compat paired speedup: state C1/C8/C32 = 1.548/1.235/1.156; mixed C1/C8/C32 = 1.679/1.321/1.191. These are synthetic scalar workload ratios, *not* gameplay FPS or actual GPU/host render timings. Different CI runs and host placements cannot be compared as if matched.

## Minimal Candidate 21 change

- The Host Native dispatcher previously used `uint32_t a[6]{}; std::memcpy(a,body,h.bytes);`. It now uses `uint32_t a[6]; std::memcpy(a,body,h.bytes);`.
- The immediately preceding `validNative(h)` gate checks the exact opcode-specific 4-byte word count: SetRenderState 2, SetStreamSource 4, SetSamplerState 3, SetIndices 1, SetVertexShader 1, SetPixelShader 1, DrawPrimitive 3, DrawIndexedPrimitive 6. Every handler reads only these verified initialized words. The maximum is six; no pointer or lifetime is changed.
- This avoids a *source-level* zero-fill of unused array entries. The release compiler may already optimize the original initialization away, so **there is no guaranteed instruction, CPU or FPS saving**. No payload bounds, session health, ownership, ordering, replies, wake spins, resource identities, shader snapshots, or semantic failure behavior is changed.
- Native coverage remains eight APIs. The C20 Host spin policy remains 128 for C1/C8/C16 and 512 for C32; Client remains 128. All other APIs retain generic fallback.

## Build-time safety proof

The native hotpath generator now verifies the **generated** Host dispatcher, not only the opcode declaration. It requires exactly the eight expected handlers, confirms `validNative` exact length/bounds checks remain before consumption, and scans each handler's `a[index]` reads to ensure every accessed word is covered by the opcode's recorded word count. If this contract changes, overlay preparation fails before any binary is packaged. This checker runs only during preparation (zero runtime overhead).

The first guard commit was corrected for Python raw-regex escaping before acceptance. Treat the latest run as authoritative: [Candidate 21 native package CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48540954719) and [full hotpath matrix CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48540954739). These checks must be green before describing Candidate 21 as verified.

## Required acceptance

- Require same CI gates as C20: 468 cross-process full IPC cases, 32 startup pairs, native opcode length/order matrix, x86/x64 Release binaries, package identity/hash, and matched synthetic measurements.
- If compiler/behavior regression appears, revert only this array-initialization edit. The C20 package remains a frozen known-good comparison, not overwritten.
- Do **not** roll this into main without matched gameplay results. Prior C19 real-game snapshots are single runs and cannot prove C20/C21 improvements. Track low-load 208 FPS stable baseline regression, heavy flashlight on, 1%/0.1% lows, p95/p99 frame times, Client/Host CPU, GPU and x86 VA.
- Preserve unresolved PSCS Client `0xc0000005` exit evidence; this patch does not address it.

# M82: synchronized official DXVK 2.6.1 Shader-v5-only paired integration

Source **of truth**: S1 Draft PR #37
(`research/ipc3-s1-dxvk261-port`), exact tested code
`ddc565d27656d2d5cd4ceab8f9bea75d05f371e6`,
official doitsujin/dxvk v2.6.1 commit
`2b1a284f8453baa2bd193709b67e5183074c74ba`.
S1 MSVC/Vulkan actual preflight/pixels/Reset test #48939507404 PASS.

M81 Client/Host combined x86/x64 run #48939972635 PASS on prior custom
DXVK3.2.1, 16 native Float4 records and 8 Direct Draws, shader pixel
parity vs scalar through Reset, and bridge.conf enablement over env=0.
The same CI output is reused by exact SHA only for the isolated M82
migration test; do NOT declare original 3.2.1 DLL compatible with
official DXVK2.6.1 by swapping DLLs in a game installation.

## Explicit experiment boundaries

**The S1 receiver does NOT migrate the C62 BufferUploadsV5 ABI,
C63 Host's optimized upload backend, S3 staging work or M79
Buffer/Image null-allocation guard.** M82 deliberately disables
`LDB_C63_BUFFER_UPLOAD_V5` and routes VB/IB Unlock through
original scalar Host; it tests only actual S1 Shader-v5 Direct
versus an identical programmable Shader scalar control on official 2.6.1.

The two genuine x86 Client/x64 Host processes:
- Reuse exact M81 Bridge binaries SHA-attested from passed CI
  #48939972635, not rebuilt against a different source;
- Load an independently built official-2.6.1 DXVK with S1's original
  C45→C48→C50→C51→v4 texture→v5 shader source-locked overlays;
- Both set `LDB_M80_SHADER_V5=0`; only direct run sets
  `experimental.m80ShaderV5 = True` in the same bridge.conf;
- Omit M78 A/B/C profile for **this standalone isolation only**:
  profile C would enable C63 which is not yet ported;
- Require one actual x64 Host, the exact 16 constants/8 Direct Draws,
  zero scalar Direct duplicates, one Reset, valid UIDs and eight full
  framebuffer hashes matching the scalar control.

## Performance findings and go/no-go

S1's same-source v2.6.1 local x64 CPU-submit baseline is **negative**:
128 real Draws cost scalar 104.35 μs vs Direct native14 232.50 μs;
real texture+VS/PS churn scalar 102.65 vs Direct 247.05 μs.
This does **not** prove full Client→Host IPC Direct is slower or faster:
measure original physical game Present P50/P95/P99 and Host/Client
framing before promotion. Keep Shader-v5 default OFF.

Even if this M82 paired gate passes, **DO NOT game-install**:
full game-candidate selection needs C62/63 real official-2.6.1 upload
port, 2.6.1-compatible M79 OOM recovery or explicit risk acceptance,
S2/S3/S4 synchronized provenance, actual color-check and independent
M82 package SHA. M79 AppHangB1 is separately tracked.

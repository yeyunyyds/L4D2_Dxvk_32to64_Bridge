# M84 genuine Host collector connection for official DXVK 2.6.1

This is **M engineering integration**, not a second S3 renderer fork.
S3 reference source: research/ipc3-s3-261-integration-module at
b19d9d9bd7fda04d0237b4d2186bdfa5ad86ff5e; genuine x64 DXVK
build+S3 adapter proof CI #48945973723, exact DLL SHA256
21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86.

The M Host backend is loaded as `d3d9vk_x64.dll`, whereas the standalone
S3 adapter permits only `d3d9.dll`. M84 copies the otherwise identical
S3 source, expands the *filename check only* to also permit the actual
Bridge-loaded name, and compiles the adapter in the x64 Host translation
unit after M81/S2/S3 source overlays. No x86 IPC or DXVK source changes.

Explicit `experimental.m84S3Telemetry = True` in game bridge.conf:
- Set the two S3 observer env vars **before** the existing DXVK LoadLibrary.
- Attach to its actual HMODULE after COM D3D9 backend initialization,
  checking the **same S3 CI's** C62 device source SHA and M79 manifest SHA.
- At actual successful Reset, emit the completed old epoch, then Rebase to
  the next epoch. Never rebase on rejected Reset.
- At existing M75 quiescent shutdown, emit a single final JSONL snapshot
  with the Host's real session/device epoch, then Close before unload.
- No per-Draw logging, callback transport changes, or forced CPU/GPU sync.

The original x64 Host compile and actual paired-process A/C/v5 test must
pass before the first M84 package. Telemetry defaults OFF. Logged counters
are source-instrumentation evidence only: S4 still requires actual
displayed-frame P99 via PresentMon for high-pressure claims.

**Known limitation:** This source-overlay compiles the collector's .cpp
in the single Host translation unit to avoid modifying upstream Meson.
Once verified, a later cleanup may switch to a distinct linked static
library with the same exported C++ ABI, with separate compile proof.

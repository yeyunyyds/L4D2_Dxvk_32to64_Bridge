# C56 — source-shared Host resource-ID epoch safety (not a fake full Host test)

**Scope:** `experimental/ipc-3.0-pscs` only. No protocol, DXVK, release or game configuration change.

C53 moved the original x64 Host resource-ID lookup into `c53_host_resource_snapshot.h`, shared with the genuine x86→x64 C52 real DXVK pixel test. C55 adds an actual paired Bridge Reset barrier. C56 separately audits the **per-batch map lookup algorithm** against resource lifecycle hazards, using the exact C53 production header.

`test_c56_host_resource_epoch.cpp` compiles with x64 MSVC, includes the exact C53 resource snapshot implementation and executes a fixed Native SetStreamSource + SetIndices + SetVertexShader + indexed Draw byte sequence. It asserts:

1. A duplicate stream bind is deduplicated by `(kind, id)`, while index and shader references remain typed.
2. Deleting an ID from the Host map causes a fresh batch referencing the old ID to fail closed.
3. Recycling the **same numeric ID** with a different Host pointer produces the **new** pointer, never an old retained cached mapping.
4. Clearing all Host maps on an abstract Reset epoch rejects old bindings until objects are reinserted.
5. A vertex shader ID is **not** silently accepted as a pixel shader ID; malformed Native headers or trailing payload bytes are rejected.

These are **pointer identity tokens, not live COM objects**. No fake COM vtable is called, so passing C56 does **not** assert a successful real Host release/Reset, COM reference-count handling, client ID allocator reuse, race-free simultaneous release and Draw, or x86 game FPS. C51 real DXVK receiver does a separate typed QI/owner preflight and C54 does a real Client/Host Draw. The real paired process C55 must also pass its independent post-Reset Draw and pixel hash gate.

C56 is a cheap first line of defense: it will catch any future optimization that mistakenly caches Host COM references or cross-contaminates epoch mappings instead of resolving fresh Host-local IDs for each Native batch. It does not introduce lifetime-long caching or widen the PSCS command ABI.

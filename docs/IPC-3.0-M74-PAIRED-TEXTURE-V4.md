# M74 — real x86→x64 paired native texture v4 + Draw + v5 VB/IB uploads

**Integration:** opt-in implementation imported from `research/ipc3-m74-paired-texture-v4` to experimental `experimental/ipc-3.0-pscs` after independent full real Host v4 evidence. No production `main` or release defaults changed.

## Prerequisites and already-proven boundaries

- M71: authentic x86 Client→x64 Host→custom DXVK v3 Draw and v5 dynamic buffer upload in the *same* Host process, including Reset. Main CI #48892994517 GREEN.
- M72: adversarial wrong initial DISCARD bytes, eight distinct target vertex colors/hashes, all five execution modes and real Reset. Main CI #48893961861 GREEN.
- S1 v4: **independently** passed actual x64 custom DXVK + Lavapipe texture v4 pixels, null→non-null binding, receiver ABI and malformed rejection in S1 CI #48893483187. This was NOT yet cross-process.
- M73: real Host scalar versus native Draw route audit. Its first main paired build failed only on shared x86 source access to x64-only instrumentation; guarded in main SHA `a54f95bf9f2a8a083d40de0f8ade82bb596b4fcf`, revalidation pending.

## Actual M74 executable path (opt-in only)

1. The real x86 Client source is source-locked patched at the existing `SetTexture(Stage,ResourceId)` client call site. Under **`LDB_M74_TEXTURE_V4=1` only**, it submits the same two 32-bit fields via `DeviceBridge::submitNativeScalar`; the existing D3D9 state cache and optional reply semantics are not changed.
2. The existing shared PSCS codec's `nativeWords` additionally accepts `SetTexture=2` **only** when the same flag is enabled. Both x86 sender and x64 receiver retain the ordinary generic path without it. The M74 Host Native prefix eligibility also admits this one opcode only when enabled; no additional consumer or process queue is introduced.
3. Host selects the separately negotiated `LdbDxvkQueryTextureDrawBatchV4` only under the M74 flag. V3's separate export, ABI 3, fingerprint, and ordinary behavior remain unchanged. On missing v4 or complete preflight rejection, the original scalar Host handler owns all commands.
4. `c74_host_texture_snapshot.h` performs bounded *Host-local* typed lookup of the existing resource/shader IDs for v4, including texture kind 5; only x64 COM pointers are passed to the synchronous v4 receiver. The v4 receiver rechecks COM type/owner/preflight and fails closed on partial execution. No COM pointer crosses process IPC.
5. Host M74 success receipt is issued ONLY after a non-null TextureKind snapshot plus completed v4 batch, with separate pre-/post-Reset markers. Existing M71 and M73 receipts also run in the same session.
6. Real synthetic x86 client creates a fresh 2×2 **tinted** texture per cycle, fills it via real LockRect/UnlockRect, then emits `SetTexture(0,null)`, `SetTexture(0,texture)`, VB+IB/shaders and indexed/nonindexed Draw. Each frame still uses M72's fresh cycle-dependent vertex colors; texture tint must visibly change full-frame hashes.
7. CI runs seven true paired-process modes: existing ordinary, v5, merged-v5, inplace-v5, combined-v3, plus **textured scalar-v5** (control) and **textured direct-v4+v5** (treatment). Textured-v4 must match textured-scalar full-frame readbacks on all eight cycles and differ from each untextured control. Every run must actually complete Reset and use x64 Host, custom DXVK; 19 dynamic VB/IB Unlocks/cycle remain mandatory.
8. Main M73 exclusive route check for treatment requires 4 direct Draw, 0 old Host scalar Draw pre-Reset, same post-Reset. Control requires 4 old scalar Draw each half; M74's independent non-null v4 receiver marker requires 4+4. Extra source and resource provenance are fail-closed checks, not timing benchmarks.

## Bounded Host-local source contract

The **real Host resource snapshot** (not an illustrative parser) is compiled on Windows x64 with native headers in [M74 short CI #48899908609](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48899908609), which is **GREEN**. It separately exercises existing v3 ABI coexistence, texture resource ID/type lookup and duplicate-binding deduplication, release/Reset invalidation, numeric ID reuse to a different COM object, null texture binding without a fake ref, and truncated/oversized native payload rejection. The same short workflow validates Python syntax of the source-locked Host overlay and the runner.

The first full M74 run [#48897426397](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48897426397) failed before compiling Host at Python overlay line 35: C++ `//` comments had been written at Python file scope. This and the initial source-identity omission were fixed. Real CI [#48901627156](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48901627156) found a remaining Client-side `submitNativeScalar` whitelist rejection of the first `SetTexture(null)` in the seventh mode. The additional opt-in Client whitelist fix `f1d3f6e2` passed full [seven-mode x86 Client → x64 Host → customized DXVK CI #48903422921](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48903422921).

## Main experimental integration accepted — real seven-mode gate

The first integration attempt [#48906128295](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906128295) completed the entire original five-mode M73/v5 stage, but a **second independent process wave** failed immediately at CreateDevice (D3DERR_INVALIDCALL `0x88760868`). This was not a failed v4 texture Draw; the duplicated Client/Host setup had not reached any textured command. The integrated runner now executes **one** seven-mode session, and the provenance-locked M76 packager accepts either the original exact five M73 controls or an entire separately checked seven-mode M74 result.

The corrected [main experimental actual seven-mode CI #48908350752](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908350752) is **SUCCESS** (source `3f163cb2b2acbc0fff55f841bd822d7e0896e06f`). All real x86 Client→x64 Host→custom x64 DXVK modes exited zero and passed M72 eight distinct full-frame hashes, original M71 v3+v5, M73 true exclusive routing and M74 non-null v4 texture+Draw separately before and after Reset. The real M76 matched-binary game-candidate package is also built in the SAME successful run, with additional opt-in `texture-v4-v5` mode. Exact inner ZIP SHA256 `69b36206fec6519d6a35d532c50b8ce09aea2a7a96b6be6b6690807152f9b236`. This package remains an **uninstalled, untested L4D2 game candidate**, not FPS evidence or a stable release.

## Strict status

**M74 independently ACCEPTED for a synthetic real two-process graphics workload:** [full CI #48903422921](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48903422921) SUCCESS, all 7 real Client/Host modes including null/non-null texture bind, 8 unique per-cycle frame hashes, M73 4-direct/0-scalar versus 0-direct/4-scalar Draw in both Reset epochs, and independent non-null v4 DXVK receiver receipts. This is NOT game FPS, x86 VA, wide shader coverage or release approval. The v4 capability is opt-in and is now integrated in experimental IPC3 after the real combined seven-mode gate; production `main`, v3 ABI, ordinary fallback and game-engine source remain unchanged.

The independent real seven-mode CI now certifies Client/native SetTexture→Host/DXVK v4 path for the bounded synthetic workload. General game load, graphics correctness outside this fixture, high-pressure P99 and x86 VA remain unverified; StateBlock/shader-constant coverage must be independently validated.

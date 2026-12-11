# C43 — Structural performance gap to native x86 DXVK: architecture review and next direction

**Decision status:** Analysis/engineering priorities based on existing C41 gameplay telemetry and NVIDIA Bridge/Client source inspection. This is a research record, not a runtime modification. Leave main, backup, IPC protocol, commands and release defaults unchanged.

## Evidence provenance and limits

Primary input is the C42 archived C41 gameplay session (archive SHA-256 `587723bba0aa6b44a4b494251c851b0cd6d51c282e53f86f739ed9734de60b2c`) and stable windows OFF 18:42:15–18:42:45, ON 18:42:55–18:43:25, based on a Present-rate step and the user's off-then-on order. The flashlight toggling timestamp was **not** logged. Native x86 screenshots from earlier discussions (257/70/54 versus Bridge ~208/46/31, empty/off/on) were not a controlled matched A/B and **cannot establish the intrinsic native gap or its cause**. The C41 test has `client.apiWaitDiagnostics=True`, `server.apiWaitDiagnostics=True` and the opt-in observer; the overhead of instrumentation is not calibrated. The late `client.dll+0x5210FC` crash has no established causal connection to Bridge.

## Architecture difference

Native: game D3D9 API → in-process DXVK x86 frontend and command stream → Vulkan.

LDB: game → x86 D3D9 Client wrapper + state/capture/ref ownership → per-call encoding and shared writer lock/UID → interprocess buffer → Host x64 command parsing/lookup and D3D9 replay → DXVK x64 frontend + Vulkan. This is **not two GPU renders**; it is an additional set of CPU-side API forwarding and invocation. Even the C14 Native typed lane preserves one Host D3D9 call per surviving game command. Increasing IPC batch size/optimizing spin or record headers cannot eliminate the two D3D9-facing frontends or the per-command work.

The native DXVK baseline may also differ in DXVK version, GPU settings, driver, process scheduling, cache and diagnostic overhead; the available session lacks true GPU time or matched one-scene measurements. Thus the Bridge's structural tax is credible and partly measured but not a proven sole cause of the native FPS difference.

## Fresh computation from cumulative API-wait counters

The numbers below divide **differences between the cumulative timestamps** by the sampled interval and then by observed Present count. They are **average accumulated CPU span costs**, not independent components of single-frame critical-path latency; do not add Client and Host values to predict FPS.

| Stable window metric | OFF | ON |
|---|---:|---:|
| Present calls/s (FPS proxy) | ~32.35 | ~22.98 |
| Client command submissions/s | ~1.010 million | ~1.153 million |
| Client commands/Present | ~31.2k | ~50.1k |
| Client `ipc_submit` total seconds/s | 0.2559 | 0.2824 |
| Client `ipc_submit` accumulated ms/Present | **7.91** | **12.29** |
| Host D3D9 `api` total seconds/s | 0.1823 | 0.2027 |
| Host D3D9 `api` accumulated ms/Present | **5.64** | **8.82** |
| Host `backend_call` seconds/s (instrumented subset) | 0.0646 | 0.0713 |
| Host `unattributed` seconds/s | 0.1174 | 0.1312 |
| Client ShaderConstant `ipc_submit` seconds/s | 0.0908 | 0.0893 |
| Client TextureBinding `ipc_submit` seconds/s | 0.0334 | 0.0405 |
| Both Client classes / all Client `ipc_submit` cost | ~48.5% | ~46.0% |

The two generic/high-frequency families alone accumulate ~5.65 ms/Present **inside the Client submit metric** in the ON window; this is an absolute ceiling on removing that measured span if both magically became free, **not** an achievable FPS improvement, a full end-to-end cost or a prediction for a typed fast path. Actual conversion saves only some of it. Host work may overlap Client work; DXVK backend work is not entirely a Bridge-only tax.

These cumulative metrics also reflect the diagnostic configuration; a production performance statement requires a non-instrumented controlled run.

## Important correction to the C39 interpretation

C39 counts RenderState repetition only within a deliberately **strict UID-consecutive Native-only window**. The observed 0.065–0.094% candidate rate rules out that **specific narrow algorithm as a high-return target**. It does **not** prove a low redundancy rate across *all* setters, shader-constant register uploads, texture bindings or draw boundaries. Intervening non-native operations and local Get/StateBlock observations remain unseen by C39. Do not generalize from its 0.1% figure to the full D3D9 call stream.

## Decision: change optimization target, not invent IPC4

**Primary next direction: eliminate unnecessary per-call cross-boundary work at the x86 Client BEFORE UID allocation**, starting with two large **generic** families, while leaving the already native DrawIndexedPrimitive path alone:

1. **Shader constants:** ~328k/s Host ShaderConstant API calls with ~0.0893 s/s Client submission spans in ON. Source-backed `SetVertexShaderConstantF/I/B` and `SetPixelShaderConstantF/I/B` already perform local validation/shadow updates before sending variable-sized data. First build a default-off tracing/model contract for register-range, data-length, StateBlock, local getter and draw lifetime. Compare ordered game-call results before attempting any pre-UID dirty-range merge. For a first runtime optimization prefer a bounded, typed variable-payload submission that preserves every command/UID/Host HRESULT. A further deferred-dirty design is a separate higher-risk gate.
2. **Texture bindings:** ~183k/s Host TextureBinding calls and ~0.0405 s/s Client submit spans in ON. `SetTexture` updates Client shadow/capture/ref ownership and currently ships a generic (stage, resource-ID) message. A bounded typed `SetTexture` (stage + object ID) is the simpler first fast-path candidate; preserve all COM ref/stateblock and server resource lookup behavior. Eliminate equal redundant calls only after correctness evidence including resource lifetime, optional replies and deviceloss.
3. **Vertex input:** ~263k/s Host class in ON. Some `SetStreamSource` and `SetIndices` already use the 8-opcode Native lane. Attribute the *remaining* calls (`SetVertexDeclaration`, frequency/streams etc.) before expanding; do not treat all 263k as generic.
4. **DrawIndexedPrimitive:** ~99k/s and already Native typed. It is the *semantic boundary*, not a safe elimination candidate. Keep exact draw order and results. Focus on avoiding redundant surrounding state submissions, not dropping draws or moving them past barriers.

A narrow high-frequency typed expansion is a **low-risk, moderate-payoff entry point**. The only plausible larger breakthrough within a two-process bridge is a validated **draw-boundary state-delta / command-packet** system: instead of forwarding every redundant state change, maintain a correct Client shadow and send a bounded finalized state delta before each draw, with a strictly ordered fallback on StateBlock/queries/readbacks/Reset/fault/unknown commands, resource reference retention and reply correctness. Such a feature may reduce Client IPC volume **and** Host replay D3D9 calls, unlike simply changing the message encoding. It is hard, not yet justified by measurements, and must be developed behind an opt-in pre-UID contract with independent cross-platform semantics tests. C36/C39 alone do not establish eligibility.

## Recommended priority and stop/go gates

- **Next C44:** Audit exact generic packet/copy/Host lookup costs for ShaderConstant and SetTexture, and build a source-checked CPU-only typed-path model + semantic tests. First integrate the simpler scalar SetTexture typed path **without dropping calls**, then a variable-payload shader-constant typed path if safe. Keep current original path as default fallback. Reuse established writer mutex, UID, pending flush and per-command HRESULT. No second independent publisher.
- **C45 contingent:** Only if full-command trace evidence (key + register range + draw/stateblock boundaries) shows useful repetition, prototype pre-UID dirty-state/draw-packet staging. Require exact command order and result preservation in default-on configurations; enforce default-off until game evidence. Do not infer this from C39 limited counters.
- **Transport choice:** Assess the same producer-level savings on stable IPC2. If they can be applied to IPC2, no new rewrite/IPC4 is warranted. IPC3 can be justified only by end-to-end gains after accounting for diagnostic overhead.
- **Reality check:** An x86 game bridged into x64 cannot be expected to match in-process native DXVK on CPU-bound, extremely high-call-count scenes without substantial reduction in forwarded work, but there is **no proven absolute ceiling**. If highest FPS matters above x64 resource headroom, native x86 DXVK is the structurally shorter path.
- **Next single decisive performance check (only after building a candidate):** Same scene, DXVK version, settings, mods, flashlight state and diagnostic toggles, compare native x86 vs stable IPC2 vs new candidate using externally observed frametimes and GPU-bound/utilization indicators. The existing user data suffice to choose C44 now; do not demand repeated C8/C32 tests just to confirm the conclusion.

**Current verdict:** stop C39 RenderState compaction and generic IPC spin/packet microtuning. Work on *less work sent and replayed per frame*, especially ShaderConstant and TextureBinding; only then pursue draw-level state deltas if opportunities are actually demonstrated.

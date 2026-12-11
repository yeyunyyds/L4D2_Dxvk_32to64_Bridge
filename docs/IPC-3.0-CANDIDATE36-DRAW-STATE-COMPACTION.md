# Candidate 36 — Draw-boundary state coalescing: contract first, no game integration

**Status:** C++ CPU-only prototype + Windows/Linux semantic contract CI. Does **not** alter Bridge Client, Host, DXVK, stream opcodes, packet format, defaults, build identity, gameplay behavior, release or main/backup. No observed FPS gain or claim of full D3D9 correctness.

## Motivation and existing opportunity

The original native DXVK x86 / LDB Host64 frame-rate screenshots (257/70/54 vs 208/46/31 across empty/infected off/infected on) are unmatched and cannot identify a root cause. The Bridge adds Client proxy/state management, cross-process IPC and Host D3D9 calls. Candidate 19 PSCS native dispatch bypasses generic command-object lifetimes for eight selected operations **but still invokes backend D3D9 once per surviving state/draw operation**. Thus packet optimization alone cannot remove individual Host D3D9 setter invocations.

A pinned NVIDIA Bridge Client source inspection found **an existing optimization**: `GlobalOptions::getEliminateRedundantSetterCalls()`, loaded from `eliminateRedundantSetterCalls` with source default **false**. Client setters for RenderState, Transform, Light, LightEnable, TextureStageState and SamplerState (and their capture-state branches) check it and return S_OK when the proposed value matches a recorded one. The LDB distributed `config/bridge.conf` does not currently set this option. The existing `client.dedupIndices`, `client.dedupStreamSource`, and `client.dedupVertexConstants` are **separate** optimizations and do not imply this global NVIDIA setting is enabled.

An **optional, not installed** `config/DRAW-STATE-REDUNDANT-SETTER-EXPERIMENT.conf` includes the single `eliminateRedundantSetterCalls = True` switch. It is broad (not RenderState-only), opt-in and requires full game/selected Host restart. Never change shipped defaults based on synthetic tests. It may alter per-call HRESULT behavior and stateblock/game/mod compatibility, so success is not assumed.

## Experimental C++ compactor

`experiments/ipc-3.0/core/draw_state_compactor.h` is a bounded (1..4096 entries, default 64) **conditional final-state model**, not integrated runtime code.

It only accepts an event of class `RenderState` if every one of these explicit admission conditions holds:

1. The caller **previously validated** the numeric state write's domain.
2. **No per-call Host response** is required.
3. **No StateBlock recording** is active.
4. **No externally observable side effects** or intervening reads are allowed.
5. **No transport UID / outstanding Host command has already been reserved** for this write.

A normal event has default-deny fields: `locally_validated=false`, `response_required=true`, `externally_observable=true`, `transport_uid_reserved=true`. Nothing in the existing game bridge automatically satisfies all these conditions.

Within one uninterrupted and same-device run, the latest write to a given `(device, render_state)` key supersedes earlier pending writes. Surviving calls retain their original relative order by last occurrence; different device IDs immediately flush. Any Draw, DrawIndexed, Generic/unknown, Query, StateBlockBegin/End/Capture, Resource, Present, Reset, Readback or unapproved write **flushes** the batch first. Reaching the bounded buffer capacity also flushes. End-of-stream flush is explicit. No sampler/texture/shader/resource pointer is eligible.

**Critical caveat:** The mock verifies final numeric render-state values at observable command boundaries, not whether omitted `IDirect3DDevice9::SetRenderState` calls would have returned an error, affected backend fault/recovery behavior, changed COM reference ownership, or been recorded by a device's state block. The prototype intentionally **cannot** be admitted as game-safe solely on these tests.

## Tested contracts

`tests/ipc-3.0/draw_state_compactor.cpp`:

- Last-write position and surviving order (e.g. A1, B8, A2 → B8, A2, Draw).
- Barriers for Draw/DrawIndexed, Query, StateBlock Begin/End/Capture, Resource, Present, Reset, Readback and unknown operations.
- Forced keep for unvalidated, response-required, StateBlock-recorded, externally observable and preallocated-UID state operations.
- Cross-device separation, buffer-capacity forced flush.
- 700 deterministically seeded 150-event randomized traces (105,000 total **synthetic**, not game calls), verifying observable final-state maps at each barrier and that no observable command disappears or survivor is reordered.

Portable CMake contract: `tests/ipc-3.0/draw_compaction/CMakeLists.txt`.

[Windows/Linux C36 CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-draw-state-compaction.yml). The initial run exposed a **test assertion defect** (expected a third output for two unsuppressed commands); corrected and rerun. The later run added a strict pre-reserved UID gate and validated it. A passing test establishes only the model contract, not pixel output or in-game performance.

## Most important production integration blockers

1. **UID and reply lifetime:** Existing Client `ClientMessage` and Native `submitNativeScalar` allocate UIDs at submission. Dropping an already-allocated command could alter Client/Host UID and pending-response accounting. Admission must occur **before** the UID is allocated; only emitted commands may be numbered. The present model treats its UID field as a synthetic trace identity.
2. **API HRESULT semantics:** A future local fast-success decision must not hide backend `D3DERR_INVALIDCALL`, lost-device, validation or optional `sendAllServerResponses` behavior. No accepted proof exists yet for a general `SetRenderState` write. A dry-run counter or a narrow established no-op skip is safer than enabling broad last-write-wins today.
3. **StateBlock and getters:** Client shadow, `GetRenderState`, Begin/EndStateBlock and Apply/Capture must remain correct. Consecutive writes **inside** recorded state block are not eligible. Any API that may observe intermediate state must force a flush.
4. **Writer ownership and ordering:** Multiple Client callers must share an ordered gate. Partial sends, resets, exceptions, fault exit and shutdown must not reorder pending writes across generic/uploader/reply boundaries or lose the final pending state. The placeholder `std::vector`+erase model is **not** a production hot-path data structure.
5. **Proof of opportunity:** The old API-wait logs count aggregate categories but **do not contain individual RenderState keys or repeated pre-Draw values**. They cannot tell whether overwritten eligible setter calls exist at useful volume in high-pressure scenes. Even a large synthetic reduction does not predict FPS.

## Engineering decision

**First** evaluate the existing, opt-in NVIDIA redundant setter switch (without changing defaults or requiring multiple C8/C32 microbenchmarks). It skips equal values before transport, whereas the new prototype seeks to eliminate intermediate changing values that are overwritten before any observation. These target different cases.

**Next**, only after admission/UID/error/stateblock semantics are fully proven, consider a narrow **Client-side** pre-UID staging integration on a dedicated experimental subpath with a complete fallback and disabled-by-default policy. Prefer IPC2's established transport; there is no necessity to adopt the PSCS rewrite for this idea. Do not rewrite the Host dispatcher or start IPC4 based on C36.

**No promotion to main**, no claims of a native DXVK performance ceiling, and no claim that Host double-renders the scene.

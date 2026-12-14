# IPC1 S4 independent source lock and high-pressure displayed A/B admission

Issue: #108, target `experimental/v1.3.8-ipc1`. This is **separate from M105 #76 / S4 P0 #25**. No stable v1.3.8 or M100 source changes.

## Source and compile gates

LDB control `939bf4f102d5339fca0360f2f55a7267a64e2091` is v1.3.8. True NVIDIA `NVIDIAGameWorks/dxvk-remix` source `9aa74f8dfad2188efbd0f717c64d9f8fa909787e` supplies exactly seven `bridge/src/util` Git blobs. Exact baseline and fingerprints are the central source-of-truth `docs/IPC1-UPSTREAM-EXPERIMENT.md`.

The independent S4 script `scripts/s4_ipc1_upstream_source_gate.py` verifies all seven genuine raw Git blobs, not just a source filename or an old post-PR6 LDB file. Windows/Linux CI checks out the **exact NVIDIA commit**. Baseline path stays immutable.

After S2 builds the candidate, rerun with `--compiled-util-dir <actual-final-bridge-util-path>` to hash all seven **final prepared compile inputs**. The outcome is one of:
- `SOURCE_DRIFT_REFUSE` — upstream content is not the exact pinned NVIDIA git object.
- `UPSTREAM_REFERENCE_VERIFIED_ONLY` — pristine NVIDIA reference checked, no prepared candidate build proof.
- `PREPARED_INPUT_DIFFERENCE_NEEDS_DECLARED_ADAPTER_REVIEW` — at least one compiled file differs, require an explicit per-file outer adapter diff and one-by-one justification, never silently claim pristine.
- `ALL_SEVEN_COMPILED_FILES_BYTE_EXACT` — all seven files remain byte-identical, **still** not proof that x86 Client32/x64 Host64 correctly compiled or executed.

Record actual S2 prepared source manifest, compiler flags, DLL SHA256 and matched installed game process. Exclude PR#6, post-PR6 patches, IPC2/PSCS, M105. Confirm all eight Native fast-path callsites return to legacy command semantics and not just a disabled toggle; preserve non-transport R3/R4 effects where possible. A disabled Native fastpath is a material confound that must not be disguised as IPC performance.

## Same condition alternating test

S4 `scripts/s4_ipc1_display_ab_gate.py` evaluates actual submitted displayed-frame durations (ms), never average reported synthetic FPS. It requires `A_v138,B_ipc1,B_ipc1,A_v138` or reverse BAAB ordering *per scene*; separate scenes `empty`, `horde_lights_off`, `horde_lights_on`. Every record requires exact Client32/Host64 hashes, DXVK version and compiled DLL hash (target DXVK 2.6.1), mods fingerprint, game quality, map, build version, same frame-capture clock and Native status. **Each of the repeated A and repeated B runs must match its own Client/Host binary SHA256 exactly; A and B themselves have different binary hashes by design.** Require explicit DXVK version `2.6.1`. At least 60 seconds of continuously validated displayed frame times **per trial** are required; sub-minute isolated microtests are excluded from P99 and long-frame-rate comparison. If Native differs across A/B, `NATIVE_FASTPATH_CONFOUND`, not a clean IPC comparison. If the candidate forces Native OFF, a third-arm `C_v138_native_off` may be collected separately as a control; it cannot silently replace the true v1.3.8 A.

Compute display-derived mean FPS, **display frame P99** using actual nearest-rank, frames greater than 50ms per observed minute, and optional Client CPU/Host CPU/IPC wait. Report paired deltas only when the ABBA pairing passes basic declared correctness/continuity checks. `performance_claim_authorized=false` regardless of a submitted trace because independent physical game replay, correctness and source verification are not performed by this script. False/unknown continuity, crashes, stalling, dropped commands, incorrect pixels, unverified modes and changing DXVK/mods cause exclusion, not a win.

Example:

```powershell
py -3 scripts/s4_ipc1_upstream_source_gate.py --upstream-root .\pristine-nvidia --out .\source-audit.json
py -3 scripts/s4_ipc1_upstream_source_gate.py --upstream-root .\pristine-nvidia --compiled-util-dir .\prepared\bridge\src\util --out .\compiled-input-audit.json
py -3 scripts/s4_ipc1_display_ab_gate.py --input .\real-matched-abba-traces.json --out .\display-ab-review.json
```

All raw frame traces must be actual measured displays, associated with one stable scene and active game motion. No user test scheduled by this S4 source-only handoff.

## Handoff to S2 and central

S2 owns upstream IPC restoration and the first matching Windows x86/x64 compilation/correctness attempt. S3 supplies queue-wrap/upload/reset negative tests. S4 independently reviews prepared file hashes/actual path (ordinary command or Native shortcut) and high-pressure alternation after S2 provides an authorized candidate. No player package, performance claims, new game instrumentation, formal build or M105 hotfix in this PR. The user-observed frozen M105 Mode0 remains P0 and separate; if priorities conflict, complete P0 triage first.

## Updated #108 live S2 first compatibility failure and execution path caveat

S2's first actual Windows x86 Client32 build [CI #49208501231](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49208501231) establishes the **correct original NVIDIA seven-file source**, but the client build fails: the outer v1.3.8 caller expects post-upstream `Command::finish`, `Bridge::healthy`, `ldb_c32::ApiEntryScope`, and other LDB state interfaces; `gbBridgeRunning` has conflicting outer types. This is real API mismatch evidence; S2 owns minimal non-IPC outer adaptation. Replacing NVIDIA `util_bridgecommand.h/cpp` with LDB PR#6+ is NOT an allowed workaround. No built Client32/Host64 pair or physical two-process correctness exists yet.

The revised S4 A/B script requires per-real-run `observed_execution_paths` with non-negative **observed** counts for `legacy_command`, `public_v2`, `internal_direct`, `native_shortcut`. All-zero or absent counters fail closed; Native declared disabled but observed nonzero shortcut fails. The review explicitly emits `candidate_legacy_renderer_only` and `candidate_internal_direct_observed` per high-pressure paired condition. A build that executes public D3D9 once per command is a **transport comparison**, not achievement of direct internal DXVK consumption. An internal path declared by source comments with zero observed hits cannot become proof. These are user-supplied run counts, not independently authenticated game events.

S2 current work is still before the first compatible x86 Client binary. S3's unchanged NVIDIA command/data circular buffer native tests are valuable queue unit evidence but not real LDB Client32↔Host64 process tests. Zero additional game instrumentation or user play requested for this S4 handoff.

## S4 independent **real S2 poststage** source audit

Latest S2 original NVIDIA adaptation [PR #109](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/109), exact pinned source commit `5f4b3094a2b39e69a55a055c9c679077c5bb0a6f` and `stage_ipc1_s2_outer_abi.py` Git blob `0411a6d4e567fbf96c5177cfe48a18b7392a1b6d` now restore the original NVIDIA Host eight VB/IB Lock/Unlock/Set* cases and multiple Client shader constants, stream/index, query/state-block serializers and readback helper in OUTER application files. Its actual x86/x64 game Bridge still has native compile errors as recorded by S2 #108; no player game/FPS proof.

New S4 source verifier `scripts/s4_ipc1_poststage_semantic_gate.py` has a **distinct pristine reference checkout** and a **separately staged S2 working tree**. Both are pinned to genuine upstream `9aa74f8`; S2 original `prepare_ipc1_nvidia_original.py` then its real `stage_ipc1_s2_outer_abi.py` run on only the latter. The S4 auditor then independently checks seven actual prepared util Git blobs and the full source contents of eight exact upstream Host case spans and six separately identified original Client regions, plus the LDB retained VB/IB Unlock wire word ordering. Any missing/duplicated region or later `bridge_data::fields/payload` in the final Client fails closed.

IMPORTANT: the original Host and Client code imports also discard later LDB diagnostic/ATI dedup/PSCS and C19 Native behavior. Even if the source regions exactly match NVIDIA, those removed optimizations are a **separate A/B confound**, and this source-only result cannot certify x86 Client/Host builds, two-process correctness, graphical pixels, stable FPS, or direct DXVK internal path. The S4 separate measured A/B gate already requires path hits and Native-state consistency. No M105 edit or new game user testing.

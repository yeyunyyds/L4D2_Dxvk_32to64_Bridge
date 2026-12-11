# M76 — one matched Remote-DXVK game candidate, three switch profiles

**Status (2026-12-11):** Main M73 true x86→x64→DXVK five-mode route exclusivity [CI #48899688558](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48899688558) is GREEN. M76 packaging source contract [#48901947916](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48901947916) is GREEN. Full real-binary package CI is [#48902025921](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48902025921); it is **not an accepted real game test or validated performance improvement**.

## Why M76 exists

[Execution plan 2.0](IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md) asks M to deliver a **single binary-matched experiment** rather than ask for separate game installs per node. The experimental x86 Client remains lightweight; the x64 Host runs the custom DXVK frontend. **No published release, stable v1.3.7 branch, backup, game binary or plugin is altered by packaging.**

The actual upstream/full paired CI builds a release-identity-matched x86 Client, x64 Host, optional x86 Host and x64 customized DXVK. After actual M73 Draw-route and M72 pixel/Reset checks are green in the SAME job, `scripts/package_ipc3_m76_field.py` checks all source/binary SHA and PE architectures, v3 resource-Draw/v5 upload exports, exact five-mode route receipts and eight distinct matching full-frame hashes. Only then it writes `m76-verified-game-candidate.zip` and uploads the artifact. If anything differs, packaging fails closed.

## A/B switch profiles (identical binaries, Host, DXVK and config)

| Profile | `LDB_C51_DXVK_RESOURCES` | `LDB_C63_BUFFER_UPLOAD_V5` | Purpose |
|---|---:|---:|---|
| `compat` | 0 | 0 | Same experimental Bridge without direct v3 or batched v5, compatibility reference |
| `scalar-v5` | 0 | 1 | **A**: fixed v5 upload + scalar Host Draw |
| `direct-v3-v5` | 1 | 1 | **B**: same v5 upload + v3 Direct Draw |

All modes leave C66/C68 merge and M74 v4 OFF. **Per-Draw M73 proof, API Wait diagnostics and verbose command logs must remain OFF for real performance recordings.** Do not use the prior source-only `M73_SCALAR_ROUTE` and `M73_DIRECT_ROUTE` text logs as a high-FPS profiler; they change hotpath costs. The future S4-defined M75 lightweight observer must independently verify route integrity and measure its own overhead. Until then, game launch/environment inheritance and true Host route are potential blockers.

## Safe installation and first check

Use an offline test environment, not VAC-protected multiplayer. Back up the whole matched Bridge trio, custom DXVK DLL, config and current logs; shut down the game and old Host. Extract the complete M76 experiment into a separate directory; do not mix files with a stable or another experimental build. The package has no installer and does not modify any Steam configuration. If copying into a disposable game folder, **copy the complete `bin` subtree together**. Check exact build identity/hashes and the actual x64 Host startup log before considering any measurements. Restore the complete backup on failure. This is a custom DLL/Bridge experiment; no anti-cheat safety guarantee is made.

Steam may delegate launch to an already-running process and fail to inherit environment flags set by a parent shell. **A profile name or changed environment variable is not enough to prove which backend executed.** Without a verified Host route, time comparison is invalid.

## Evidence sequence

1. Short screening (diagnostic proof and timing kept separate): same resolution/models/mods, game load, normal movement and one Reset/map change. One continuous capture records empty scene → same view monsters with flashlight OFF → flashlight ON, and user-marked transition times. Logs/build SHA and game+Host PIDs are required. A single run only locates bottlenecks.
2. Matched A/B confirmation only if the short screen is clean: at least five valid AB/BA pairs with distinct warmup, repeated identical camera/game scene and fixed background/window state. Pair `scalar-v5` against `direct-v3-v5`; also compare current v1.3.7 stable installation *separately* while keeping all other game/asset/DXVK settings equivalent. Report P50/P95/P99 **displayed frame time**, long-frame events above 50 ms per minute, 1% Low, input latency proxy, actual x86 min/peak VA and largest contiguous free address region if recorded. Present rate is a proxy only; compare displays only when independently observed.
3. S4 independently checks dropped samples, observer overhead, queue latency, whether the A/B routes actually differed, and whether genuine gain exceeds run-to-run noise. If the route or graphics differ, mark evidence insufficient, not a speedup.

**Targets, not claims:** high-pressure flashlight-on displayed P99 down at least 20% and >50 ms events down at least 30% versus matched stable baseline, while normal-scene regression stays within 3%. No game improvement has yet been measured.

## Scope boundaries

The M76 artifact initially packages only already-proven M73 v3 resource-Draw and upload-v5 toggles. **M74 texture v4 remains isolated** until a separate seven-mode paired x86/x64 validation is green. M75 instrumentation is not silently bundled before S4 signs off its schema. This separation avoids conflating independent DXVK v4, v5 texture/shader ABIs with v5 upload success, or claiming FPS benefit from 8 synthetic Draws.

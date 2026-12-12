# LDB v1.3.8 Native RC1 — C19 convergence and unified field validation

Status: **RC0/RC1 engineering candidate, not a published release**. The build is intentionally sourced from the original C19 field-tested native path, commit `e0136471155648ae5ed7a67fdf39a3c4f8366f4c`. The only new executable input is a release-candidate build identity, salted into the x86/x64 protocol handshake; no C19 renderer, device handling, Native API, Host spin, upload or IPC transport behavior is intentionally changed.

The **primary performance objective is high-model crowd + flashlight ON**. Empty-view FPS is a secondary diagnostic, not a performance-release veto. Runtime visual correctness, live-session freezes, device failures, wrong resources, x86 address-space regression, mixed binary identity and live-session crashes remain safety gates. An **exit-only necola.dll `0xc0000005`** is recorded but intentionally neither fixed nor used as an RC blocker in this round. This is not a claim about why the exit fault occurs.

## RC0–RC4 one-pass scope

| Stage | Implementation and evidence | Decision |
| --- | --- | --- |
| RC0 | Dedicated `release/v1.3.8-native` branch based precisely on C19; fail if production patch, version, native overlay or PSCS core differs from C19 | Code baseline frozen |
| RC1 | New RC workflow and matched 3-binary ZIP, Release PE/manifest/hash check, distinct RC cross-process build identity | GitHub Actions must pass |
| RC2 | Read-only audit of Native submission, fallback ordering, leases, spin, C8/C32 and high-pressure gaps; no speculative source optimizations or crash fix | C19 behavior preserved |
| RC3 | Run original startup matrix and full IPC process-pair regressions, explicit opcode/interleave tests, fixed-pin paired C8/C32 transport profile, no unsupported DXVK changes | CI determines result |
| RC4 | One consolidated real-game matched A/B protocol, field CSV gate and minimal verification for rendered content, ReShade/plugin and x86 VA; choose C8 or C32 from evidence | **Pending operator field data**, cannot be passed by CI |

## What is retained

* Eight C19 Native typed API sites: RenderState, StreamSource, SamplerState, Indices, VS, PS, Draw and IndexedDraw.
* Generic legacy opcode/replies and data lease paths; command UID ordering and mandatory semantic flush boundaries.
* C19 **Host receives spin 512**; Client path spin 128; no automatic batch switching.
* C8 production-style default. **C32 high-pressure trial** is a manual single-variable experiment, not a proven better universal default.
* Matching Client32 / Host64 / Host32 three-file package, matched build ID and protocol salt; no DXVK backend or ReShade binaries are included.
* v1.3.7 upstream production patch, untouched; the packaged `VERSION` denotes the proposed 1.3.8 candidate, while the baseline repo VERSION remains 1.3.7 until release authorization.

## Full-chain CI scope

Workflow: `.github/workflows/v138-native-rc.yml`. It prepares the pinned upstream DXVK Remix Bridge source as in C19, applies the unchanged production patch and Native overlay, generates a **separate** v1.3.8 RC build/protocol identity, runs x86 Client/x86 and x64 Host Release compilation, startup and full IPC regression suites, packages the three files, verifies hashes and package version, and stores evidence. It executes the existing paired synthetic C8/C32 fixture for attribution, **not as a substitute for FPS**. No nightly auto-merge or automatic GitHub Release.

The historic C19 package CI: [48523353315](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48523353315). Original field evidence: [C8/C32/v1.3.7 archive](field-tests/2026-12-10-pscs-c8-c32-v137/README.md). C19 screenshot-only means in the group flashlight-on scene: v1.3.7 C8 = 31 FPS, C19 C8 = 35 FPS, C19 C32 = 36 FPS. These are single-window observations, **not** confirmed release gains.

## Install and rollback (offline testing)

1. Close game and both Bridge Host processes. Back up the exact 3 original Bridge binaries, bridge.conf, existing logs and build IDs.
2. Verify RC ZIP SHA256 against SHA256SUMS.txt; inspect BUILD-INFO.json. The three files are `bin/dxvk_d3d9.dll`, `bin/.l4d2bridge/L4D2Bridge64.exe`, `bin/.l4d2bridge/L4D2Bridge32.exe`.
3. Install these three files **as one matched set**. Preserve the user's DXVK backend, ReShade, plugins, existing bridge.conf, Steam settings, resource DB and game/mod files.
4. In bridge.conf set `client.ipcBatchSize = 8` for the main paired candidate. C32 follow-up changes only the value to 32 and requires complete Client/Host restart. Do not compare with changed rendering quality/mod set.
5. If startup, draw output, resources, reset, live stability, or paired identity fails, close both processes and restore all three original files. This package is not certified for VAC-protected multiplayer; test offline.

## Unified real-game session (RC4; run on the operator's machine)

Use the same game version, map, view direction, workshop mods/high-poly models, resolution, DXVK backend, graphics settings, flashlight direction and focus. Alternate stable v1.3.7 C8 and RC1 C8 in **three or more paired runs**. Each run continuously visits:

* `empty`: empty field, stationary.
* `crowd-off`: high-poly crowd at fixed angle with flashlight OFF.
* `crowd-on`: *same crowd/angle*, flashlight ON; **primary acceptance scene**.

Warm up before captures; reset statistics for each window; measure >=30 seconds per scene, preferably 60–120 seconds. Export real presented frametimes and compute P99 ms, mean FPS, 1% Low FPS, number of frames above 50 ms per minute. Do not use the historical monitoring graph as a new window. Capture source hash/build ID, Client and Host CPU, x86 VA largest contiguous region and total free/committed memory where possible. Do not enable API-wait or per-command diagnostics during primary FPS capture. Preserve separate diagnostic-only logs if needed.

Optionally repeat RC1 C32 **after** the C8 comparison, as a second candidate. Record separately; do not combine C8 and C32 rows as if they were the same treatment.

The field gate accepts a real-game CSV with columns:

```csv
pair,arm,scene,mean_fps,low1_fps,p99_ms,long50_per_min,visual_ok,live_crash,exit_fault
```

Here `arm` is `stable` or `rc`; `scene` is `empty`, `crowd-off`, or `crowd-on`. All three scenes need >=3 matched pairs. Use measured numeric values, not sample numbers. One row is one arm/scene/pair. `visual_ok` records actual in-game output, `live_crash` records crashes **before exit**; `exit_fault` is retained for historical observation and **does not reject** the build.

Evaluate with:

```powershell
python scripts/analyze_v138_native_field.py field.csv --output field-decision.json
```

### RC4 thresholds

High-pressure `crowd-on` requires median paired **mean FPS gain >=8%**, >=2/3 pairs with a positive mean FPS change, no regression in median paired P99 frame-time ratio, and no regression in median paired 1% Low ratio. This is an **engineering acceptance gate**, not a claim the existing C19 screenshot meets it. A visual mismatch or live-session crash in any scene is a blocker. Empty-scene FPS degradation is reported but intentionally not used as a standalone rejection in this cycle. Require manual review of x86 VA and plugin/Reshade compatibility separately (the CSV gate does not measure them). If field measurements are incomplete, status remains **FIELD_NOT_APPROVED**.

## Audit findings and deliberate exclusions

* Native is **not** a zero-copy DXVK direct receiver. Every command still reaches Host D3D9/DXVK. High-pressure gains come from typed submission, selected reduced object/serializer work and possible scheduling effects; synthetic throughput does not prove GPU savings.
* TextureBinding, ShaderConstant, RenderTarget and dynamic VB/IB Lock/Unlock still mostly take generic/lease paths. These are plausible high-pressure follow-ups, but the earlier C27 foreground profiling did **not** prove they can be safely dropped. Folding M71–M76, S1–S4 Remote-DXVK, source-side coalescing or new Host resource caching into RC1 would make the C19 comparison uninterpretable and risk correctness.
* The C19 C32 change raises batching globally (not only Draw); 512 Host spin can increase CPU active waiting. Keep both variables explicit.
* No source code from unavailable/proprietary L4D2 internals is bundled or quoted.
* The 1x1 DXT1 texture failure was also seen in the stable baseline. The PSCS exit-only fault is preserved as a known issue and is **not addressed here**, as requested.

## Release separation

Passing CI means **RC1 package qualified for local gameplay evaluation**, not v1.3.8 released. A production tag and merge into `main` still require actual field acceptance. The Remote-DXVK experimental branches are deliberately left untouched.

# LDB v1.3.8 Native — isolated patch staging notes

**State: STAGING; not released or merged to main.**
This patch-only candidate converges from the [v1.3.8 RC1 first field session](field-tests/2026-12-11-v138-native-rc1-c8-first-pass.md), the [same-day v1.3.7 C8 comparison](field-tests/2026-12-11-v137-c8-rc1-c8-same-day-ab.md), and the frozen **C19** Native implementation. The baseline repository `VERSION` intentionally stays at `1.3.7` until the product release/version-bump phase. The patch archive itself declares **v1.3.8 Native staging** and uniquely identifies the matched binaries; it is not a production tag.

## Change surface and performance priority

C19's exact native command sources, IPC PSCS core, production patch, native bridge adapter and batch logic are frozen. No added render work, no new per-command dynamic tracing, no dxvk/backend change. The prepared output changes only the cross-process build/protocol identity and release packaging metadata. The resulting executable is technically the same C19 native rendering/transport implementation as the successfully game-tested RC1, **but its new build identity has its own binary bytes and still requires normal smoke verification**.

Eight Native commands: SetRenderState, SetStreamSource, SetSamplerState, SetIndices, SetVertexShader, SetPixelShader, DrawPrimitive, DrawIndexedPrimitive. Other D3D9 commands and uploads retain ordered generic fallback and ownership. Host receiver active wait = 512; Client = 128; default batch C8; no automatic C32 or aggressive reordering. Standard external DXVK and ReShade are never overwritten.

### Measured snapshot (not a guaranteed uplift)

| Scene | v1.3.7 C8 | Native RC1 C8 |
| --- | ---: | ---: |
| Empty | 229 mean FPS | 224 |
| High-poly crowd, flashlight off | 48 | 50 |
| **High-poly crowd, flashlight on** | **35** | **38 (+8.6%)** |
| Flashlight-on 1% Low | 30 | **34** |
| Flashlight-on 0.1% Low | 24 | **30** |

These figures came from one screenshot per condition per version, matching 76 parsed Bridge configuration values on the same day. This is encouraging high-load evidence but *not* repeated frame-time measurement; no P99 was recorded. Empty view FPS regression is not a primary release veto. The old exit-only `0xc0000005` also occurred on v1.3.7 and is explicitly excluded from the current fix scope. The small 1x1 DXT1 texture error occurs on both versions. An **in-game** crash, missing rendering, protocol/UID corruption, handshake mismatch, lost resource or persistent severe high-load regression is a release blocker.

## Staging CI and binaries

The workflow `.github/workflows/v138-native-staging.yml` reruns source-seam freeze, 32 startup cases, full x86/x64 IPC regressions, three MSVC Release executables, SHA256/architecture checks, and constructs a matched **three-file patch only**. No GitHub release and no merge.

Package ZIP: `l4d2-bridge-patch-v1.3.8-native-staging.zip`.

Internal files to replace together:

* `bin/dxvk_d3d9.dll` — x86 Client
* `bin/.l4d2bridge/L4D2Bridge64.exe` — x64 Host
* `bin/.l4d2bridge/L4D2Bridge32.exe` — x86 Host fallback

Read `BUILD-INFO.json`, `VERSION`, `SHA256.json`, `INSTALL-AND-TEST.md`. The ZIP does not include DXVK backend DLLs, runtime bridge.conf, other mods, L4N plugins or ReShade. SHA256SUMS is emitted alongside the ZIP. Stop game and all Host processes before replacing; back up the original three files, use a matching triple and leave configurations unchanged. Roll back as a triple if any live-render failure occurs. Test in offline `-insecure` mode: VAC safety is not guaranteed.

## Release gates and next steps

* **RC0–RC3**: source frozen, 8-API/native/generic/upload tests and matched RC1 package already passed in [RC1 workflow 48904304252](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48904304252).
* **RC4**: initial 17-minute RC1 C8 gameplay success and same-day v1.3.7 C8 comparison are recorded. No claim of statistical proof or guaranteed +8.6%. Avoid demanding unnecessary full three-scene reruns: prioritize one short, matched **crowd + flashlight-on** confirmation, plus functional smoke on any new staging binary.
* After the staging CI succeeds and the owner accepts remaining uncertainty, perform a separately reviewed **VERSION 1.3.8 source bump**, update README/change log/release metadata and produce a normal final three-file patch/full release if desired. The staging package is NOT the public release and must not be silently renamed/tagged final.

No material native hotpath change, no new IPC experiment, no action in `main` or `experimental/ipc-3.0-pscs`, and no unauthorized source references to private game code.

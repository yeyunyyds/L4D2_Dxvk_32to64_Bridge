# v1.3.8 Native RC1 / C8 — first in-game field evidence (2026-12-11 PST)

## Identity and protocol

The first user-provided RC1 field session is confirmed **by both Client and Host logs**, not inferred from screenshots:

* Session GUID: `f2bee7bb-9c4a-4372-9893-29f12d6289ad`
* Client process: x86; Host process: x64; both: `l4d2-1.3.8-native-rc1+f19e848bd32960d4`
* Channel: `client.ipcBatchSize = 8`, Client Device + Module `batch=8`. Host-local `batch=1` reader reports do **not** override Client producer's C8 configuration.
* Backend: ordinary x64 DXVK (`d3d9vk_x64.dll`), `server.useVanillaDxvk=True`.
* Runtime: Client 1020 s, Host 1019 s (~17 minutes), start 2026-12-12 01:20 UTC; both logs report successful shutdown and normal Terminate/ACK handoff.
* Reported user config: memory/data/API-wait/color/crash diagnostics off; R3 state dedup and R4 Device inline shader batching on; `client.extendedReplyWait=True`. Several game focus transitions occurred; do not derive consistent sustained frame statistics from full graph history.
* No exception-client file in the uploaded ZIP; this does **not** prove the known exit fault is universally fixed.

## Screenshot transcription

Test order was empty view -> high-density crowd flashlight off -> same type of scene flashlight on. The rightmost top FPS number is the overlay **mean**; the middle number is the **instantaneous** frametime, not p99. Bottom graphs show 1% and 0.1% Low figures at the right.

| Scene | Overlay mean FPS | Instant FPS | Instant ms | Overlay 1% Low FPS | Overlay 0.1% Low FPS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty view | 224 | 240 | 3.4 | 140 | 92 |
| Crowd + flashlight OFF | 50 | 49 | 21.8 | 41 | 33 |
| **Crowd + flashlight ON** | **38** | **39** | **26.4** | **34** | **30** |

### Historical single-shot comparison (NOT a matched A/B)

The prior C19/v1.3.7 archive is at `experimental/ipc-3.0-pscs/docs/field-tests/2026-12-10-pscs-c8-c32-v137/README.md`.

| Mean FPS | Stable v1.3.7 C8 (Dec 10) | C19 Native C8 (Dec 10) | RC1 Native C8 (Dec 11) |
| --- | ---: | ---: | ---: |
| Empty | 208 | 170 | **224** |
| Crowd OFF | 46 | 47 | **50** |
| Crowd ON | 31 | 35 | **38** |
| Crowd ON 1% Low | 26 | 30 | **34** |
| Crowd ON 0.1% Low | 24 | 28 | **30** |

RC1 crowd ON mean **38 vs 31 FPS (~+22.6%)** relative to the historic stable run, and **38 vs 35 (~+8.6%)** compared to historic C19 C8. Do **not** attribute these differences to RC packaging or claim a statistically validated gain: RC1 preserves C19 execution source; workload/mod state, view angle, game version, warm-up, recording windows and normal variance were not re-paired in this upload. High-load improvements are promising; the substantially higher empty FPS further suggests scenario/environmental variability.

The graph's retained history cannot be used as per-frame P99 or duration evidence. The screenshots are one observation per scene, not three matched trials. The original diagnostic-OFF test supplies no per-frame CSV, CPU/Host cycle split, or x86 VA fragmentation data.

## Errors and end-of-session interpretation

* 17:21:44 local, one Client/Host matching `CreateTexture` error: `HRESULT=0x8876086c`, `width=1 height=1`, `format=0x31545844` DXT1, `uid=875127`, `resource_id=61915`. The **same kind** of DXT1 failure occurred in both previous stable and experimental sessions and has not been assigned to this RC.
* At 17:37:19, Client explicitly sent Terminate; Host logged that Module command loop exited unexpectedly, reported ten residual Resource table records plus single shader/vertex-declaration/swapchain/device entries; both Client and Host then wrote `Shutdown cleanup successful`. These shutdown warnings were also noted in the historic archive; they are recorded, **not fixed or counted as RC blockers** this round.
* No log entry confirms an in-game blackout, Native invalid handler, UID desynchronization, live-session exception or session failure. A log cannot replace direct visual correctness checks.

## Evidence integrity

The source images and log bundle were uploaded by the operator in the current conversation. Their raw bytes are **not** included here: they contain machine-local information, and this record preserves hashes for cross-check without copying logs into the public repository.

| Operator upload | Bytes | SHA-256 |
| --- | ---: | --- |
| `image(20261212-013250).webp` — empty | 19230 | `e78bc594afbc8f5d64aaf30ffdcd17f87a7816c07eefd1cba0a83d986a4209e9` |
| `image(20261212-013513).webp` — crowd OFF | 19124 | `5c6528af2e104985dcc90f7a29e209f18e95d0a5446c21292b9532748112e5ef` |
| `image(20261212-013711).webp` — crowd ON | 18676 | `39c329f70da7cd6db292f6f2612f99fbb62ec16828c54c731f9f47293fd256bd` |
| `f2bee7bb-9c4a-4372-9893-29f12d6289ad.zip` — logs | 6865 | `0571c9c2168ffa048a0d4f9881121e8ecf13f997b2f105a927f32adda913e00d` |

## Release decision

**RC3: PASS** (GitHub Actions [48904304252](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48904304252) completed successfully, matched Release triplet published as workflow artifact).

**RC4: FIRST GAME PASS / FORMAL FIELD GATE PENDING**. This is a 17-minute functioning session with high-pressure 38 mean / 34 1% low / 30 0.1% low and no observed in-session protocol failure. The formal three-paired-run plus per-frame P99 threshold in `docs/V138-NATIVE-RC-TEST.md` is not met with one screenshot per scene; no fabricated p99 or automatic FIELD_PASS. Additional tightly matched stable-vs-RC field evidence is required before attributing a repeatable gain or labelling the release verified.

Exit-only faults remain out of scope by explicit operator request. No change to Native runtime source, Remote-DXVK research branch, production main, or stable release tag.

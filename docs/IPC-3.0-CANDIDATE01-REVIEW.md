# Candidate 01 decision and production audit

Status: P1 correctness smoke/throughput fixture passed on Windows and Linux; P2 production comparison not yet passed.

## Verified evidence

Windows run [48487423274](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48487423274), source 3f2b256510bcdf2d89790396ee28e2cf19ea1f0d, artifact 16373840472 (SHA-256 0a5ed2eac7d67406b9884b0ffda88ce955459f21802ed4be46641fb061c51b3d). 444 samples, zero failed (12 correctness + 432 warmup/timed). Linux job also passed; this review quantifies Windows only.

Paired end-to-end speedup per scenario vs generic v2-lock (24 scenario medians):

| Candidate | Minimum | Median across scenarios | Maximum |
|---|---:|---:|---:|
| fixed-lock | 0.392x | 1.532x | 2.942x |
| fixed-spsc | 0.861x | 3.292x | 9.458x |

64-byte, 64-slot paired medians for C8/C32/C128 fixed-spsc: 2.977x/3.561x/4.800x. CPU clock in short Windows samples commonly reports zero; it cannot prove a 90% CPU-cost reduction. End-to-end includes consumer completion but only synthetic handler validation. No production or gameplay comparison; single producer assumption not proven in L4D2. Keep fixed layout as candidate; no P2 pass.

## P0 correction: actual v1.3.7 already has separated payload storage

Reviewed frozen production patch 70bb218ddc62d4ec70d26ee6470884627195e7a5 (VERSION 1.3.7). Its actual transport is Full IPC v2, not a legacy single data ring:
- `ipc_full/message_queue.h`: 64 x 4096-byte command blocks, 256-byte inline threshold, independent UploadPool, descriptor leases and mandatory immediate publication for external data.
- `ipc_full/upload_pool.h`: existing upload storage and lease lifecycle.
- `util_bridgecommand.cpp`: per-command mutex, API-entry deadline handling, C8 configuration, optional R4 inline shader batching.
- The fixed prototype's 16 KiB blocks, simplified record layout and removal of caller mutex differ from production; it does not measure actual Bridge::Command and does not replace lease/reply semantics.

Consequently do NOT build a redundant upload pool as the next step. The structural opportunity is reducing production hot-path overhead and preventing independent resource preparation from occupying the ordered submission path; reuse existing upload ownership/ack rules. Measure whether external lease allocation/growth, copies, forced publication, consumer dispatch, or synchronization actually dominate. Direct-to-existing backing remains a hypothesis, not a demonstrated win.

## Production baseline executable experiment

The new workflow prepares the exact frozen production patch and reuses the existing mechanically extracted Full IPC fixture. It checks the patch/version, preserves source and binary hashes, builds native Client32/Host64, runs C1/C8/C32 with existing stream/mixed/small-Surface known and generic cases, and records repeated wall time and thread cycles. Existing fixture adapter limitations remain: mock application dispatch, RPC and intentional sleeps in stream/mixed, no real DXVK, Device/Module measured together; R4 shader batching requires separate representative cases. These measurements establish production behavior and help select the next matched workload; they MUST NOT be divided by Candidate 01 timings to claim a speedup.

Next: add identical logical API stream and timing boundaries to the production fixture and candidate, use 4 KiB/64-slot geometry, preserve producer multiplicity contract, and compare full payload/lease path with current production. Only add workers if attribution demonstrates an independent stage worth parallelizing. Do not merge or release.

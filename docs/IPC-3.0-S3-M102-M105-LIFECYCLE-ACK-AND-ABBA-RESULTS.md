# S3 M102 / M105 — original Host lifecycle ACK and verified ResourceApi A/B

**Status:** S3-owned research module, experimental DEFAULT OFF. No M100 wire or M90/M99/stable modification, no game binary or standalone player testing.

## 1. Original source identity

- M100 16-byte ResourceToken header SHA256: **1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff**; original 304-byte golden unchanged.
- M105 Host-local seam header SHA256: **1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0**.
- Exact M-owned original Host source checkpoint: **c56e57136a08075a5aae5491f611bebc9f1e3f0c** on PR #76. Both native workflows verify M100/M105 headers, stage one physical copy and compile **M's actual Host lifecycle Ledger, 64-byte original reply structure, Client source Receipts, S2 typed call mapper and original M105 ResourceApi**. S3 does not reimplement those components.
- S3 original persistent Registry remains unchanged as A. Optional new Host checked registry, real D3D9 type/owner attestation and monotone in-flight Pin-cookie adapter is B.

## 2. Real Win64 D3D9 object → Host Ledger → original reply → source token

**[Native MSVC x64 CI #49049175998 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049175998), exact source SHA 4c4028438a20df5a337ec9174eb630fbbd3fdd8a; Windows source/lib artifact 16648029787.**

Compiled S3 source: experiments/ipc-3.0/direct-span/m102_m105_real_lifecycle_win.cpp. Run uses **genuine Win32 Direct3D9 COM VertexBuffer, IndexBuffer, non-null Texture2D**, M-owned original lifecycle Ledger and client source Receipt classes, and S3 checked ResourceApi.

Actual test receipt:

> M102_M105_REAL_D3D9_LIFECYCLE_SOURCE_TOKEN_ACK_PASS create=4 retire=4 uid_gaps=1 3_types=1 gen_reuse=1 reset_busy=1 stale=1 original_reply_auth_simulated=1 ack_failure_rollback=1 pin_balance=1

**Verified behavior:** source cannot resolve a token before Host creates actual resource and delivers a matching lifecycle ACK; bad original UID refuses before S3 allocation. After real Host COM registration, original 64B receipt encoding and source decoding produce exactly identical slot/generation/deviceEpoch/kind/reserved. Source beginRetire immediately blocks typed commands before Host's ordered S3 retirement, and next source-ID reuse must obtain the new Host generation. Old CPU Pin still points to old COM while the new generation points to a different resource. Reset refuses until all CPU Pins drain; source Reset clears old tokens. Simulated failure to acknowledge a Host create rolls back S3 registration, permanently faults the old session and prevents source from seeing an unacknowledged token.

**Important limits:** COM objects are real; original queue reply AUTHENTICITY is simulated by a strictly gated in-process callback. This is NOT proof that real game Client32/Host64 lifecycle responses, D3D9 API callsites, original synchronized writer, Reset barrier or GPU fence are connected. No game runtime or FPS inference.

## 3. Original-vs-checked M105 ResourceApi native cost with balanced order

**[Windows MSVC x64 + Linux GCC CI #49049356918 BOTH SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49049356918), tested SHA c15019e15a7998d1d764d6319352631d90f3d6d9.**

Source: experiments/ipc-3.0/direct-span/m102_m105_pair_cost.cpp. Raw 6-pair ABBA/BAAB samples:
- Windows artifact **16648339020**, named S3-M102-M105-ABBA-WIN64-RAW.
- Linux artifact **16647889903**, named S3-M102-M105-ABBA-LINUX-RAW.

This compares **M's actual original M105 ResourceApi implementation** against S3 opt-in checked M105 ResourceApi. Each platform executes six balanced ABBA/BAAB pairs; 12 samples per arm for steady 10,000 resolve+release operations and 1,500 full register→acquire→Pin release→retire churn operations per sample. Four concurrent threads ×2,000 verified Pins also PASS with no stuck references. Test includes a synthetic ref-counted object and synthetic registration identity callback, **not real DXVK QI/GetDevice**.

| Mode and native platform | Original M105 median ns/op | Checked S3 median ns/op | Checked overhead |
|---|---:|---:|---:|
| Windows MSVC x64 stable lookup + release | 79.455 | 160.475 | +102.0% |
| Linux GCC x64 stable lookup + release | 44.618 | 80.807 | +81.1% |
| Windows MSVC x64 churn total lifecycle | 232.034 | 330.801 | +42.6% |
| Linux GCC x64 churn total lifecycle | 167.134 | 200.004 | +19.7% |

For churn, the displayed total is the **sum of four independently computed per-phase medians**, not the median of a paired end-to-end transaction. Separate median operation costs, ns/op:

| Platform and route | Register | Acquire Pin | Release Pin | Retire |
|---|---:|---:|---:|---:|
| Windows original | 61.067 | 72.400 | 44.700 | 53.867 |
| Windows checked | 71.134 | 121.834 | 76.700 | 61.134 |
| Linux original | 39.135 | 55.076 | 33.439 | 39.484 |
| Linux checked | 45.253 | 66.665 | 44.349 | 43.737 |

**Interpretation:** The checked per-resource cookie map, device-key check and dynamic validity path impose real **local overhead**, particularly for stable repeated Pins; no unsupported speedup claim. Synthetic per-op wall-clock includes timing and OS noise; values are not disjoint thread CPU, real x86 CPU, production queue age, actual DXVK full-frame time, high-pressure P99 or FPS. Conversely the microbench excludes the original DXVK per-consume QI cost that true Host registration-time attestation might remove. Keep both paths available for controlled pixels/lifecycle plus total critical path A/B. The checked adapter's allocation-failure counter was also made thread-safe under its existing mutex (commit 451f140), confirmed by standard adapter regression CI.

## 4. Existing official DXVK 2.6.1 proof reused, not reproduced

- M-owned **verified S3 → real official DXVK261 V2 full-pixel CI #49043877834 SUCCESS**: https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49043877834 . Original log includes M105_REAL_VERIFIED_S3_DXVK261_UID_V2_FULL_PIXELS_PASS colored=5882 attestation=3 pin_balanced=1 uid_forgery_no_effect=1 host_opcode_body_scans=0, plus original UploadPool UID prefix and real raster match.
- S1 original-S3 lifetime **same real device Reset/generation-replacement official DXVK261 CI #49046611993 SUCCESS**: https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49046611993 . Logs: public and private, epoch3, new VB generation5, Pin 16/Release16, Reset refused live Pin, real pixels match. This does not automatically prove every checked variant Reset behavior.
- S1 private eliminated six public Set/Draw calls but failed standalone local 96-pair timing promotion; leave it OFF. M public V2 remains the correctness baseline.

## 5. Handoff and stop/continue decision

**M:** Owns actual production original Host Device Create/Destroy/Reset, original Client source UID and authenticated 64B control/reply ACK, original UploadPool/FIFO/credit/barrier/exit and real official261 V2 endpoint. S3's test does not replace the missing real game source hook. Before Typed publication, actual original Client and Host must agree on the identical *confirmed* ResourceToken, and the Host must still have a live COM resource with independently verified canonical DeviceKey. On missing/ambiguous ACK, freeze source ID until whole-device/session reset.

**S1:** Two paths, same source and same public V2 receiver, only switch original S3 Registry versus optional checked Registry. Keep necessary dynamic validity checks and independent GPU resource retention after synchronous CPU consume. Revalidate pixels, UID, error paths and Reset for each new combination.

**S4:** Costs above are component-only, not whole-chain conclusions. Add measured actual original game resource churn/Draw distribution, per-endpoint exclusive CPU, real displayed P99, and no-regression gates only after production Hook/ACK/device provenance.

**Decision:** S3 module and integration evidence **ready for M source integration**. Checked adapter validated for safety but **native cost negative**; DO NOT promote as speed optimization or use as M106 default. M continues original game integration independently. No game binaries, FPS claims, new user tests or stable releases.

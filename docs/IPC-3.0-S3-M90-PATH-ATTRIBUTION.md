# S3 P1 · M90 quiet field: route attribution without new game probes

Date: 2026-12-12. Plan 2.0, task [S3 #23](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/23).
Base: M90 research field candidate (not main), pinned official DXVK v2.6.1; do not install this S3 branch as a game package.

## Source-level finding

1. M78's experimental A, B, C profiles each set LDB_C63_BUFFER_UPLOAD_V5=1 in both real processes. Thus the feature is requested, but a C63 summary of batches=0 only counts *completed* C63 Host-owned buffered Upload-v5 submissions. The original C63 Host queue needs eligible VB/IB Unlock, accepted pointer/flags/size and backend receiver; failed/absent eligibility remains on compatibility processing. C63 cannot measure all Client locks, scalar uploads, texture binds, staging allocation, bound Draw-UP copies, or GPU fences.
2. M86 C Host did execute 3,554,235 successful Direct Draws, 9,099 Generic Scalar Draws and 0 Native Scalar Draws; C63 counted zero batches; one Reset, 0 duplicate UID. These are not contradictory (M88 report).
3. S3 official 2.6.1 V8 observes effective DISCARD mapping, staging requests/checks and real DXVK fence wait QPC. V9 *separately* observes bound VB/IB UploadPerDrawData logical CPU copy requests, including SWVP cases where both staging and effective DISCARD are zero. The true loaded Host collector is M84 and only emits a JSONL record at Reset/quiescent shutdown when explicitly enabled; regular M90 timed A/C/v5 modes intentionally disable it. Missing fields must be null, not zero.
4. S3 genuine DXVK native original D3D9 fixture uses D3DCREATE_MULTITHREADED plus either SOFTWARE_VERTEXPROCESSING or HARDWARE_VERTEXPROCESSING; the S1 MT cost comparison adds MULTITHREADED atop its SWVP fixture. **SWVP+MT flags are alignable, but their shader/texture/Draw inputs are not identical.** The actual M86/M90 Host Device BehaviorFlags are not recorded, so neither fixture is yet a valid same-input real-Host performance substitute. S3 will not claim matched-game CPU speedup from independent fixture times.
5. M84 fence_wait_ms is a cumulative nested CPU wait interval, not total Host time, queue submit cost, GPU completion, or per-frame P99; never sum it with overlapping Host API CPU intervals. Soft/explicit flush are original request counts, not observed GPU completions. SWVP UP requested bytes are logical allocation/copy requests, not IPC or Vulkan transfer bytes.

## Reusable S3 deliverable

Run the read-only reviewer on *one actual Host session per invocation*:

~~~sh
python scripts/s3_review_m90_paths.py --host-log Host.log --expected-profile C --expect-quiet --out s3-m90-paths.json
~~~

The reviewer accepts additional --host-log parts only for the same session, checks M75/M78/M85 identity, S3 module exact C62/M79 identity, quiescent Reset epochs, observer availability, UID/device receipts, C63 successful batches, byte partitions, and QPC conversion. It detects accidental old M74 per-Draw logs with --expect-quiet. It never assumes zero for missing telemetry and explicitly lists unmeasured Host CPU, GPU and presentation values. JSON is suitable for M/S4 to ingest directly after a user-supplied M90 session: no additional test steps or separate field installation.

The audit uses raw source-known textual markers (M75_ROUTE_SESSION, M78_PROFILE_SESSION, M85_NATIVE_RECEIVER_ROUTE_SESSION, M84_S3_DXVK261_HOST, C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY). Same-game timing profiles have M84 intentionally off, so the S3 cost fields should remain null. The evidence variant can independently confirm paths but should not be used for FPS comparison.

## P1 evidence matrix

| Actual question | Current source/evidence | What can be asserted | Still unknown |
|---|---|---|---|
| Native Direct occurred? | M75 and M85 (when enabled) | Native/Scalar counts, v3/v4/v5 post-execution subtypes | share of ALL original game D3D9 calls |
| Did C63 batch VB/IB Unlock? | M78 requested flag + C63 completed summary | successful C63 updates/batches/bytes only | scalar/fallback Unlocks and failure reasons |
| Did DXVK map/stage dynamic resources? | M84 V8 ON, at Reset/shutdown | original DISCARD descriptor bytes, staging counters and wait QPC | timings of individual Draws / root cause of global waits |
| Did SWVP Draw request CPU UP copy? | M84 V9 ON | logical bound VB/IB requested copy bytes | GPU transfer and individual frame source |
| Is receiver CPU work high? | S1 isolated local-cost fixtures | SWVP+MT flag can be matched in isolation | identical full input and real Host BehaviorFlags; preflight/apply CPU nested times |
| Does C/v5 improve flashlight P99? | S4 PresentMon with paired M90 timing | nothing yet | real presented P99, FPS, GPU bottleneck, queue age |

## Regression / release boundary

No changes to Client/Host, DXVK binary, wire ABI, observer flags, budgets, synchronization, staging policy, hot-path logging or M90 matched packaging. S3 test fixture is synthetic and the audit is offline. Do not extrapolate V8/V9 zero observations to all DXVK operations. Next decision is conditional on actual M90 A/C/v5 field data, not on another local counter optimization. M remains owner of any future full-game integration; S4 independently judges comparable presented frames.

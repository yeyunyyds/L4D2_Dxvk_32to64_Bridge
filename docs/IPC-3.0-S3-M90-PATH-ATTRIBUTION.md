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

## M95 follow-up: verified original M90 game-session evidence (2026-12-12)

Source: [M90 field issue #53](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/53), original run archives `5bc02b8e-5c84-4f88-a0ca-02ddab0f0a4a.zip` (C) and `cf32e3d5-340a-4afe-bd14-86947f485246.zip` (C+Shader-v5). These are **two separate real-game sessions** (not synthetic CI); the present table is a verified-issue evidence transcription, **not a fresh rerun of the uploaded archives**. All original numbers remain approximate where reported by the player.

| Evidence | C / Texture-v4, shader-v5 OFF | C + Shader-v5 ON |
|---|---|---|
| Shared build | `ldb-pscs-c53-host+1f5d9b3893edf05b` | same |
| Host PID | 25912 | 19044 |
| Client PID | 24888 | 26528 |
| Approx FPS empty / horde no light / horde light | 177 / 46 / 33 | 201 / 51 / 37 |
| Host uptime | ~341s | ~337–338s |
| Actual M75 Direct | 28,590,632 | 20,198,034 |
| Actual M75 GenericScalar | 108,559 | 7,514 |
| Actual M75 NativeScalar | 0 | 0 |
| M75 duplicate UID / Reset | 0 / 1 | 0 / 1 |
| M80-v5 batch / constant-record / direct-draw | NOT APPLICABLE (shader-v5 OFF) | 10,162,305 / 25,347,883 / 11,194,597 |
| C63 completed Host-owned VB/IB Upload-v5 batches | 0 | 0 |
| Original M74 synchronous per-Draw log entries | 0 | 0 |
| M84 true DXVK261 staging/UP/fence telemetry | OFF, null | OFF, null |
| M85 executed subtype audit | OFF, null | OFF, null |
| True presented-frame P99, >50ms/min | null | null |
| Original Host CPU nested preflight/apply, GPU submit/completion, queue age | null | null |

### M95 evidence-bound causal conclusion

1. Confirmed **actual game reachability**: both game sessions executed millions of Native Direct Draws, not merely feature flags. However M75 Direct is **not itself a v4/v5 subtype receipt** while M85 is OFF. v5 receipt exists separately in C+Shader-v5's M80 summary, but counting M80 direct-draws against M75 direct-draws does not establish all-resource or every-frame coverage.
2. Confirmed **major previous instrumentation confounder removed**: old M86 C generated 1,115,489 synchronous per-Draw Host lines (~89 MB over 183s); both quiet M90 game logs have zero. The player's older approximate M86 C 100/10/5 and newer M90 C 177/46/33 are consistent with major avoidable overhead, **not a controlled same-scene speedup claim**.
3. C and C+Shader-v5 do not constitute a paired one-variable controlled comparison: scene, user camera, command mix and even Direct Draw count differ substantially, with different PID/session and active shader path. In particular, C+v5 has **8,392,598 fewer** M75 Direct Draws than C. The apparent 33→37 flashlight FPS difference cannot be assigned to Shader-v5, DXVK staging, Host per-Draw CPU, or GPU.
4. **C63 batches=0 in both** means only that successfully completed C63 Host-owned Upload-v5 batching was unobserved. No measured rate of scalar resource Lock/Unlock, SWVP UploadPerDrawData, DXVK staging/fence, or Vulkan submit follows. The independent S3 V9 2.6.1 SWVP original-D3D9 positive control already proves bound Draw UP copies may occur with zero effective DISCARD and staging.
5. Existing M90 user game logs have **no authoritative true Host CreateDevice BehaviorFlags**, no enabled S3 V8/V9 counters, no nested CPU-cost breakdown, no direct hardware queue/gpu completion or presented-frame P99. These values remain **null**. The prior S1/S3 flags align only for independent fixtures with different input; no same-load causal speedup proof exists.
6. Compatibility and stability are separate from FPS: both runs have nonfatal 1×1 DXT1 CreateTexture failures. C game teardown reported an unrelated-yet-unassigned execute AV after Host shutdown; C+v5 provided no such AV. No S3 optimization is justified from this asymmetry.

**Decision:** M95 downstream optimization **HOLD / evidence insufficient**. Do **not** modify memory throttle, fences, staging allocator, Host hot-path logging or C63 extent, and do not schedule a separate S3 game test. M may reuse exactly these two archived sessions and the existing read-only `scripts/s3_review_m90_paths.py` on original Host logs for normalized JSON receipts. S4 owns paired real displayed-frame metrics; only after the same-source M92/M97 controlled comparison shows real downstream CPU or wait cost and matching Device flags should S3 prototype one isolated low-risk variable. This M95 evidence amendment introduces no runtime instrumentation and is independent of the frozen M90 candidate.

## M95 machine-readable A/B eligibility gate (2026-12-12)

An optional **offline-only** downstream S3 gate was added at `scripts/s3_m95_pair_gate.py`; no binary, field package, Host/Client or DXVK instrumentation changed. Feed **two individual** `scripts/s3_review_m90_paths.py` JSON receipts (`--report-a`, `--report-b`) and **two independent S4/M-issued** JSON manifests (`--manifest-a`, `--manifest-b`). Each manifest must bind `host_session_id` and `host_pid` to the corresponding original Host receipt, and explicitly supply `build_id`, `dxvk_sha256`, `scene_fingerprint`, `graphics_fingerprint`, actual `device_behavior_flags`, `observer_config`, `frame_provenance="presented-physical"`, `presented_p99_ms`, `long_frames_per_min`, and `sample_count`. All shared environment/workload fields must match. The tool rejects unmeasured values, stale per-Draw M74 text, unknown Host routes, reused same Host sessions, and unphysical Present-only estimates. It computes numerical differences **only for eligible pairs**; even then `causal_speedup_established=false` because statistical ABBA/A/A, loss/observer calibration and S4 independent review are still necessary. Rejected pairs exit nonzero and leave differences JSON `null`. This is **a conservative eligibility filter, not an automatic performance adjudicator**.

The archived real M90 C and C+Shader-v5 issue receipts have **no authoritative real-game BehaviorFlags, exact matched scene/workload signature or physically displayed frame P99**, therefore **both are ineligible for numeric causal A/B comparison now**. Do not invent this provenance or populate it from synthetic S1/S3 flags. Do not rerun the user just for S3. M/S4 can attach already planned M92/M97 evidence later if collected during the unified test.

New isolated regressions: `tests/ipc-3.0/test_s3_m95_pair_gate.py` (10 adversarial cases), CI `.github/workflows/ipc-3-s3-m95-pair-gate.yml` for Linux and Windows. No impact on M90 frozen game CI.

# S4 M105 Mode0/Mode1/Mode2 three-end source counter admission

Central dispatch: #29 2026-12-14 18:41 PT (after the actual Mode0 2026-12-14 game recovery). This is **S4 independent measurement preparation** on M's current #147 baseline; it is NOT a runtime modification, new ZIP, or user-test request.

Run:

`python scripts/s4_m105_mode012_counter_gate.py --input mode012-evidence.json --out mode012-review.json`

Input `schema=ldb.s4.m105.mode012-counters.v1`, with `runs` array. Each run has `run_id`, `mode` (0/1/2), `session_guid`, `source_commit`, real Client32/Host64/DXVK261 PE SHA256, three original log SHA256, `dxvk_version=2.6.1`, `client_bits=32`, `host_bits=64`, `source_path_observed` boolean, `counter_sampling_overhead_calibrated` boolean, and `snapshot_kind=terminal|inflight`. Across modes source and binary SHA must match the same packaged candidate.

Each run declares nonnegative `counters`: `client_draw_total`, `client_eligible`, `client_fast_sent`, `client_legacy_sent`, `client_fallback`, `host_fast_received`, `host_fast_delivered`, `dxvk_fast_consumed`, `dxvk_fast_executed`. `fallback_reasons` has exact keys `unsupported_state`, `resource_invalid`, `sync_boundary`, `capacity`, `capability_mismatch`, `other`; its sum must equal client fallback. The admitted partition is client total = fast sent + legacy sent, fast <= eligible <= total, fallback <= eligible-fast. Physical path counts are conservative: executed <= consumed <= Host delivered <= Host received <= Client fast sent; terminal snapshots cannot hide pending fast entries. Mode0 requires all fast hits zero; Mode1 at most one fast sent; Mode2 requires >1 executed for reported continuous hits.

**Provenance boundary:** this gate evaluates *source-declared* counter consistency. It does not fetch actual game logs, independently hash the binaries, verify three-end event emission, display continuity, pixels, CPU cost or frame P99; even a coherent summary is explicitly `COUNTER_CONSISTENT_SELF_REPORTED` and `new_draw_path_native_execution_proven=false`. It never generates FPS or claims a game result. A positive Mode1/Mode2 counters-only result is **not** enough to ask the user to switch game modes.

M/S1/S2/S3 should emit low-frequency bounded snapshots without per-Draw sync/logging and attach an original same-session manifest and original raw logs. S4 will next bind counters to those raw logs and independently displayed samples; earlier S4 PresentMon importer and ABBA/BAAB logic can be reused when M has a matched user-approved unified candidate. Mode0 (true old Draw) is an internal same-ZIP control, not a copy of stable v1.3.8. A comparison of Mode0 vs Mode2 is only eligible after Mode2 actual correctness, two cold starts, equal capture windows and calibrated instrumentation. No Mode1/2 game request before central approval.

IPC1 #108 independently confirmed default 96MiB original late-reader liveness no-go; retain archive and do not reuse its read path as a new performance success. Stable v1.3.8, M100 and release status untouched.

## M #150 post-Reset authenticated rearm gate

The real M source now confirms that original Reset/ResetEx revokes the old V2 session; merely setting `client.m105OriginalDrawMode=2` does **not** reissue the original CreateDevice-only `0xfffd` Offer or provision a new Host S3/COM Owner. From the actual #147 Mode0 game trial the user observed true Reset and subsequent menu/map frames, **not** post-Reset Mode2 coverage.

Every counter row now explicitly declares `draw_phase` (`no_reset`, `before_reset`, `after_reset`), `reset_boundary_observed` and three **boolean source-scope claims**: `new_original_offer_verified`, `new_host_owner_epoch_verified`, `postreset_client_ready_verified`. For a complete captured session that includes Reset, split it into before/after counter windows; do not concatenate both sides into one falsely recovered Mode2 run. If any fast Draw is claimed after Reset, **all three new-epoch witnesses are mandatory**. One stale Offer/ACK, Host old Owner or Client local Ready alone is insufficient. The current M #150 only adds a one-shot pre-Ready local diagnostic with `new_original_offer_verified=0`, so post-Reset fast Draw must be zero until M delivers genuine reauthentication. True positive booleans are still unauthenticated assertions until original same-session logs and actual binary hashes independently join. No new user test is requested.

This is independent S4 scope: M owns the actual production second Offer/rearm; S1 proves actual DXVK261 receiver route and postreset Host Present; S2 captures client routing without per-Draw instrumentation; S3 verifies old epoch retirement and no stale resource; S4 rejects misattributed progress and later compares genuine displayed-frame A/B.

## Optional byte-level original evidence join (new)

The `--raw-dir` option independently recomputes SHA256 of the actual six files for **each** run: `RUN_ID/client.log`, `host.log`, `dxvk.log`, `client32.dll`, `host64.exe`, `dxvk-d3d9.dll`. Nonexistent, empty, symlinked, path-traversal, or mismatched bytes fail closed. This identifies captured bytes against the declared source manifest; it does **not** independently prove real game execution, native emitter origin, a linked three-end UID, or display changes. Without this option the review explicitly reports `raw_native_log_hashes_independently_verified=false`. With it, the field means only that raw log/PE byte digests match, not that logs are unforgeable. Exact file names are staging-side S4 labels, not an instruction to rename production installed DLLs.

Example:

`python scripts/s4_m105_mode012_counter_gate.py --input mode012-evidence.json --raw-dir AUTHENTIC_CAPTURE_ROOT --out mode012-review.json`

Separate Reset epochs must be represented by distinct run IDs even when they share a process session GUID. For separate mode cold starts, each run has a distinct GUID but uses the same package PE hashes; the physical A/B/P99 gate remains downstream of on-screen continuity verification. Do not invent a per-Draw trace or construct evidence for a mode with no run.

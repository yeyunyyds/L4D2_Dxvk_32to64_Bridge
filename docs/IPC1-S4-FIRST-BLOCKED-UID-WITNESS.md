# S4 original IPC1 first-blocked UID native witness contract

This independent **diagnostic-only** adapter captures the next P0 evidence boundary. It does not patch the seven upstream NVIDIA IPC1 transport files, alter the player package, or claim a completed 96MiB late-reader trial.

## Why

Original linked x86 Client32 + x64 Host64 96MiB UNPACED 27x8MiB with 1500ms delayed Host hit an **external 105s watchdog**. This is bounded nonprogress, not demonstrated exhaustion of the source's 300 x 1000ms retry budget, old Blob corruption in that run, or proven permanent deadlock. Existing S4 source-locked evidence remains the authority for the actual original artifacts.

## Minimal native source witnesses to add **only in a separately attributed S2/M diagnostic run**

Emit one JSON object per real event, never inferred or back-filled. Each line needs the schema `ldb.s4.ipc1.first-blocked-witness.v1`, exact shared `session_guid`, `role` (`client32` or `host64`), true PID, original numeric `uid`, native **per-process** `mono_ns`, original data-ring `data_pos`, and one event:

- Client: `CLIENT_DATA_WRITTEN`, `CLIENT_HEADER_PUBLISHED`, `CLIENT_CREDIT_RECEIVED`
- Host: `HOST_HEADER_OBSERVED`, `HOST_DATA_CONSUMED`, `HOST_CREDIT_RELEASED`
- Optional external source observation: `EXTERNAL_WATCHDOG` (on Client evidence).

Preserve the actual logs and exact source commit, paired executable SHA256, outer watchdog receipt and test-only Host change manifest. Collection should be bounded and selective for the **first** blocked UID; no per-Draw logging in production or benchmark runs.

`python scripts/s4_ipc1_first_blocked_witness.py --jsonl original-native-witness.jsonl --out S4-first-blocked-review.json`

The classifier refuses mixed sessions, changed role PID, multiple UIDs, duplicate events, missing predecessors, nonmonotonic *per-PID* clocks, cross-event cursor disagreement or malformed fields. It reports the **last positively witnessed stage**, never labels the *next missing stage* as the failed component. Cross-process clock offsets are unknown; comparing raw `mono_ns` from different PIDs as causal latency is not permitted. Even a complete witness is **not** evidence of displayed frames, game recovery, FPS/P99, retry exhaustion or deadlock.

## Next S2/M handoff

Use existing actual S2 native 96MiB late-reader source pair and append a **single scoped** first-blocked UID diagnostic. If this cannot be made without perturbing the timing, preserve the previous P0 and mark timing causality unknown. Provide original raw JSONL, logs, PE hashes and receipt to S4. Existing frozen M90/M99 and released v1.3.8 remain untouched. S4 will SHA-bind these new witnesses to the actual paired run before accepting them as native proof. This adapter by itself validates only document structure and deterministic event admissions.

## Event-set completeness versus source attestation (S4 hard gate)

`required_event_set_complete=true` means only that all six named event records were present with no detected local ordering fault. A later event's presence cannot prove that its prior process action really happened: the cross-process clocks have no calibrated common origin, and a JSONL file can be synthetic or partially exported. The classifier **always** reports `native_binary_log_sha_attested=false` and `transport_recovery_proven=false` until an independent actual-artifact join exists. A complete event set accompanied by an external watchdog is `BOUNDED_WATCHDOG_EVENT_SET_COMPLETE_NOT_RECOVERY`, never success. Even a complete event set without a watchdog is `EVENT_SET_COMPLETE_NOT_TRANSPORT_PROOF`. Any player/benchmark promotion must rely on separate real Windows matched PE, raw logs, source and game evidence; these witness statuses are not promotion gates.

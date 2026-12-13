# S4 M105 original CreateDevice / Present / Reset / teardown gate

2026-12-13 · latest central M105-first dispatch. Source of obligations:
- Central #29 CreateDevice + first-frame scheduling;
- M #76 original PSCS release and continuous-block fixture #49058412685 SUCCESS;
- S2 #81 ClientActivationGate #49062258784 SUCCESS (simulated Host ACK; not game);
- S3 #67 callback reentry/pendingDrops/activeOperations #49061898036 SUCCESS (synthetic blocked COM callbacks; not game).

## What this independent module does

`python scripts/s4_m105_session_lifecycle_gate.py --input M-ORIGINAL-SESSION-EVENTS.json --out S4-SESSION-LIFECYCLE-REVIEW.json`

Read-only source event schema `ldb.s4.m105.original-session-v1`:
- top-level `source_kind` distinguishes fixture vs original_game_trace (both unverified until raw evidence independently attested), `sources` provides client_pe/host_pe/dxvk_loaded_module/source_commit_digest SHA256;
- `events[]` monotonically ordered `seq=0..N-1`, typed `event`;
- fixed activation order: host_device, host_module (same HMODULE and Host Device vtable), negotiation (capability/session/stream+epoch), fifo_barrier (old queue drained), host_s3_install (real registered device), source_cursor (original next UID and ordinal under lock + epoch), authenticated_reply (old Host Reply UID+epoch and Host token confirmed), **client_arm only last** under original writer mutex after full ACK;
- `original_command` after arm: first UID equals source cursor and first ordinal equals NEXT original ordinal; thereafter UID increases strictly but may gap. Present boundary must reset ordinal **to zero** while UID keeps increasing; within frame ordinal increases. MUP1 Public V2 requires independent original UID verification/one DXVK decode/no Host replay and distinct positive lease; original Native fallback requires before-publication evidence and absolutely no uncertain scalar replay;
- `original_pool_ack`: original published lease is completed/credit returned exactly once; duplicate or unknown lease rejected;
- `begin_stop`: original Client fenced before source teardown;
- `teardown`: upload loans AND original reply loans drained, old Ledger retired and Reply lane archived, Pin drained, S3 pendingDrops drained and wrapper callback activeOperations drained, true old S3 Reset returned Ok, Host Endpoint detached and Client disarmed;
- `fault`: must poison old session and prohibit scalar replay, does **not** permit successful report.

**Crucial:** Pin=0 + LiveSlots=0 is NOT sufficient to detach if pending COM drops or registry callbacks still execute. Original Source command ordinal is **not** globally monotonic because Present() resets the counter. This S4 gate explicitly prevents both mistakes.

The report always says `actual_game_session_independently_attested=false`, `runtime_frames_verified=false`, `m106_approved=false`. Passed source event sequence is not proof of actual Client/Host code or game capture. Evidence must be matched against real M-owned loaded PE/module SHA, original source logs, S1 real official261 pixel tests and displayed PresentMon. No additional S4 game package.

## Verification

`python -m unittest discover -s tests -p test_s4_m105_session_lifecycle_gate.py -v`

Dedicated Windows/Ubuntu CI `ipc-3-s4-m105-session-lifecycle.yml`. The test fixture is synthetic but includes first UID/counter, UID gaps, Present reset and old Pin/Reply/COM drain. No M90/M99/stable/M100 or production Host code is changed.

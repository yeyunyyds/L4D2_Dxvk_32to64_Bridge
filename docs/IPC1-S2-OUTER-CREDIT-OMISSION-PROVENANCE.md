# IPC1 S2 — missing original Host reader-credit closure and reclassification

## Observed source defect, not a proven runtime fix (2026-12-14)

NVIDIA pre-PR6 pinned source: `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`, Host `bridge/src/server/main.cpp` Git blob `86434ece9002c1e05dea9af65efa97568dc450b9`.

The historical S2 adapter (including tested default-unpaced delayed #49270501108) preserves the seven original transport files, but the LDB overlay deletes the original Host-side post-command block immediately before `DeviceBridge::end_read_data()`. The original block publishes `serverDataPos`, checks `clientDataExpectedPos` and `serverResetPosRequired`, then releases the original reader semaphore when its conditions are satisfied. This is essential application-side transport integration, not an optional diagnostic.

The original writer `syncDataQueue` waits on the corresponding semaphore. Restoring only the seven files while omitting this Host block makes historical delayed-reader results insufficient to characterize the complete original NVIDIA implementation. The earlier 105-second native timeout remains real evidence for the historical **incomplete outer adaptation**, not proof of permanent deadlock or native retry exhaustion in complete original IPC1. Previously verified healthy byte/UID observations remain historical observations; do not silently relabel the prior binaries as complete source closure.

Commit `d8f7de0a5ced764d24111277248bb596f850256b` restores the exact original block from the pinned Git tree in the outer stage adapter, validates unique original declaration and destination, and records its source SHA256. All seven pinned original IPC file hashes still have to pass. No new credit algorithm, retry policy, semaphore operation, or production fix is introduced.

## New evidence design

Main S2 workflow [#49399438839](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49399438839), tested code SHA `9f95a883da1a0990d5e8468903bc0cdf7c14b90b`, was **in progress when this document was written**. No native recovery verdict yet.

- Genuine restored-source original default 96MiB DLL/EXE, 27 x 8MiB, no intermediate ACK fences; separate healthy and same 1500ms late Host trials.
- The real delayed trial has 380s external watchdog, longer than nominal 300s native credit retry budget. If a watchdog still fires, report it separately. Native retry exhaustion requires the actual original Client log. If any bytes/UID/ACK mismatch, no positive gate.
- Test-only Host observes original UID, Header dataOffset, read position, published server position, expected reader position, reset flag and shared Windows GetTickCount64 before/after the verbatim original credit block. It does not modify the block.
- Native fixture logs per-Unlock entry/return with common tick. Python stores raw stdout, stderr, progress timeline and fresh same-session GUID Client/Host log hashes. OS Host process identity and exit status are sampled using the actual fresh session PID; missing process handle is explicitly unknown.
- Only if the primary delayed case fails, separately recompile the x86 **diagnostic-only** outer Unlock observer. This adds actual Client command UID, before/after blob and destructor-return markers and the writer positions/credit flags. It never changes the original seven files or claims successful Host header publication based on destructor return alone. Restore original DLL SHA; record both diagnostic and original binary identities. Diagnostic success cannot hide an original baseline failure.
- Independent S2 focused A/B uses historical omitted-credit arm A and verbatim restored-credit arm B, with the same source defaults, 1500ms delay and actual DLL/EXE. It must keep both arms distinct and match the shared Host PRE/POST trace format.

## Admission

Source restoration is an adapter correctness repair, not a fix for the source-exact NVIDIA circular-wait/no-reader fail-open hazard proven independently in S3 minimal native tests. A runtime success after restoration would resolve this migration-specific blocker only. Full byte parity, reply/failure behavior, minimum actual rendering and independent S4 admission are still required. No player, performance, stable v1.3.8 or M105 changes.

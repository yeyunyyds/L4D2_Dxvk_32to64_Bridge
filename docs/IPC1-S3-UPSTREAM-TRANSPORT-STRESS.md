# IPC1 upstream-only S3: Lock/Unlock + dual circular-queue pressure oracle

**Owner:** S3, assists S2's separate `experimental/v1.3.8-ipc1` build; [central issue #108](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/108). **NOT** an alternative IPC implementation. This source branch has no changes to NVIDIA's seven original IPC files, original x86 source, x64 Host source, M105, M100 or v1.3.8 stable. Do not import PR #6 or later patches. Upstream `NVIDIAGameWorks/dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`, original LDB v1.3.8 `939bf4f102d5339fca0360f2f55a7267a64e2091`.

## What is delivered

- `scripts/ipc1_s3_vectors.py`: emits deterministic JSONL vectors for 11 IPC1 stress cases with per-command UID, original command category, actual upload byte count, offset, pitch, pool, resource identity, epoch and independently reproducible SHA-256 payload. It also verifies **all seven actual upstream Git blobs** in the final S2 source checkout with `source-lock --root <prepared-original-util>` and rejects an altered/missing file.
- `scripts/ipc1_s3_vectors.py verify`: checks S2's **real** client32/host64 two-process trace. Requires exact separate native PIDs, exact pinned upstream revision and source-blob attestation from the final compiled source tree; every actual `submitted -> received -> replied -> acknowledged` UID/resource/epoch/byte digest exactly once and ordered. It rejects missing/extra commands, stale epoch, early ACK, duplicate Return, corruption and lost commands. Command/data rings have **separate cursor-wrap requirements** from actual original queue observations. Full-queue cases require observed backpressure and resume. Scene change requires Host acknowledgement of *all* old references released **between** old and new epoch; normal positive cases require both native roles exit 0.
- `scripts/ipc1_s3_watchdog.py`: runs S2's native x86+Host64 launcher as a child process group; strict wall clock, kills all process descendants on timeout (Windows `taskkill /T /F`, Linux `killpg`), writes explicit JSON proof. **`EXPECTED_TIMEOUT_NEGATIVE_NOT_BENCHMARK_SUCCESS` is a negative test, never an IPC correctness or FPS success**. Unexpected timeout exits status 124. Nonzero native exit always fails, even if a previous ACK was green.
- `tests/test_ipc1_s3_vectors.py` and `tests/test_ipc1_s3_watchdog.py`: deliberately **synthetic trace fixtures for the validator only** (not NVIDIA IPC tests), plus real OS-level watchdog termination checks. Win+Linux CI reports **ORACLE ONLY**, not native original dual-arch execution.

## S3 test cases

| Vector | Necessary original S2→Host64 observation |
|---|---|
| `vb_lock_unlock_partial` | VB Lock/Unlock with odd lengths, unaligned offsets, checksum before/after unlock and exact resource UID. |
| `ib_lock_unlock_unaligned` | IB partial 2-/6-/14-/30-/62-/126-/510-byte cases; unique UID and echoed data. |
| `texture_pitch_row_upload` | Texture LockRect/UnlockRect, 16/256/512/1024-byte row pitch, 1/4/5/8/9 rows; separately check default vs managed pool, row padding bytes and HRESULT. |
| `alternating_tiny_and_large` | Interleave 1/2/3-byte blobs with 4 KiB/8 KiB/16 KiB; independently verify cmd UID and data bytes, at least one data wrap. |
| `command_queue_wrap_only` | Small 8-slot original atomic command queue; >50 ordered sends (usable SPSC capacity **7**, not 8); wraps command head while data channel remains much larger. |
| `data_queue_wrap_only` | 256-word data channel and 64-slot command ring; 34 mixed data pushes; data cursor wrap independent of command. |
| `command_and_data_wrap_independent` | Small command+data rings; repeated wrap independently proves each original cursor, rather than one combined counter. |
| `command_queue_full_reader_stalled` | Fill command SPSC ring; hold consumer only in test harness, observe producer blocked until consumer really moves; then all UID replies arrive once. |
| `data_queue_overwrite_reader_stalled` | Tiny data backing; hold reader only in test harness, confirm original `syncDataQueue` overwrite wait and eventual release; no writer overwrite of still-live read position. |
| `scene_change_release_then_recreate` | Old `epoch=1` VB/IB/texture references fully retired before `epoch=2` transmits; old commands must not alias new COM objects. |
| `nonconsumer_full_queue_watchdog_negative` | No consumer: actual bounded timeout / external kill must be **explicitly recorded**, counted as a negative sample and never as correct rendering. |

All upload bytes use `sha256(sha256("IPC1-S3:<uid>:<kind>") + uint64_le(blockIndex))` concatenated and truncated to the requested count. S2 can generate the exact bytes from the manifest in **both** processes independently. For original D3D9 resource callsites, preserve the actual Lock/Unlock (including NULL and zero-area lock where legal) and report the real HRESULT; a test that merely copies the bytes outside the original transport is NOT accepted.

### Why this set is anchored to the actual NVIDIA code

1. Original `util_atomiccircularqueue.h` (Git blob `4be48dac...`) implements one-producer/one-consumer with the **one-empty-slot** rule; a command ring of 8 holds at most 7 pending headers. Its `push()` timeout comes from `GlobalOptions::getCommandTimeout()`; **zero means infinite**. Therefore an independent wall-clock watchdog is mandatory; do not assume the original IPC will return from a full push. Do not turn its `try_peek()` (which always returns Success) into an emptiness proof.
2. Original `util_circularbuffer.h` (Git blob `79310b6c...`) uses 32-bit word units and `ensure_space()`: exact boundary `m_pos + aligned_words >= total_words` jumps to zero, and a single oversize blob can hit `Logger::errLogMessageBoxAndExit`. Keep this original behavior; oversize negative cases must run isolated and never be conflated with successful normal upload. Its data position is **not** the atomic command ring cursor.
3. Original `util_bridgecommand.cpp` (Git blob `a3bed63a...`) uses `syncDataQueue()`, `serverDataPos`, `clientDataExpectedPos`, `serverResetPosRequired`, `s_curBatchStartPos` and `dataSemaphore` to avoid overwriting unread data. The data full/overwrite case must test **this** original path, not a replacement UploadPool/C19 Native fast path. S3 does not rewrite its error/timeout behavior.
4. Source lock exact seven SHA values match [central upstream baseline](IPC1-UPSTREAM-EXPERIMENT.md). If S2's final compiled bridge util files differ, classify **SOURCE_DRIFT / NOT_ORIGINAL_IPC1**, not a performance score.

## S2 external adapter / native test contract

1. Generate: `py -3 scripts/ipc1_s3_vectors.py generate --out work/ipc1-s3-vectors.jsonl`. Each JSONL row is one isolated case; split without changing fields/bytes.
2. After **all prepare_bridge/overlay scripts have run**, invoke `py -3 scripts/ipc1_s3_vectors.py source-lock --root .deps/dxvk-remix/bridge/src/util` (or S2's exact final compiled util root). S4 should recheck Git blob hashes independently, and S2 must log exact native `.exe/.dll` SHA-256.
3. Replay each vector using the genuine original `IpcChannel` command and `DataQueue` in the actual Windows x86 Client32 and x64 Host64, including real `IDirect3DVertexBuffer9::Lock/Unlock`, IB/Texture Rect, UID replies, Exit and optional OS primitives. **Record observed events** as JSONL: `{"run":"vb_lock_unlock_partial","event":"begin","role":"client32","pid":<actual>,"source_revision":"9aa74...","source_sha_match":true}`; one event each `submitted, received, replied, acknowledged` with every transfer field; `cursor` event with `queue:"command"/"data"`, `cmd_pos` / `data_pos` read from the respective original cursors; `blocked/unblocked` after REAL queue pressure, `resource_release` between epoch 1 and 2, `complete` for each native process with actual exit_code. Do not manufacture trace results from this vector generator.
4. Verify one case: `py -3 scripts/ipc1_s3_vectors.py verify --case work/single-case.jsonl --trace work/actual-two-process-observed.jsonl`. Reports `IPC1_S3_TRACE_REPLAY_CORRECT_NOT_DISPLAY_OR_FPS_PROOF`, or exits 2 with a precise fail-closed reason.
5. Run native launcher via `py -3 scripts/ipc1_s3_watchdog.py --timeout-seconds 12 --report work/watchdog.json -- py -3 scripts/S2_REAL_LAUNCHER.py ...`; for the deliberately stalled *negative* variant add `--expected-timeout` **before** `--`. The negative wall clock is not throughput; release semaphores and clean all mappings before next case. No one should run an unbounded full queue or fullscreen fatal UI error in a shared game process.

### Explicit blockers / honest success levels

The S3 CI builds and executes ONLY the oracle, test vectors and OS watchdog. **It does not compile upstream NVIDIA Client32/Host64, prove COM creation, or prove a valid game's moving pixels.** S2 owns the actual original IPC1 two-process source preparation, compile and replay. S4 owns independent same-input A/B review and the final performance attribution (Native/C19/R3/R4 confounds). M remains on the separate M105 P0 frozen-screen task and should not import this branch. No user game test is needed in this stage.

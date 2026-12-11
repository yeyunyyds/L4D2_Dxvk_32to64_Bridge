# Candidate 38 — source-backed mixed submission and reply gate

**Status:** Experimental contracts only, **no runtime integration**. All changes are scoped to the PSCS experiment branch. Stable main, fallback, shipping configuration, existing Client/Host overlays, DXVK, IPC format and game binaries are unchanged. No FPS gain is claimed.

## Source-backed result

The production native build overlay has precisely eight `DeviceBridge::submitNativeScalar` call sites. Its submit entry acquires the same `s_pWriterChannel->m_mutex` and `pbCmdInProgress` owner gate as normal Bridge command publication, reads `s_cmdUID` under that lock and increments `s_cmdUID` **even when the send fails**. It checks a pre-existing pending-flush deadline before native submission. The corresponding native Host dispatcher still calls `SEND_OPTIONAL_SERVER_RESPONSE(hr,h.uid)`.

Consequences:

1. Real transport UID continuity is an *emitted-command expectation under success*, not a guarantee when a submission fails. Do not assume the C37 synthetic contiguous-UID contract directly matches the existing production counter on fault paths.
2. Optional Host HRESULT replies make global suppression unsafe when a caller has any per-command response obligation, even if its render-state numeric value would later be overwritten. Query/GetData and StateBlock semantics also constrain barriers.
3. Generic, native and upload paths cannot have independent UID ownership or independently deferred buffers. The existing shared Client writer lock/command owner is the ordering authority. C37's publisher remains an **abstract pre-UID contract**, not that authority.
4. If a future source edit changes these seams, the C38 static checker now fails closed instead of silently treating an older analysis as current.

## Changes

- `scripts/check_c38_submission.py`: validates exact native production entry and call-site count, lock/owner/UID lifecycle order, pending-flush guard, command recording and Host optional reply. Verifies no C36/C37 compactor has been spliced into production.
- `tests/test_c38_submission.py`: positive minimal-contract fixture plus mutations that remove lock, UID progression, optional reply, or native caller, and one that alters the UID assignment or introduces production compaction.
- `tests/ipc-3.0/draw_state_compactor.cpp`: mixed logical native/generic/upload/query/StateBlock/Present/Reset ordering, synthetic reply UID mapping, and all-responses-enabled admission denial.
- Existing Windows/Linux C36 portable CI now runs both C38 gates; no separate workflow or runtime binary.

Local pre-submit check: isolated source-audit mutation tests passed (2 tests). The self-contained C38 mixed-lane fixture passed a local C++17 compilation, but the canonical repository C++ regression is the CI run against the real C37 header and must be checked separately.

## What C38 does not prove

The source checker is a text-based regression fence, **not** a compiler/semantic proof of all generic, uploader and reply paths; the C++ fixture is synthetic, not a real game trace. It does not establish how many game `SetRenderState` writes are redundant, and it does not emulate full per-call COM HRESULT semantics, arbitrary device loss, or all StateBlock transitions.

## C39 gate

Do **not** enable draw-state suppression yet. A justified next step is a default-off, non-suppressing Client-side admission/overwritten-state **dry run**, using the same current writer gate, reset boundaries, device identity and StateBlock detection. Never reserve new command UIDs for dry-run samples. First show how the code would deal with local D3D9 validation and per-command optional replies; otherwise deny admission. If no meaningful eligible volume exists, stop rather than integrating a complex queue.

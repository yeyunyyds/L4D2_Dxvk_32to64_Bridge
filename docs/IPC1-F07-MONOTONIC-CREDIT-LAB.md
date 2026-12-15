# IPC1 F07 — monotonic-credit preflight laboratory

**Branch:** research/ipc1-f07-monotonic-credit-lab, forked from terminal-green F06 source convergence at 55e292b6.

**Status:** standalone executable design model only. **Not a production transport patch**. The seven original NVIDIA transport files, original Host credit, stable, M105, and S2 pristine #109 are untouched. No player build, game verification, or FPS claim.

## Source-exact motivating failure

At default 96 MiB, a delayed x64 Host test observed Client UID30 waiting about 301937 ms before its Header was published. Host had consumed UID29, yet the original credit gate still had serverResetPosRequired=1. Clearing the original wrap flag required a later genuine data read; the next command Header was not yet publishable. The original source exhausted its retry budget and continued. This is a liveness rejection, even though the independently audited CPU bytes happened to match afterward.

Ignoring the reset flag or shortening a timeout is not a safe solution: physical offsets alias after wrap, and forged or premature credit could overwrite unread data.

## Proposed new protocol — NOT wire-compatible

1. Single writer / single reader per channel, unique nonzero **session generation**, fresh shared mapping on restart.
2. Every reservation, publication, and consumed credit has a **64-bit absolute word position** (not an ambiguous modulo offset). New Header would carry generation, sequence, begin, end, and payload words.
3. **Preflight the entire next Command** before any of its bytes or Header are emitted: all scalar fields, size prefixes, aligned variable-size blobs, and padding. A command exceeding capacity minus one word must reject before writing, never partially queue and wait for its own unpublished Header.
4. Writer may advertise a fully prepared payload immediately before releasing its real Command Header. Failure of that Header publication must poison the session; an advertised reservation may not be silently recycled. The C++ prototype has a publication witness but **does not implement** the real Header FIFO.
5. Reader credits only after consuming an actually published Header and after all underlying data lifetime ends; a deferred DXVK/GPU source pointer cannot receive early credit.
6. Reject decreasing, future, wrong-session and malformed credits. Atomic release/acquire ordering and generation checks are mandatory.
7. With unread payload, leave a spare word and bound the absolute outstanding interval. **When consumed equals the previous publication end**, unused end-of-ring padding may be skipped without waiting: no prior data remains to credit. This exception is needed to prevent a new pre-header deadlock caused by counting an unused wrap gap as live data.

**Important empty-ring negative:** For ring capacity 4, send/consume one word, then reserve a three-word packet. The packet physically fits after the wrap. A naive absolute-watermark check counts the three unused gap words and blocks, but the Host has no earlier command left to process. The independent oracle deliberately reproduces that broken algorithm and requires a failure, while the corrected model can progress.

## Model evidence and bounds

| File | What it actually tests |
|---|---|
| experiments/ipc1/f07/monotonic_credit_lab.h | Standalone portable C++17 writer/reader credit contract, checked arithmetic, immutable session generation, bounded preflight, publish/consume and poison. |
| tests/ipc1_f07_monotonic_credit_lab_tests.cpp | 11 tests: prior Header progress, incorrect credit, wrong generation, missing copy, rollback-before-publication, duplicated/unpublished frame, repeated wraps, empty-ring wrap, integer overflow, session isolation and cross-thread progress. |
| scripts/ipc1_f07_schedule_oracle.py | Independent exhaustive small-ring scheduler: **5,624** command sequences, capacity 3–8, up to four commands and both reader/writer interleavings; checks unread physical intervals never overlap and viable states can progress. |
| CI workflow | Linux GCC and exhaustive oracle, Windows MSVC; source-diff gate refuses changes outside new F07 lab files. |

These are **standalone model tests**, not the original NVIDIA C++ queue and not a real x86 Client ↔ x64 Host process test.

## Remaining critical engineering and approval boundaries

- Original CircularBuffer can wrap each scalar/blob chunk separately within one Command; a contiguous preflight frame is **not wire-compatible**. Real integration requires a new framing layout and matching Host decoder.
- Original serverDataPos/clientDataExpectedPos/serverResetPosRequired fields are untouched. Native generation-tagged credits require a new shared-memory layout, epoch handling, replay rejection and new incompatible build identity.
- Host GPU/deferred ownership must be audited; returning a credit on Header consumption alone may be unsafe.
- Bounds checks, early failure, shutdown cancellation, partial Header publication and resource retention must all fail closed.
- Original F07 UID30 ~302-second rejection remains valid. No new stress trial or release of the original experimental arm is authorized by this laboratory.
- A future actual algorithm change must use a separately named experimental branch and obtain central permission before integration or gameplay. It must pass new safety/liveness native and data-integrity tests; green unit tests do not authorize player installation.

**Acceptance:** This lab advances a candidate design and its negative safety tests. It does not establish game readiness, runtime equivalence, FPS improvement, or a fix to the original credit implementation.

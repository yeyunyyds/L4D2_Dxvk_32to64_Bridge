# S4 M105 · native RED: actual C53 original writer reopens after Reset ACK, before backend Reset

Date: 2026-12-13 UTC. This is a **source-exact, independently compiled pre-integration safety probe** for M #76, not evidence of a real game crash or of actual Reset being enabled. Latest central freeze-P0 dispatch prohibits user retesting/Mode1/Mode2, FPS and M106 until original dynamic display and Reset are corrected.

## New hazard verified from actual M source

M original source commit `2f0628c190d7c20c6e89583e74509bc3a6e52d14`, `experiments/ipc-3.0/direct-span/m105_original_reset_source_barrier.h` real Git blob `1668c60a21a09d925d2a482a80c51d08860447a1`.

`OriginalSourceWriterBarrier::completeAfterVerifiedAck` checks original source device, exact 72B same-UID ACK and matching next UID under the original writer mutex, invokes disarm successfully, then **immediately changes `state_=State::Open`**. At this point the real D3D9 backend `Reset` or `ResetEx` has not necessarily been issued, returned or bound to a new Host epoch. Both `admitOriginalCommand` and `admitTypedPublicationUnderWriterLock` accept old publication again. Because Reset executes on the *original* writer/queue, opening all publishers after the drain ACK risks sending old resource/draw work while Host's S3 old session has been retired.

The current live M Host 0xfffc remains **fail-closed** and the real Client Reset/ResetEx still does not invoke the helper, so this is a *future integration hazard*, **not the cause proven for the user's existing 9.7-second pre-Reset Present gap**. Do not claim a current reachable race or new game crash.

## Native proof, not only string-based source scan

`tests/ipc-3.0/direct-span/s4_m105_actual_ack_reset_window.cpp` compiles against the **real pinned M header** on Linux/GCC and Windows/MSVC. The test:
- seals the real original writer at UID41, ordinal7;
- rejects native and typed publication while sealed;
- admits only exact original 0xfffc Offer;
- accepts a fully authenticated same-UID ACK and disarms;
- **without performing backend Reset**, confirms both ordinary original Native and typed PSCS publication become allowed;
- prints `S4_M105_ACTUAL_WRITER_ACK_BEFORE_BACKEND_RESET_RED_REPRO=1`.

The test passing means it *successfully reproduces the bad source behavior*. It must **not** be used as a positive Reset gate. GitHub Actions `ipc-3-s4-m105-ack-reset-red.yml` locks M commit and real header blob before compiling. The test contains no private game source or game DLL.

## Minimal M fix contract, not a competing runtime

Keep the original writer in an explicit **BackendResetOnly** phase after authenticated drain ACK and source-receipt disarm. Do **not** reopen unrelated `Bridge::Command`, `submitNativeScalar`, M101 Typed or M105 Direct; those four source publication surfaces must all consult the same original Writer mutex state.

Only the real matching Device `Reset`/`ResetEx` command may pass while BackendResetOnly (authorized under same original writer mutex, exact source device/UID); it must be a separately identified one-shot operation, not the old general Command gate. After the *actual* backend Reset returns S_OK, require old Host S3/UploadPool/Reply/COM drain + new original epoch/handshake and only then reopen the next source. If Reset fails, the state must stay poisoned/closed and never revert to general old publishing. No timeout-driven unseal, no invented source stop from an Offer, no legacy replay after publication uncertainty.

The M-owned production integration must also show first original Client→Host Reset command, authenticated old UID/Reply, actual Host backend Reset return, no old resource/UID replay, new epoch Create, and real game displayed movement. The S4 test is a regression to prevent premature code promotion; it is not a patch in M branch and does not authorize another user run.

Separate P0 original visual negative control remains in `docs/IPC-3.0-S4-M105-MODE0-MAINMENU-FREEZE-NEGATIVE-CONTROL.md`: original Client Swap Present 1→2 gap ~9.74s before denied Reset, Host can return Present S_OK up through 600 while user sees frozen image. Without actual display capture and scene movement, all FPS/P99 and M106 are barred.

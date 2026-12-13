# S4 · M105 OriginalSourceWriterBarrier ACK-to-backend Reset RED/GREEN candidate

2026-12-13. Same primary central frozen-screen P0 dispatch, NO M106 or additional player test.

Source-exact M original baseline commit `35b50feff329b873dcf33dfa225dfe0629ad7c0f` has old `m105_original_reset_source_barrier.h` Git blob `1668c60a21a09d925d2a482a80c51d08860447a1`. Earlier **true MSVC/GCC RED** native CI #49091488617 compiled real header and demonstrated `completeAfterVerifiedAck()` reopens old original/native and typed traffic **without** backend Reset. M has since wired Reset/ResetEx original x86 game callsites but retained this old barrier source as of the source pin.

Independent S4 **patch candidate**, not applied to M:
- `experiments/ipc-3.0/s4-candidate/m105_original_reset_source_barrier_s4_candidate.h`, full standalone copy of exact M source plus two explicit states `BackendResetOnly` and `BackendResetInFlight`.
- After real authenticated old ACK and successful old source receipt disarm under original writer mutex, move only to `BackendResetOnly` and preserve source Device/UID rather than clearing them. Ordinary C53 Command, C53 Native Scalar, M101 Typed and M105 Direct must stay closed.
- `beginAuthorizedBackendReset(source,nextUid,lockHeld,matchingBackendDevice)` permits a single matching old backend Reset one-shot, rejects mismatched device/UID/missing old writer mutex/second attempt.
- `completeAuthorizedBackendReset(source,lockHeld,actualBackendResetSucceeded,oldEpochRetired,newEpochBound)` opens only after *all* actual conditions succeed; otherwise poisons.
- `tests/ipc-3.0/direct-span/s4_m105_backend_reset_only_candidate_green.cpp` tests negative wrong UID/device/lock, one-shot, no ordinary Native or Typed between ACK/backend, failed new epoch poisons, hypothetical successful backend+epoch releases.
- Existing `s4_m105_actual_ack_reset_window.cpp` remains pinned old RED. Workflow `ipc-3-s4-m105-ack-reset-red.yml` compares old actual M header RED against S4 hypothetical candidate GREEN on both OS.

**Cautions for M integrator:** the candidate is NOT drop-in game ready. The authentic C53 Reset/ResetEx command callsites must be taught to call dedicated one-shot admission without walking normal old Command guard; Host original FIFO same UID, real retired S3/Pool, actual backend Reset HRESULT and correctly authenticated next epoch must be joined by M. The source-only candidate test supplies hypothetical trusted booleans, **not original Host attestation**. Reopening the source on ACK alone remains forbidden. No user original game Reset is proven and the 9.74s pre-Reset Present gap + frozen displayed pixels are independent unsolved P0 failures. No M100 ABI/stable changes.

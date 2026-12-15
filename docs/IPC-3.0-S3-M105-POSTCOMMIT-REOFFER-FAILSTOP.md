# S3 M105: original Host repeated `0xfffd` must never downgrade a committed S3 owner

**Scope:** P1 fail-closed correctness for the **original C53 Host64** #177 new-epoch S3/official-DXVK261 COMMIT path, after a successful or partially-mutated install. It does **not** fix M's already observed Mode0 freeze, whose `result=5` was rejected *before* reaching new Host COMMIT, and does not change the accepted/poisoned original source protocol or stable release.

## Exact real source problem

In M's original `m105_m_original_next_host_real_commit_failstop.inl`, the previous initial guard was:

```cpp
if(m105NewOriginalHostTerminal_ || !actualS1SameOfferPrepared ||
   /* ... */ session_ || s3_ || loanFence_)
  return Outcome::RefusedBeforeMutation;
```

The real Host FIFO `m105_m_stage_original_next_host_s3_commit_failstop.py` maps `RefusedBeforeMutation` to **`Bridge_Response S_FALSE`** and `StopAfterMutation` to a fixed-size **`S_OK + deliberately-invalid 80B OriginalAccept`**, followed by `done=true`. Therefore an invoked COMMIT after `m105NewOriginalHostTerminal_=true`, or with an already installed `session_ / s3_ / loanFence_`, was classified as *safe legacy refusal* even though S3/Endpoint or S1 shadow may have changed.

Even more importantly, the initial and next original `0xfffd` branches share the same existing C53 FIFO case. If preflight is no longer eligible after an earlier transaction, the COMMIT call **may be skipped entirely**, falling through to the original `receiveOriginalOffer` and S_FALSE. The reader normally sets `done=true` after an uncertain install, but **that alone is not an adequate API-level fail-stop guarantee** if a malformed or duplicated original Offer is reentered.

## Minimal fail-closed patch

1. Change the actual original Host COMMIT fragment's *first* check to return `StopAfterMutation` if any prior `m105NewOriginalHostTerminal_`, `session_`, `s3_`, or `loanFence_` exists, BEFORE checking untrusted/invalid Offer values. A truly clean, malformed Offer still returns `RefusedBeforeMutation` and has no COM effects.
2. At the top of the exact original existing `0xfffd` Host reader case, **only under the existing `LDB_M105_NEXT_ORIGINAL_HOST_COMMIT_LAB` macro**, check `m105Owner.m105NewOriginalHostTerminal() || m105Owner.installed()` BEFORE any new S1/COM preflight and before the initial-offer fallback. Reject an already-mutated/installed Host by sending one original UID-correlated `S_OK` and an invalid fixed **80-byte** `OriginalAccept`, then mark the original Host reader `done=true` and break. This cannot authenticate a new client source; it deliberately fails x86 verification and requires terminal stop.
3. Do not touch M's actual Reader UID, Writer locks, S3 Registry native COM operations, new V2 Draw delivery, ownership mutation order, accepted new 80B path, old `0xfffc`, shared M100 ABI, or any configured Mode. No new original IPC lane or per-Draw instrumentation. Stable v1.3.8 unchanged.

## Evidence and review

- `tests/test_m105_m_real_original_host_next_commit_failstop.py` uses **M's genuine Host source patch functions** and asserts early original FIFO ordering, terminal / already-installed owner branch precedence over both old fallback and new COMMIT, negative tests for missing one-and-only original owner.
- `tests/s3_m105_extract_real_terminal_reoffer_native.py` extracts the real initial C++ COMMIT guard **verbatim** into a purpose-built native stub with no driver or separate copied gate. It compiles it on Windows MSVC and Linux GCC and checks six state families: clean valid, already poisoned + malformed Offer, existing Host Session, existing S3 Registry, existing Host LoanFence, and truly clean malformed Offer. This is a strict classification test only: a positive outcome means it reached PREPARE, not that a GPU device or new client ACK was created.
- `.github/workflows/ipc3-s3-m105-original-terminal-reoffer-nolegacy.yml` runs these source and native regressions on both OSes. Full original C53 dual-PE build is **not** repeated here to avoid competing with the frozen M [#184](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/184) single-candidate four-PE diagnostic package. M owns review, source composition and any future packaging.

**Limitations:** This is a preventative, hypothetical duplicate/reentrant original Offer after a successful/partially-mutated Host COMMIT. No duplicate `0xfffd` or prior partial COMMIT was established in the user's field archive. The frozen game had second `0xfffd` preflight `result=5` *before S3 install*; this change will not correct that refusal, rescue pixels, or establish Mode1/2 performance. Keep M's one-shot Mode0 ROOT_SCOPE/ROOT_REJECTION/RESULT5 diagnosis as the next actual field evidence; S2's separate failed reoffer Writer poison and S4 pixels triage are independent.

**Review warning:** The fallback branch's `done=true` and invalid ACK are intentionally destructive. Do not merge this into the currently queued diagnostic trial without separately reviewing it as one new behavior variable, especially if investigating exit crashes.

# C73/S3 — bounded borrowed-input last-record Unlock (experimental)

**Status:** S3 research branch only, opt-in, genuine Host integration source overlay;
not a release candidate. There is **no measured gameplay/FPS result**.
Do not enable based only on the C73 CPU contract.

## The extra copy and the safe boundary

Existing C63 reads an original x86 Unlock packet, verifies the Host-local
resource identity, byte length, reserved read pin/SharedHeap bounds, dynamic
buffer descriptor and flags, then copies the upload bytes to a reusable
Host-owned byte arena. It deliberately returns the IPC read credit and/or
releases the reserved read pin before its later DXVK v5 batch flush. Therefore
the standard C63 queue MUST NOT retain an unpinned pointer into PSCS/SharedHeap.

For the strictly isolated last record of the **already published** block, with
no earlier C63 queued updates, the resource is still validated and source bytes
are still live *inside the original Host Unlock case*. C73 may synchronously
send a single typed x64-local upload descriptor to the existing DXVK v5
receiver **before** unpinRead, before finishRead/end_read_data and before
returning the input block to the producer. DXVK v5 copies/consumes the bytes
synchronously and retains no raw IPC pointer after return.

This bypasses C63's **one Host-owned enqueue copy for this single upload**;
it does **not** eliminate Client upload serialization, DXVK Lock/Unlock, DXVK
mapped-buffer staging or GPU copy operations. No new IPC lane/protocol, DXVK
ABI or third-party game-source reference is introduced.

## Exact gates

C73 is disabled without both:
- `LDB_C63_BUFFER_UPLOAD_V5=1` (existing opt-in x64 Host with v5);
- `LDB_C73_BORROWED_LAST_UNLOCK=1` (new opt-in).

The Host branch additionally requires:
- the already-validated x64 typed VB/IB, DEFAULT+DYNAMIC and bounded
  nonempty input, original permitted lock flags and all legacy pointer checks;
- API-wait diagnostics off and an active v5 receiver;
- an **empty** C63 pending queue (no overtaking already queued writes);
- `c73CurrentIsPublishedLast()` true **while still inside the current
  command case**, before `finishRead()` advances the record cursor.

C63's existing `c63HasPublishedTail()` checks the *after-read* state and
must never be used as the inside-handler predicate. C73 has its own count-based
inside-handler helper. New packets that arrive later cannot overtake the
already synchronous submission.

`ldb_c73::tryBorrowed` returns one of: Bypass (ineligible or v5
Unsupported with zero executed), Complete (one accepted matching ID and
nonfailed HRESULT), or Fatal (any execution ambiguity, partial execution,
wrong identity/result). Fatal means stop Host command processing: never
repeat the already executed write through the original scalar route.

`LDB_C73_HOST_PROOF=1` emits opt-in before/after-Reset Host receipts after
a real DXVK v5 call completes; shutdown also logs count and bypassed source
bytes. These receipts report actual borrowed input usage, **not** a benchmark.

## Validation and stop conditions

- C73 x64 MSVC CPU test builds the real helper and proves same input
  pointer through the synchronous callback, opt-in/tail/pending/lifetime
  gates, unsupported-before-execution bypass, partial-execution fatal,
  invalid flags and invalid backend results. Source Python syntax is checked.
- The independent paired-process test builds the original matched x86
  Client, x64 Host and modified public DXVK. Its synthetic client sends
  original dynamic VB/IB Unlocks with readback barriers to form isolated
  published last records, then Draw and Reset. Both C63 owned-copy and C73
  borrowed modes run identical eight full-pixel frame readbacks before and
  after real Reset; the C73 mode must print Host-only pre/post Reset direct
  receipts while C63 does not.
- If the real receipts are absent, fail rather than misreport generic C63
  upload success as C73 proof. No claim of real game compatibility or FPS.
- If C73 requires broadly disabling batching, changes return HRESULTs,
  performs a reentrant read while holding the original reader, or causes a
  repeated upload after partial backend mutation, abandon the attempt.
  A fast singleton is valuable only if actual game traffic frequently has
  eligible isolated uploads; C63/C68 remains the opt-in fallback.


## Postmortem: actual paired-process source gate (December 11, 2026)

The [real x86 Client → x64 Host → custom DXVK
CI #48896342266](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48896342266)
compiled both source-matched Bridge processes, ran `owned-copy-v5`
and `borrowed-v5`, and yielded identical eight full pixel hashes
through Reset. However, the **borrowed optimization itself DID NOT
EXECUTE**, and CI correctly failed its required Host receipts.

Archived **borrowed-v5 Host** shutdown receipts:

```text
C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=144 updates=152 bytes=736 multi=8 singleton=136 max_batch=2 native_submit_ms=0.238500
C73_REAL_HOST_BORROWED_SINGLE_SUMMARY count=0 source_bytes_no_host_copy=0
```

Archived **owned-copy-v5** control similarly reported
`batches=144 updates=152 bytes=736 multi=8 singleton=136
native_submit_ms=0.243200` with no C73 attempted path.

**136 singleton C63 flushes are not 136 eligible C73 borrows.**
Most singleton flushes may occur at a later barrier *after*
`c63Pending.enqueue` copied the original IPC bytes; C73 instead
requires the current Unlock to be the last record of the *already
published* block while the C63 pending queue is **empty** and the
original read pin remains held. This artificial synthetic workload
never satisfied all necessary conditions. The actual failing
subpredicate (published-last versus pending-not-empty versus other
runtime gate) cannot be uniquely distinguished from the existing
aggregated logs, so do **not** claim the exact root cause is proven.

**Disposition under Remote-DXVK plan 2.0:** stop expanding this
candidate. Even if eligibility could be raised by holding IPC credits
or delaying publication, that alters lifetime/backpressure and violates
the goal of reducing long-frame stalls without larger persistent
queues. Under this test input, original bytes were only **736 bytes
across 152 updates**, so the work saved by bypassing a Host memory
copy is not established as material. C63 continues to work correctly
and remains the fallback. Revisit only after representative real-game
per-frame Host CPU/copy cost demonstrates a material source-copy
bottleneck and M can validate an in-scope source lifetime.

# IPC 3.0 Candidate 68 — in-place C63 Host-owned dynamic VB/IB merge

**Branch:** `experimental/ipc-3.0-pscs`; **runtime: default OFF**; never in `main`.

C64 proved batching real x86 Client Unlock records through the real x64 Host into
modified DXVK. C66 proved that a restrictive DISCARD plus NOOVERWRITE batch
can execute 152 original logical updates as 16 DXVK updates, with full-frame
Reset pixel equivalence, but also reported a substantial CPU-time regression.
C67 added separate Host CPU merge, DXVK submit, and original/actual byte
measurements. C68 eliminates the extra per-buffer merge allocation and
initial DISCARD byte copy in eligible batches.

## Implementation

- C63's `Pending` already owns all original transferred bytes in a *single*
  growable/reusable `byteArena_`; its upload descriptors are created only
  after arena growth stops, immediately before synchronous submit.
- New `flushWithArena` exposes that mutable Host-owned storage only to an
  explicitly selected synchronous submit callback. Legacy `flush` keeps its
  existing interface and semantics.
- `c68_host_owned_inplace.h` scans the **entire** packed arena and update
  list before changing any byte, checking exact packed pointer provenance,
  resource ID/kind/Host COM identity, nonzero lengths, bounded offsets,
  one first DISCARD per ID and subsequent NOOVERWRITE patches confined
  to that initialized interval.
- If eligible, small patches are copied into the original first DISCARD's
  bytes, *inside the same owned arena*. The compact v5 descriptors refer
  directly to those bytes; there is no second full-size DISCARD allocation
  or copy. The original C63 ownership persists until v5 submit returns.
- If rejected, the input is untouched and existing C66 copy-based merge
  or C63 ordinary v5 batching can proceed. Once DXVK begins execution,
  failures are fatal to the Host batch with **no scalar replay**.
- Runtime requires **all three** flags:
  `LDB_C63_BUFFER_UPLOAD_V5=1`,
  `LDB_C66_MERGE_UPLOAD_V5=1`,
  `LDB_C68_INPLACE_UPLOAD_V5=1`.
  The C63 original Client wire format and existing DXVK v3/v4/v5 ABI are
  unchanged. No direct x86-to-DXVK pointer sharing is attempted.

## Required verification

- The x64 C68 CPU test proves 19-to-2 byte equality using the real
  `Pending::flushWithArena` queue, lifetime independence from producer bytes,
  immutable rejection, packed-arena provenance, and no replay on partial
  execution. Compilation alone is insufficient.
- The four-mode paired-process CI runs ordinary replay, C63 aggregate, C66
  copied merge, and C68 in-place merge as separate authentic x86 Client/x64
  Host processes against modified DXVK. It compares eight full render
  readbacks and Reset semantics, checks both Host-side before/after Reset
  receipts, and stores per-mode CPU/DXVK timing and byte counters.
- Report both original and physical update counts **and** actual byte volume.
  A reduction from 152 to 16 writes is not a statement about FPS.
  Software-Vulkan QPC timings are diagnostic and must not substitute for
  repeated same-scene gameplay measurements.

## Status

Implementation and tests committed for CI; **C68 real paired-process parity,
CPU-time improvement and real L4D2 FPS improvement are not yet established**.
Keep this path disabled in production until the strict tests pass and measured
CPU time improves, then validate on the same foreground flashlight-heavy
scene against C63 and C66 with all non-target settings fixed.

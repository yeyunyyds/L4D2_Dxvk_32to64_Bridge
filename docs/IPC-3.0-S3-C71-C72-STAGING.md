# IPC 3.0 S3 — C71/C72 Host-owned staging and DXVK validation cache

**Scope:** independent `research/ipc3-s3-dxvk-staging` branch; upstream experimental base is `experimental/ipc-3.0-pscs`.
**Status:** source implementation and small deterministic tests; **no demonstrated L4D2 FPS improvement**.
Do not merge into release `main` or ship a modified DXVK solely from these tests.

## Why S3 owns this boundary

The x86 Client publishes original PSCS/Unlock messages; the x64 Host already owns
C63's bounded copy of each Unlock payload; the DXVK v5 receiver checks real Host
COM pointers and synchronously applies each accepted update. Neither CPU staging
nor typed COM validation can be safely eliminated by sending raw x86 pointers to
DXVK. S3 targets the work *between* Host ownership and DXVK consumption without
changing game-facing API, command order, device locks, IPC bytes, or DXVK v5 ABI.

## C71 — zero descriptor heap allocation per Host flush

`c63_host_upload_queue.h` previously performed `std::vector::reserve` in every
`flushWithArena`, even though the bounded `Pending` queue permits at most 128
records. It now uses `std::array<Update, MaxUpdates>` on the stack and tracks an
explicit descriptor count. The existing reusable byte arena still owns all data
from enqueue until synchronous submit returns. Resolve failure happens before
submit; incomplete executions remain fatal and must never be replayed.

The C71 Windows x64 CI compiles **the original C63, C68 and new C71 tests**:
<https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893088894>.
C71's global new-denial fixture proves a maximum-size 128-record flush can
complete without descriptor heap allocation, retains the original borrowed
input bytes after the producer overwrites them, and preserves rejection/partial
failure semantics. This is **not** an entire-game zero-allocation proof:
the queue still grows when accepting first/new payloads, and DXVK still
allocates buffers where its own implementation requires it.

## C72 — reuse only authenticated x64 COM validation within one batch

The C62 v5 receiver originally repeated COM `QueryInterface`, `GetDevice`,
`GetDesc` and identity comparison for every update even when 19 alternating
writes targeted the same two live VB/IB objects. C72 introduces a fixed four-slot
cache keyed by **(exact Host-local COM pointer, original resource ID, resource kind)**.
The first occurrence performs the original complete validation and retains its
strong COM references through the synchronous receiver call. A cache hit reuses
that *same pinned reference* and immutable size/usage/pool descriptor; **every**
record still checks flags, non-null payload, byte count, offset and bounds.

The cache is local to one preflight invocation; it is empty after every batch.
A new pointer for the same numeric ID after Reset is a miss. A changed kind,
changed ID or evicted entry is a miss. A miss repeats the original full COM
validation and inserts a strong-reference owner. No lifetime registry, x86
pointer, unchecked object cast, new protocol opcode, or persistent resource map
is introduced. The existing v5 receiver never executes a batch with any
preflight rejection and never replays a partially executed batch.

Deterministic portable GCC/Clang test, plus source overlay wiring:
<https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893344471>.
For a deliberately constructed 19-record/2-object interleaving, the cache model
reports **2 validation misses and 17 hits**, not an actual measured DXVK COM
latency reduction or a game-specific hit rate. An isolated C72 actual-DXVK v5
build/pixel parity workflow is added and must finish successfully before any
render-compatibility claim.

## Gates before integrating S3 into the aggressive main branch

1. Require green C71 C63/C68/C71 CPU CI and green C72 GCC/Clang CI.
2. Run isolated C72 real modified-DXVK build against pinned public source and
   original C62 actual dynamic VB/IB full-frame pixel and negative preflight
   tests; check no regression in v3/v5 negotiation.
3. If those pass, repeat one **matched same-machine** synthetic CPU test with
   exact interleaved command sequence and C72 cache enabled/disabled; collect
   repeated end-to-end Host callback timings, not just cache hit counts.
4. Only then run **one** same-scene real-game comparison with C63/68 and C71/72,
   using diagnostics OFF for the FPS result. C70's previous scheduling anomalies
   make single small QPC samples particularly unreliable.

**Fallback:** both changes are isolated by S3 branch. Restoring the original
C63 descriptor vector and C62 per-update COM preflight preserves original v5
ABI and behavior. Do not merge either into main until full integration tests
are green; no new L4D2 game-source references are added.

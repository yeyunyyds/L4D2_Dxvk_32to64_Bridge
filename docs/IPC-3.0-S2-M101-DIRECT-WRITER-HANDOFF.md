# S2 M101 — first direct final-span writer drop (2026-12-12)

**State:** experiment-only source; actual independent Windows x86→x64 and x64→x86 shared mapping now validated against pinned M105 Host seam with a **mock receiver**. NOT hooked to existing game PSCS Client/Host or DXVK rendering; NOT an FPS improvement claim.

## Pinned dependency
Base commit `4cfb8ec36ac9bb91763f8bedb5ca6dfd0b9d6234`.
The upstream M100 v1 `m100_contract.h` and 304-byte golden are unchanged.
Header SHA256: `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`.

## Files / how to build
- `m101_direct_writer.h`: bounded final block serializer to a caller-owned
  existing shared span. No second full-packet allocation. No added queue.
- `m101_win32_pscs_adapter.h`: Windows Interlocked transition on an externally
  granted reserved slot; original PSCS allocator/ordered reader owns credit.
- `m101_fixture.cpp`: compiles natively for Windows x86/x64 and Linux,
  emits exact M100 six-record 304B block; checks fused FNV, preflight, UID gap,
  resource epoch and pre-publication cancellation. Windows also tests actual
  Interlocked Reserved→Published, duplicate rejection and Reserved→Free.
- `.github/workflows/ipc3-m101-direct-writer.yml`: isolated three-job CI.

Build:
```sh
g++ -std=c++17 -Wall -Wextra -Werror -pedantic -Iexperiments/ipc-3.0/direct-span experiments/ipc-3.0/direct-span/m101_fixture.cpp -o m101_fixture
./m101_fixture experiments/ipc-3.0/direct-span/m100-golden.hex
```

## Accounting boundaries
For M100 1 Draw golden, source record headers (96 B) + input payload (128 B)
are written directly to shared storage, plus 80B header; payload total 224 B,
full committed block 304 B. The writer reads 224 B for incremental FNV in
the same append call; **224 B of hash input is not a second 224B copy**.
The fixture expects 128 B source-payload-to-final-span memcpy and zero
*post-seal rescan*. These are structural byte counts only, NOT CPU results.
Original allocator lock wait, full Client submit CPU, actual physical PSCS
publish/copy and Host/DXVK CPU are UNKNOWN until M wires it to real processes.

## M105 minimal integration seam (M-owned)
1. Under original Client PSCS stream lock, existing credit allocator grants
   `SlotDescriptor`, bounded mapped offset/capacity and stable lease generation.
   Map original stream ordinal separately from UID; M100 firstSequence is NOT UID.
2. Verify negotiated v1, lane 6, all required caps, exact session/device epoch
   and old pending control queue. Reserve only for already-known eligible
   async no-reply six-op class; unsupported/replied Get, Query, Lock, Present,
   StateBlock, Reset, resource create/destroy take **existing** ordered path.
3. Call `Writer::begin`, `append` under existing linearizing lock,
   `seal`, then `publish` with `publishReserved` and original ordered
   consumer notification. All six original logical operations, UIDs and
   required effects are retained; no setter elision and no M93 codec.
4. Host original ordered consumer Acquire CAS Published→Borrowed. Before
   reuse, match lease/owner, stream, device, capabilities and block sequence;
   S1/S3 receiver must finish reading and release pins before completion/
   credit return. Never retry after partial execution, never advance on
   unknown result.
5. Old original Client fallback only **before publish**, preserving barriers
   and UID/HRESULT semantics. Reset drains the old epoch. On disconnect,
   waiters must be notified via existing shutdown path. Malformed data poisons
   the lease rather than being replayed.

## Outstanding before M105 acceptance
Original mapped writer hook, cross-process lease identity and state synchronization,
real Host reader wakeup, credit and slot wrap/ABA protection, multi-thread
ordering, barrier interleaving, reply-required commands, Reset/device lost,
process-exit recovery, and real measured x86 CPU/lock waits all require the
M-owned runtime source and a paired process test. This drop does not silently
assert coverage of those integration gates.

No M90/M99 source/binaries, stable branch or production defaults altered.

## Phase 2 — original M105 interface, independent paired-process proof

- `m101_m105_client_seam.h` consumes M-owned `OriginalPscsGrant`, `OriginalQueueHead`, `Negotiated` and the original allocator's `SlotDescriptor`. The old source supplies writer-lock proof, original ordinal→UID oracle, allocator's authoritative cancel and existing queue wake callbacks. No parallel queue or UID space exists. Only explicit `KnownAsyncStateOrDraw` with exactly all caps 7 and prior control complete can enter.
- On publish, the original grant's committed byte count is established before the single Win32 Reserved→Published Release CAS; consumer uses M's existing Acquire and completion adapter. If publication may have raced, do not refund or scalar replay. Distinguish successfully published and uncertain publication.
- Original logical ordinal is NOT UID. Core writer only enforces local monotonic UID while the M105 ingress verifies every original ordinal/UID against the original source oracle. UID gaps may be legitimate; duplicate/reverse or unverified UID fails closed.
- `m101_m105_interprocess_win.cpp` **really uses S2's six-operation Writer** as a Windows FileMapping producer, then separately launches an opposite-bit depth process consuming via M-owned `m105_integration_seam.h` `deliverHead`/Interlocked. It checks exact 304 bytes against original M100, original UIDs, one wake, one consume, one terminal ACK, duplicate refusal and read-only source/slot guards. The Host receiver is a **mock decode**, not a real DXVK renderer, and the original PSCS runtime allocator is mocked.
- `.github/workflows/ipc3-m101-m105-integration.yml` checks out M105 at exact commit `d127b4b5f645f94c3336a072e870b001708148ec`, checks LF-normalized canonical content SHA256 for M100/M105, stages **only** M105 headers at compile time to avoid duplicate M100 definitions, compiles real MSVC x86 and x64 and invokes each process against the opposite architecture. It does not vendor or modify M-owned source in this PR.

**Remaining before M105 acceptance:** actual original PSCS x86 writer site/lock, original queue/credit/grant publication metadata lifetime, OS wake/disconnect/late completion, original UID evidence across real filtering, Reset/barrier interleaving, true S1 DXVK 2.6.1 pixels, S3 resource handles, CPU measurements and high-pressure batch distribution. New source remains default OFF; no game install or extra user test.

# S2 M101 — first direct final-span writer drop (2026-12-12)

**State:** experiment-only source; NOT an existing game Client hook; NOT a paired
x86 Client→x64 Host→DXVK proof; NOT an FPS improvement claim.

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

# IPC 3.0 S2 Candidate 72 — Host-owned zero-copy adjacent NOOVERWRITE fusion

**Isolation:** `experimental/ipc-3.0-s2-c72-span-fusion` based on the
`experimental/ipc-3.0-pscs` M71 tree; release `main` is untouched.
This is an S2 parallel research candidate, not a default-on runtime change.

## Bottleneck targeted

C63 already batches x86 dynamic VB/IB Unlock commands and copies their payload
once into a packed, Host-owned byte arena. Its DXVK v5 receiver still normally
runs one D3D9 Lock/copy/Unlock per update. C66/C68 can collapse a restrictive
DISCARD initialization followed by NOOVERWRITE patches within the initialized
region, but unrelated real-world NOOVERWRITE streams need not satisfy that rule.

C72 targets a **different** safe subset: two or more consecutive updates of
the same exact Host-local VB/IB resource, both `D3DLOCK_NOOVERWRITE`, with
perfectly adjacent logical offsets **and** physically adjacent Host-owned bytes.
It replaces those descriptors with one larger descriptor pointing into the
existing arena. No additional arena copy, allocation, reordering or byte
mutation is performed.

## Safety and explicit limits

- Full preflight proves a packed source arena: total byte lengths, exact
  pointer provenance, nonzero ID and resource, typed VB/IB, bounded offsets,
  recognized flags and maximum v5 sizes. Invalid input never changes outputs
  or the original arena.
- Merge never crosses DISCARD, ordinary lock, a gap, an overlap, another
  resource, COM identity change, or the 64-KiB v5 single-update limit.
- A C63 barrier before Draw/Destroy/Reset remains required; C72 is **not**
  authorized to cross an original Host command boundary.
- The x86 wire format and DXVK v3/v4/v5 ABI are unchanged. The source is
  always Host-local; there is no cross-process pointer forwarding.
- On successful *synchronous* native v5 execution, the Host may acknowledge
  the original logical updates. A partial native submit remains fatal, with
  no scalar replay. This header does not itself alter production Host routing.
- Fusion reduces the number of DXVK Lock/Unlock calls only in eligible
  workloads. It does not eliminate Client→Host IPC or the initial data copy,
  nor demonstrate gameplay FPS improvement.

## First gate

`test_c72_adjacent_nooverwrite_fusion.cpp` exercises the real C63
`Pending::flushWithArena` source, ephemeral-producer-buffer independence,
a seven-to-three mixed-resource positive case, strict rejected-pointer and
flag cases, 64-KiB limits, 4,000 deterministic randomized ordered buffer
replay comparisons, and fail-closed partial execution.

The Windows x64 CI workflow `ipc-3-c72-s2-span-fusion.yml` compiles and runs
the actual native headers with MSVC. Only after this gate passes should the
independent S2 Host overlay be introduced. The next experiment must compare
eligible versus ineligible counts and full Host CPU/DXVK time; it must not
claim performance gain from write-count reduction alone.

**Status on creation:** implementation submitted for CI, not yet real
x86 Client→x64 Host→DXVK paired-process tested.

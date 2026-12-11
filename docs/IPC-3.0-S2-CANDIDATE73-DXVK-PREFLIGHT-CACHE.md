# IPC 3.0 S2 Candidate 73 — DXVK v5 per-submit COM preflight cache

**Experiment:** `experimental/ipc-3.0-s2-c73-dxvk-preflight-cache`.
**Default:** OFF, enabled only by `LDB_C73_DXVK_PREFLIGHT_CACHE=1`.
**Boundary:** modified public DXVK x64 receiver, no changes to original
Client→Host IPC, the Bridge Host, the v5 ABI/fingerprint or `main`.

## Why

The existing C62 DXVK v5 upload receiver preflights every logical VB/IB
update separately. Even if 19 ordered writes reference just two dynamic
DEFAULT-pool COM buffers, it independently repeats QueryInterface,
GetDevice, GetDesc and device identity checks for all 19.

This is a CPU-overhead opportunity distinct from C72's adjacent write
fusion and from C66/C68's DISCARD epoch compaction. It does **not** avoid
the original upload, copy or Lock/Unlock operations.

## Implementation

`scripts/prepare_c73_dxvk_preflight_cache.py` applies only to the
exact original C62 receiver source on the pinned public DXVK revision,
after its existing C62 overlay. On each v5 invocation:

- Every record still passes original per-record scalar validation:
  nonzero ID, typed kind, recognized flags, data pointer, nonzero/bounded
  length and total bytes.
- A **stack-local only** list of validated resources keys on the
  original 32-bit ID, exact kind and exact x64 Host COM pointer. A new
  resource performs the original typed QueryInterface, GetDevice, GetDesc,
  DEFAULT+DYNAMIC checks, full buffer-range checks and same-device COM
  identity verification.
- On a repeated matching resource only, reuse its already-validated
  buffer size and the first retained typed COM pointer. **Still check
  the repeated record's offset/length bounds.** Original `ScopedOwners`
  retains the typed object and device until the current submit returns.
- Rejected batches leave `executed=0` and never partially apply
  updates. A failure during execution remains the original C62
  fail-closed PartialFailure path, with no scalar replay.
- No references are carried to the next submit. Release, Reset,
  resource ID reuse, and x64 COM pointer reuse between calls cannot
  collide with a stale cache.
- When the env var is absent or 0, the original C62 preflight is called.
  A separate read-only `LdbDxvkC73GetPreflightStats` test export returns
  successful cache preflight batch count, unique full COM validations,
  and cache hits. The existing v5 ABI is unchanged.

## Verification required before claiming success

The C73 `test_c62_real_buffer_upload.cpp` fixture is not edited. An
isolated test generator injects cache readback into a copy of the real
four-cycle custom DXVK test. Each cycle submits 19 ordered VB/IB updates
for two unique dynamic buffers, then genuinely draws and compares every
128×128 pixel to the original public D3D9 baseline. It also rejects
out-of-bounds, wrong COM type and foreign-device cases with
`executed=0`.

The Windows x64 workflow `ipc-3-c73-s2-dxvk-cache.yml` builds the
actual public source-locked modified DXVK, runs the original C62 test
with C73 OFF and the derived real test with C73 ON, and requires all
four independent full-frame hashes to match. For the ON run, the
actual DXVK export must report **four accepted submit preflights,
8 full resource checks and 68 cache hits**, rather than 76 full checks
for the 4×19 original descriptors. Invalid calls must not increase the
accepted batch count.

Those numbers would show a **89.47% reduction in repeated preflight COM
checks on this synthetic workload**, not 89.47% fewer buffer uploads or
a gameplay performance improvement. No same-scene FPS, real L4D2 buffer
mix, GPU time or Host CPU-time claim is warranted until separate A/B
measurement. Do not enable this for gameplay by default merely because
CI succeeds.

**Status on initial submission:** candidate and strict CI queued;
real custom-DXVK pixel/counter proof not yet confirmed.

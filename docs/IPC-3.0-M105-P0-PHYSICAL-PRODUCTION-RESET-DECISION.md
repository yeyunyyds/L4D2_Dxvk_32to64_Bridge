# M105 P0 — native original Host Reset *production decision* parity

This experiment closes a narrowly defined earlier coverage gap: M's full
original x86 Client32 ↔ x64 Host64 physical FIFO with real official DXVK261
backend Reset S_OK had invoked `OriginalHostCreateDeviceOwner` **directly**
from the test's Host64 handler, while the game's actual original
`server/main.cpp` includes an additional `m105ResetAccepted` predicate.

`scripts/prepare_m105_p0_source_exact_host_reset_native.py` reads the
already-prepared and SHA-locked **real game Host C53 source** (not a
hand-written logical copy). It finds the real original `0xfffc` switch,
checks one genuine source STOP, real Pool double-frontier, original S3
preflight, UID-correlated reply and default-disabled gate. It extracts the
exact production `const bool m105ResetAccepted=...` source text and embeds
that unchanged in the previously green real two-process original HostOwner
fixture. The test adapter binds `currentUID`, offer, owner and STOP/Pool
values to actual reader-owned x64 data; it does not fabricate ACKs.

Before using one **test-only** positive-gate invocation, that same
production predicate is executed against four negative conditions:
disabled gate, absent physical STOP, Pool loan busy, and invalid frame.
Each must refuse without retiring the installed old HostOwner.
Only the fifth invocation with original trusted STOP, Pool and S3/COM
preflight may invoke the genuine one-way HostOwner finalizer and return
the actual UID-matched 72-byte ACK. The existing test then executes the
real official DXVK261 backend Reset S_OK, and its x86 Client reopens
the original Writer. Test both independent original FIFO ordering modes.

**Critically this is NOT the full original game production Host
`server/main.cpp` switch being executed as a program.** This runs the
literal production decision *within* the actual physical two-process
test handler, and separately verifies its original code SHA. It does not
physically release all original game implicit COM references, exercise
valid ResetEx, demonstrate changing DWM pixels or repair frozen menu.
The original Host production build still defaults to
`m105ResetPositiveGateEnabled=false`; the true flag exists only
inside the separate test code. No gameplay ZIP, M100 ABI or stable
v1.3.8 changes. No user game test needed.

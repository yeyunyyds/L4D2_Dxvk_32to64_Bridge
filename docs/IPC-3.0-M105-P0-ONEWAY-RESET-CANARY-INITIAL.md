# M105 P0: original Host64 Reset one-way finalizer canary, OFFLINE ONLY

## First real game finding

Single matched #124 game log: x86 Client implicit Link original UID 4
matches x64 Host production gpD3DSwapChains Link; two real original
SwapChain9 Present callbacks return S_OK and S1 HostOwner and HWND
checks pass. The Client then calls original Reset, seals the actual
original writer and sends 0xfffc. Host sees source STOP = 1, original
UploadPool loans returned = 1 and preflight = 7
(ReadyForOneWayFinalizer). This **does NOT** mean an authorized
Reset ACK. The real dispatch was compiled with
m105ResetPositiveGateEnabled=false, so Host returned S_FALSE, Client
returned D3DERR_DEVICELOST and subsequent post-seal publisher failed
closed. Host exited normally; the RTX Remix dialog is generic peer-exit
reporting, not proof of a GPU driver crash.

The 10.3-second first-to-second Present gap and DWM moving pixels
remain independent unproven visual questions. Do not infer FPS from
this aborted session.

## Engineering boundary: true one-way authenticated finalizer

The real original HostOwner already has receiveOriginalResetDrain,
which (a) checks genuine 0xfffc same Reader and source device,
(b) demands a true source STOP and returned UploadPool credits,
(c) closes HostLoanFence admission, (d) classifies
BusyBeforeMutation vs UnknownOrPartiallyCommitted, (e) retires
Host ledger S3 additional COM registrations, (f) strictly verifies
S3 pending COM Release, Pins and old DeviceEpoch, (g) detaches its
actual Host Endpoint, then (h) manufactures the UID/challenge-correlated
72-byte Reset ACK, and only after complete retirement.
The x86 Client already validates the same original UID and Host key,
keeps the writer sealed for exactly the backend Reset/ResetEx opcode,
and unlocks only after the original HRESULT S_OK with source receipts
retired. See tests and native evidence in merged #107/#119.

This PR creates an **additional compile-time lab-only gate** in the
real prepared original Host64 0xfffc switch, layered AFTER the merged
S1 #118 original owner/Presenter + M #121 actual production map
diagnostics, and AFTER the pinned M original Reset writer source
overlay. The canary is NEVER a bare bool TRUE; it additionally
requires frame validity, original STOP, actual pool return and
preflight ReadyForOneWayFinalizer, while the existing mutating
finalizer independently repeats the ownership and source gates.
No alternative queue, reply type, ABI, HostOwner or new COM reference
is created; original S_FALSE fallback remains. The compiler marker
M105_P0_ORIGINAL_HOST64_ONEWAY_RESET_CANARY_COMPILED proves only
this conditional actually participated in the true original x64
production Host build.

## Deployment is NOT authorized by this patch

The macro LDB_M105_P0_RESET_HOST_FINALIZER_CANARY is undefined by
all existing builds, so the original Host remains hard FALSE.
The dedicated CI enables the macro on **x64 Host64 only**; the x86
Client32 and x86 compatibility Host32 are compiled without it.
This canary CI does NOT package or upload executable game binaries,
enable an installed bridge.conf, request player game launch, publish
a release, or measure FPS. Stable v1.3.8, M100 and the default-off
M105 game config remain unchanged.

The next stage after this source+native compile is a real two-process
test that executes the exact original Host dispatch with positive and
negative original 0xfffc frames, verifies S3 COM/loan/Endpoint
retirement and x86 ACK with original backend Reset/ResetEx S_OK
followed by a new original writer command; also inject invalid UID,
foreign device, stale ACK, non-returned loan and backend failure
to ensure no writer reopen. Only then build a **separately named
default-off canary ZIP** and request approval for ONE controlled
real-game menu run. Reuse current logs; don't rerun generic Present.

## Failure-mode classification

Any refusal before irreversible Host mutation must send S_FALSE and
leave the exact old session closed/failed safely. Any partial or
uncertain Host S3/COM retirement must poison and NEVER forge S_OK;
it must not permit old-epoch replay or a second teardown attempt.
If the backend's actual Reset fails, source Writer must remain
sealed and no bogus new-epoch Host ownership may be advertised.
Only positive original Backend Reset S_OK may disarm the source and
resume legacy original D3D9 commands.

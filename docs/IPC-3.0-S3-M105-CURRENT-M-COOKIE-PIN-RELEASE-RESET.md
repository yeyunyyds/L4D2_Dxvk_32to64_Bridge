# S3 M105 — Current M original ResourceApi cookie→native COM Release→Reset frontier

**Current M pinned base** `3dcfa07b0f45eded0c6a575168f94d3c96a2d124`, after merged M #137 atomic Host COM preflight, #139 old-implicit COM veto and #141 genuine original FIFO pHandle. Only **new test, source guard, CI and report** files; no tracked M runtime modifications. Stable v1.3.8, M100, DXVK261 and source game unaffected.

## Gap this native test closes

M's S3 `M105VerifiedBinding::m105VerifiedReleasePin` erases the cookie before the owned `Pin` destructor runs its last native COM Release. A read-only `inFlight.empty()` can therefore be true while a Host COM callback is still executing. S3 previously added `releasingPins` and `Registry::outstandingPins` to prevent this. The **current M integration after #137** needs an exact-source cross-layer regression proving that the cookie map, Registry, combined Host preflight, strict one-way Reset and stale-cookie rejection all agree in this tiny interval.

The test instantiates the actual M `m105VerifiedResourceApi`, `M105VerifiedBinding`, `VerifiedDeviceRegistry` and `Registry` from three source-Git-blob-pinned files. A native callback blocks the final COM `Release` after the cookie was removed; tests verify:

- cookie map empty but `releasingPins==1` and `quiescent()==false`;
- Registry `liveSlots==0` but `outstandingPins==1`;
- `preflightOriginalHostRevocation(old)==Busy` and strict `resetAfterRetirement(old,new)==Busy`;
- old stale-cookie second release refused, no double COM drop;
- after native Release returns, old Host read-only preflight Ok, strict Reset successful once, and original bound API cannot mint a new old/new-epoch token.

The callback is a **synthetic native COM stand-in**, not an actual D3D9 driver callback or a Windows compositor pixel. This complements the older isolated S3 callback test by compiling against the post-#141 **current M sources** and simultaneously proving the two-layer reset refusal. It does not run original x86 Client/x64 Host FIFO, an actual backend Reset, game startup or a user trial.

**Authority:** Read-only preflight alone never permits a 72B ACK. The M game reader still owns actual stopped source publishers, last original FIFO head/UID, UploadPool loans, old implicit COM refs, one-way HostOwner/S3 detach, valid backend Reset and next-epoch verified Link/Present. Do not infer moving physical frames or FPS benefit.

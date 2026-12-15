# S1 M105: boundary-only CPU Draw return evidence per original epoch

This is an additive M integration module, not a new player build. It reuses
the already-native-raster-proven #160 optional DXVK261 same-thread export.
No new counters are injected into the Draw body, no per-Draw DLL lookup,
snapshot or logging, no new IPC and no GPU work.

## Real Host integration order

Use one HostAdapter per actual original Host owner, with an independent
default-off diagnostic flag. Obtain the actual Endpoint from the verified
Host session on the single original FIFO reader, under its existing lifetime
frontier. Pass Key constructed from the actual original x86 source handle
and the real installed endpoint stream/epoch/session nonce/Host device ID.

1. After successful initial Offer or #177 new COMMIT, before publishing the
   respective valid ACK, call begin(endpoint, actualKey, originalOfferUID).
   This binds the private export once from the actual receiver module, never
   from a DLL name. Missing export means UNAVAILABLE, not a gameplay error.
2. At the authenticated old original 0xfffc Drain head, after Writer STOP
   and returned original loans are proven and before destroying the actual
   old endpoint, call capture(endpoint, oldKey, actualDrainUID, true).
   Use the genuine FIFO thread; no worker-thread reads. For successful
   reconciliation of an already-lost endpoint that fails ready(), report
   unavailable rather than fabricate a zero. Do not call on speculative
   Drain or retry a captured transaction.
3. Only once the exact old Host drain completes and the UID-correlated
   response is constructed, call seal(oldKey, actualDrainUID, true, evidence).
   Report terminal only when Result::Terminal. This certifies a Host cut,
   not client ACK consumption. If no such Drain occurs, the epoch is
   incomplete, including ordinary exit; do not use it as S4 terminal proof.

The aggregate is only valid for the current single original FIFO endpoint,
same native thread, and one indexed Draw per accepted typed block. A changed
thread/module/key, counter saturation/regression, reject/partial execution,
non-D3D_OK or inconsistent Host vs DLL totals invalidates the window. The
last original UID must fall strictly between actual Offer and Drain UIDs.
No individual UID matching claim is made for earlier draws; equal aggregate
counts are not proof of per-draw identity or external execution. Frame-local
ordinal is reported only as metadata, never used as an ordering coordinate.

Export bounded per-epoch receipts on the Host only, using existing package
manifest, original logs and S4 join. Report offer/drain UIDs, epoch/stream,
the actual bound session identity as required by S4, Host delivered blocks
and decoded records, DXVK registry admits, CPU Draw returns, exact D3D_OK
and other HRESULT counts, and last UID. A terminal zero is valid only after
both real boundary snapshots and a completed old Drain. The private module
address, function pointer and native thread ID need not be logged.

Do not use aggregate CPU HRESULTs as GPU fence/DWM pixels, FPS, P99,
Client source coverage or a claim that internal DXVK replay is removed.
Keep stable v1.3.8, M100 and M's real next-epoch transaction untouched.
The portable test uses a stand-in reader; actual Host adapter and original
game integration still require M's source lock, MSVC build and matched
opt-in DLL/package. Do not repeat #160 raster CI or ask for separate tests.

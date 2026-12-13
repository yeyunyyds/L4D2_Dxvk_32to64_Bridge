# S2 M105 P0 — original Client Writer Reset publication fence (source-only)

Central dispatch #29 08:28Z: Mode0 real original-game Reset was denied at 23:49:09.213 while the main-menu picture was frozen and audio/input continued. The preceding 9.7s gap between first and second client Present is a separate unsolved observation. No more unchanged Mode0 or Mode1/2 player retests. The S2 duty is actual original Writer publication-stop and independent original FIFO UID/ordinal barrier, not a Client-only Reset bypass.

## Existing actual M source / unchanged ABI

- M exact base source commit: 3235aaa4a4d140207c0c703ddf6bf9a414bbbf6d.
- Original 72-byte Reset Offer/Accept, same 0xfffc original FIFO: experiments/ipc-3.0/direct-span/m105_original_reset_drain_protocol.h, Git blob 9c24f272a49d5a235f6bcbb24f74cf8559320713.
- Actual original M source table: experiments/ipc-3.0/direct-span/m105_source_resource_receipts.h, Git blob a372c1a23aba6ead56924344ab0f76a1d98e85c2.
- M's current Host 0xfffc case shares the original 0xfffd CreateDevice Owner, but intentionally supplies false for Client source-stop and Host pool-drain: refuse-only, no real Reset ACK yet. S2 MUST NOT replace those false parameters with assertions from synthetic tests.
- No separate queue, UID allocator, changed M100 304B ABI, stable version, launch config, DLL or installed game files.

## Delivered C++17 source boundary

New experiments/ipc-3.0/direct-span/m105_s2_original_reset_writer_fence.h provides OriginalWriterBinding and OriginalWriterFence.

requestStop takes the ACTUAL original writer mutex, original s_cmdUID/s_cmdCounter/command-in-progress and original queue flush callbacks, checks actual original M Source Receipts::quiescent(), flushes old pending StatePacket, then freezes that writer BEFORE releasing the mutex. Unlike a new guessed UID, original UID is the source's exact s_cmdUID, while the next original Command ordinal is s_cmdCounter+1 (the native Command constructor increments the frame-local ordinal but UID increments at its destructor; Present may reset the ordinal). If an original pending state packet was flushed, its UID change is observed *before* snapshot.

The core mandatory integration contract is **not satisfied merely by calling requestStop**. M must arrange a real low-level callback of admitOriginalWriterCommandLocked in BOTH Bridge::Command constructor and Bridge::StateMessage constructor UNDER THE SAME ORIGINAL mutex, prior to closeStatePacketLocked/begin_batch/send_data and StateMessage's openStatePacketLocked/syncDataQueue/push. Rejected original commands/state setters must return a real failure before writing, not silently disappear or throw exceptions across a game D3D9 ABI boundary. The S2 gate exposes the admission decision only; it does not install those two interceptors yet.

In Stopped phase all original writers are rejected except the one authentic same source original 0xfffc Reset Command whose UID and source ordinal are captured at actual writer allocation. Its real destructor must call noteActualResetOfferPublishedLocked using the actual incremented old UID, after original FIFO enqueue, and then release the Writer mutex BEFORE waiting on Host's original UID-correlated Bridge_Response. A Host wait under that mutex is forbidden.

Only old S_OK+matching fully consumed 72B Reset Accept with exact old UID, challenge, Host device, session, stream, old epoch and old+1 epoch transitions to VerifiedHostDetached. Host independently proves original queue HEAD, all UploadPool loans returned, old S3 ledger and COM pins/Release callbacks gone; this S2 source-only module does not assert those Host facts.

disarmAfterVerifiedDrain rechecks source table quiescence and the true source Writer UID under the original mutex; calls M's actual existing Runtime::disarmAfterQuiescence WITHOUT locking the mutex recursively. Only after that may one original normal Backend Reset/ResetEx be sent. Its original UID-correlated backend result must genuinely succeed and its Reply must be consumed before the old device transitions to LegacySafe. Any late ACK, wrong ordinal, Host S_FALSE/BUSY, duplicate 0xfffc, queued source Set*/Draw, timeout, invalid source token or backend failure is terminal; never auto retry or auto rearm the old epoch.

## Native CI and exact limits

tests/ipc-3.0/direct-span/m105_s2_original_reset_writer_fence_fixture.cpp exercises the actual M Reset wire and actual M source receipt table. A deterministic **synthetic** original Bridge writer exposes a real std::mutex, original UID and frame ordinal, pending state flush, and concurrency. Twelve threads alternate original Command/State attempts after STOP, and all must fail without advancing UID or ordinal. Tests check live token/retiring tombstone BUSY, pending state packet with independent UID/ordinal, single 0xfffc, positive old Host ACK then exactly one Backend Reset, refused/stale/wrong-UID/challenge/epoch/ordinal ACKs, lost Reply, and failure recovery. Windows MSVC x86/x64 and Linux strict compiler workflows source-lock the two real M headers.

Result is **M-importable S2 source module and offline evidence**, NOT a real original game Command/StateMessage hook, not a Host pool COM proof, not an executable player Reset fix, not visual display success or FPS/P99. The native fixture prints game_constructor_hook_installed=0 host_s3_pool_drain_game_proven=0 to ensure this limitation remains machine-visible.

The remaining owner integration: M must connect BOTH real constructor admission paths, implement gracefully failed original game API calls before mutation, same-FIFO 0xfffc Command destructor and verified exact UID response, real S3/Host old-epoch detach, real backend Reset and post-reset legacy or new-epoch handshake. S1/S4 independently own still-static displayed pixels before Reset. Mode1/2, FPS, M106 and stable release remain frozen.

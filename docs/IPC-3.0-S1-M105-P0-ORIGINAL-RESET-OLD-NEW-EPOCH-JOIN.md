# S1 M105 P0 — original Reset old implicit COM to new Link/Present join

## Purpose

S1 #128 proved the real LDB SwapchainReferences COM ownership model. S1 #130 and M #131 compiled the production Host64 implicit COM Release-and-map-erase observer together with the original 0xfffc Reset canary. M #129 separately proved that an actual official DXVK261 backend Reset failure keeps the x86 writer sealed. **None of those independent tests establishes a successful player-game Reset and new on-screen frames.**

This branch introduces one bounded **read-only evidence join**, with no game source patch, new COM call, original IPC, native renderer rebuild or extra game archive.

## M-owned input

The CLI scripts/s1_m105_p0_reset_epoch_log_join.py accepts:

- --client ORIGINAL_CLIENT32.log
- --host ORIGINAL_HOST64.log
- --capture M_CAPTURE.json
- --out OUTPUT.json (optional; new file only)

M_CAPTURE.json has schema ldb.s1.m105.p0.original-reset-epoch-capture.v1 and requires same_launch_checked_by_m=true, plus client_log_sha256, host_log_sha256, client_binary_sha256, host_binary_sha256, dxvk261_binary_sha256 and launch_receipt_sha256 as 64 lowercase hex digests. The tool verifies **actual log contents** against the two log digests. The binary and launch receipt digests are **assertions supplied by M, not independently authenticated** by this parser. It never prints the raw x86 UIDs, COM pointers, HWNDs, session names, log lines or raw file paths in its result.

## Same-session evidence gates

1. Require ONE original Host64 0xfffc implicit COM snapshot with state=2 (AllObservedOldReferencesRetired), original_link_seen=1, at least two links and matching actual owned releases, and live_chain=live_backbuffer=live_depth=0. This covers only OBSERVED implicit refs, not all host COM.
2. Require the true original Host64 canary PRE with frame=stop=pool=enabled=1 and preflight=7, followed by POST accepted=detached=1, followed by the original backend Reset/ResetEx result HRESULT 0. Source x86 Client must have exactly one successful M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED branch with the same method. That marker means the original validated-ACK branch was reached, **not independent proof of the 72-byte ACK UID/challenge bytes**.
3. Original Client32 requires one old and one new LinkSwapchain source UID on opposite sides of its Reset drain marker. The new UID must be different and monotonic. Require sampled original Client SwapChain Present on both sides.
4. The real original Host64 production map must have an authenticated Link before 0xfffc for the old Client UID, and an authenticated Link after backend Reset for the new Client UID. All observed map-match, chain-match, owner-match and link_seen flags must be true.
5. The new Host map must precede actual Host SwapChain Present ENTER/RETURN (HRESULT S_OK), with the Host original FIFO Present UID matching one genuinely emitted by the Client after the successful source drain. **Never equate Client/Host local sample counts or cross-process timestamps.**

All critical markers must parse without malformed or duplicate records. Reused UID, mismatched links, missing old refs, missing STOP/Pool/S3, rejected finalizer, backend failure, missing new Link, duplicated local sample count or Host Present failure means NOT ATTESTED. One Reset only; no multi-reset evidence is accepted.

The only successful assessment is ONE_LAUNCH_SOURCE_LOG_COHERENT_REQUIRES_M_INDEPENDENT_ATTESTATION. It is **not** a game success verdict and has fixed negative fields for physical DWM frames, complete host COM inventory, independently authenticated player launch, independent ACK UID/challenge proof, positive Reset authorization and FPS eligibility.

## Found limitation in merged Host64 trace

The S1 #130 ActualHostReaderTrace class exposes advanceAfterIndependentlyVerifiedBackendReset(), but the current **production original Host staging never invokes it**. Thus the cumulative old implicit reference metadata ledger is not genuinely rearmed on a successful backend Reset and may classify a later second LinkSwapchain as poisoned. This is **not evidence of a real COM leak**. The current join therefore uses the independently sourced new Client UID and real Host production map after Reset to verify the new chain, and refuses multiple Reset cycles. Re-arm cannot occur based on Host backend S_OK alone, because the Host cannot prove that the x86 Client consumed the 72-byte ACK.

M owns any later two-phase epoch lifecycle change or true positive Reset admission. S4 independently checks physically changing displayed game frames. User replay, Mode1/2, M106, FPS measurements, stable v1.3.8/M100 changes and game ZIP packaging are **out of scope**.

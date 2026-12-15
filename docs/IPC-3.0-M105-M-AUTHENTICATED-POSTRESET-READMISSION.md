# M105 M — authenticated post-Reset new-epoch admission kernel (unwired)

**Status:** new source/Host admission state machines and native negative tests. NO actual C53 game Client32/Host64 integration, no new 0xfffd packet sent by game, no authorized new V2 Draw, no user test package. Experimental branch only; stable v1.3.8 and M100 unchanged.

## Why the current original game fails to exercise Mode1/2 after Reset

The actual original `0xfffc` Reset drain ACK is authenticated against the original Client Writer UID and old HostKey by `requestResetDrainOnOriginalQueue`, and the real backend Reset can return S_OK. Nevertheless `originalBackendResetFinishSource()` correctly disarms old S2 receipt authority, clears Host identity, resets drawMode to 0; the single successful CreateDevice hook guarded by `originalGameCreateAttempted` never sends a new `0xfffd` post-Reset. A config file Mode2 is **not** evidence of a post-reset typed Draw.

## New contract

`m105_m_postreset_rearm_gate.h` introduces portable, bounded, allocation-free ClientRearmGate and HostRearmGate. They do not independently trust a wire or generate a resource token. Both require sequential explicit evidence; any invalid transition enters terminal Poisoned.

**Client:** true old original UID72 + challenge ACK and `nextEpoch=old+1` → backend S_OK and genuine original writer reopen + old receipt authority revoked → after real new Client-local implicit SwapChain/RT0/Depth and Link commands, healthy Bridge → new original FIFO `0xfffd` UID/challenge and required exact next epoch → authentic matched Host Accept → fresh nonce, HostDeviceId, S2 arm. Until final Accept, no new typed V2 permission.

**Host:** real original old Owner/S3/COM/loan detach → real backend Reset S_OK → independently observed new mapped original implicit Chain+Backbuffer and unpoisoned shadow → new `0xfffd` for exact x86 device/stream/next epoch → real new Host S3 + official DXVK261 module verified, original ACK built. It will not consider an old epoch or merely a config Mode2 valid.

The above state machines are *additional necessary conditions*, NOT replacements for existing `ldb_m105_reset::verifyAccept`, actual `DeviceBridge` writer mutex, `m105CommitSourceArmAtOriginalWriterFence`, original Host COM preflight, S3 generation checks, S1 true map matching or S4 displayed-frame check.

## Next production wiring, intentionally not claimed here

1. Extend original x86 Reset drain return to retain only verified `nextEpoch` and exact previous device key after `verifyAccept` (including early quiescent disarm case); poison on ambiguous ACK.
2. After the **actual** Reset/ResetEx backend UID result and successful post-rebuild Client Ready fence, issue one new 0xfffd via same existing C53 writer. No synthetic test-host or second queue; new challenge and actual original command UID/ordinal. Maintain old source blocked until legitimate new auth. Do not treat the pre-Ready diagnostic event as ClientState Ready.
3. Host must tie its pending epoch to the actual old 0xfffc finalizer, exact backend S_OK and genuine new implicit mappings. Re-enter original S3 verified Host and DXVK261 V2 binding only after those facts. If failed after new Host install but before x86 ACK, stop device; never fallback and possibly double-execute.
4. Source S2 receipts only register **new** confirmed Create responses. Separate pre/post Reset mode counts and differentiate Client published, Host Accepted and *actual* official261 public Draw completed, plus S4 physical moving pixels.
5. Verify actual original Win32 Client32 + Win64 Host64 native compilation and failing source mutations, then only M creates ONE default-OFF test ZIP with hash, rollback and CI reference. No user performance comparison before postreset V2 proof.

CI is a native **admission contract** and genuine source anchor check only; neither job launches original C53 runtime, authenticates an actual new game ACK or demonstrates performance.

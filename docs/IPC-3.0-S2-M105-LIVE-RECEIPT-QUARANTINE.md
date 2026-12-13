# S2 M105 P0 — Live Resource Receipts Reset Quarantine (source-only)

## Source and scope

Base: M #76 source `24b029ab2aab0ec11919c8addea90d67b26fbcb4`. This is **S2 source-side prototype only**, not imported into game Reset/ResetEx, and does not grant a Host `0xfffc` ACK. Default shipping paths unchanged.

Original `Receipts::quiescent()` rejects all active VB/IB/Tex registrations, so it can never admit a Reset while any bridge token is alive. This is not proof that such live resources exist in the observed frozen game; only a source-level reachable blocker.

The new opt-in `freezeForHostEpochRevocation` makes the *source-side registration authority* unavailable under the original writer mutex **after** the single real source STOP. It accepts active receipts but refuses pending unacknowledged Retire tombstones. It does **not** clear the entries, release any game-held COM object, return an UploadPool loan or tell Host to ACK.

## Required exact ordering (M owns actual callsites)

1. Install/verify source gates in **all four** actual C53 publishers: original Command constructor, M101 Typed, M105 Direct, and direct `submitNativeScalar`. The source audit needs four separate positive observations; the older audit's 3/3 is insufficient. Under the *same original writer mutex*, STOP publication, seal/flush pending old original bytes, and prove no outstanding ordinary response/Retire tombstone. Native UID/ordinal must come from original source; there is NO second queue.
2. With verified same-source identity, call `freezeForHostEpochRevocation(id, lockHeld=true, allPublishersStopped=true)`. A caller bool is not proof: only checked source callsites plus Host-observable FIFO frontier make it meaningful. Frozen receipts retain all entries and deny every lookup, Create and Retire path, including late replies.
3. The only next original FIFO request is one `0xfffc` 72B Offer with exact authentic UID/ordinal, key/session/epoch/challenge. Host must independently verify source STOP linked to this session and original reader/head, then older Host FIFO work, shared original UploadPool lease/reader refs, S3 pins/COM pending callbacks, and ledger. S3 owns Host registered-token authority revocation: **drop only the bridge's additional registration/pins, not game-owned D3D9 COM references**. This requires pool classification and source device reference lifetime audit, especially Managed versus Default pool; a Release of COM just because its token was revoked is forbidden.
4. Only after Host independently proves the one-way revocation and returns authentic `S_OK` for the original `0xfffc` UID may Client call `acknowledgeHostEpochRevocation(id,true,true)`. A copied ACK or local resource count is not enough. `quiescent()` remains false while old registrations are quarantined; M must explicitly replace its old all-empty precondition with validated freeze + ordered Host authority revocation. Do not change Host refusal to true before that proof.
5. The old backend D3D9 Reset/ResetEx occurs **exactly once**, while every other Client publisher remains sealed (`BackendResetOnly` phase from S4/M). An authenticated matching backend S_OK and true same original writer lock allow `finishAfterBackendReset` to clear the old source token cache. Only then may next epoch re-register surviving game-managed resources with fresh Host-issued token generation. Failed/ambiguous Reset must keep quarantine and fail the device; no retry or old token resurrection.

## Invariants and negative cases

- Live source VB, IB and Tex all remain registered while frozen; lookups are denied and no COM release is attempted.
- Wrong original device, session or epoch rejects Host-revocation completion. Unauthenticated ACK and failed backend Reset cannot finalize.
- Pending retire tombstones stop quarantine; never convert their unconsumed ACK to an invented success.
- Calling legacy `Receipts::reset()` while quarantined does nothing; prevents accidental re-enablement via legacy cleanup. **Even an empty-but-frozen receipt table must report `quiescent()==false`**, otherwise the preexisting `disarmAfterQuiescence()` can accidentally bypass the authenticated Host revocation and backend Reset handoff.
- No automatic remap of Managed resources. Source D3DPOOL metadata is not represented by the existing ResourceToken. S3/M must inventory actual creation usage and decide which object survives according to D3D9 semantics, rather than infer pool from VB/IB/Texture kind.
- Positive Host source-stop witness remains **unproved** until M receives independently checked same-session original FIFO publication frontier. A wire claim from Client cannot authenticate itself. We do NOT propose changing shared M100 ABI, claiming real-game pixels or FPS.

## Build evidence

`experiments/ipc-3.0/direct-span/m105_source_resource_receipts_fixture.cpp` exercises original typed mapper, live tokens, failed ACK, pending retire, late API changes, and failure staying quarantined. Dedicated Windows/Linux CI: `.github/workflows/s2-m105-live-resource-quarantine.yml`. This standalone test is source authority logic only: **no actual COM reference count, Host ledger, original x86→x64 runtime or game Reset** is tested in it.

## M merge requirements

Do not cherry-pick this receipt header alone: integrate with the actual source STOP + Host positive revocation logic, M original `m105SealOriginalWriterForReset` and disarm callsites, and S3 Host owned lifetime handling. The old `sourceReceiptsEmpty` seal argument and `disarmAfterQuiescence()` are still strict and will reject live tokens; this prototype intentionally does not bypass them without a true Host-sided protocol and safe resource reference classification. Source-only draft, default OFF, no player package.

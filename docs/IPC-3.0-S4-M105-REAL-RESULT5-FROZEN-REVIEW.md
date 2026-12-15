# S4 M105 original Mode0 frozen second-Offer independent negative admission

Central #29 newest observed user game session (2026-12-15 UTC), after M #181 unified C53 x86 Client32 + Host64 + official DXVK261 candidate: original backend Reset returned S_OK; original Client old epoch drained; real next `0xfffd` UID **30290** (expected epoch 2) returned Host preflight result **5**, `MissingRealBackendOrMappedImplicit`. Original Client next rearm `verified=0`; the user **observed a frozen screen**. Host earlier Present S_OK cannot establish changed DWM pixels. No Mode1/Mode2 or performance evidence; the observed late game-exit AV is not assigned causality from this sequence.

## This module's scope

`scripts/s4_m105_real_game_result5_evidence.py` is a **private local offline evidence-admission helper**. It never installs a player DLL, logs per Draw, touches Host lifecycle, opens a network connection, creates new GPU work, or asks for a duplicate game test. It only parses the already archived *original* same-run Client and Host logs supplied by the user **locally**. Do not upload private full logs, local paths, or exception stacks to public GitHub issues.

To review existing raw evidence, create a separate local receipt with schema `ldb.s4.m105.real-postreset-result5-input.v1`, and original raw Client/Host SHA256 digests plus `field_session_kind=actual_original_game_Mode0`, `mode=0`, `next_offer_uid=30290`, `reset_api=Reset`, `backend_reset_succeeded=true`, `present_s_ok_before_reset=true`, `user_observed_frozen=true`, `user_observed_motion_after_reset=false`. **All asserted fields outside parsed marker text remain reporter assertions until independently checked against other original source witnesses.**

`python scripts/s4_m105_real_game_result5_evidence.py --receipt field.json --client-log bridge-client.log --host-log bridge-host-x64.log --out local-S4-result5.json`

The exact native Host `M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY` log must contain result=5, real_original_uid and expected_epoch=2, original_host_new_S3=0, fresh_0xfffd_ACK=0, pixels=0. The exact native Client `M105_M_REAL_CLIENT32_NEXT_FFFD_REARM` marker must have verified=0. Duplicate markers, wrong UID, fake Host ACK, accepted Client rearm, mismatch of original raw bytes vs receipt SHA and contradictory visible-motion declarations all fail closed. Do not use S4-only synthetic tests as physical field evidence.

## Next M #184 forensic diagnostic (only if it actually exists in a later source build)

Two new *bounded* Host markers `M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT` and `M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION` subdivide result=5. Earlier field ZIP **predates the later #184 diagnostics**, so both must remain `null`/`NOT_OBSERVED`, not invented from a future source. The root result source map is -1 not reached, 0 matched, 1 BadShape, 2 UnexpectedOwnedCount, 3 MissingMap, 4 MapIdentityChanged, 5 MissingOrWrongOwnedReference. An observed extra global owned count may support a concrete M/S1/S3 hypothesis but is not a proven causal root without actual same-source evidence; never weaken the Host veto based on guessed counts.

The output hard-codes `specific_subpredicate_root_cause_proven=false`, `visual_content_independently_captured=false`, `api_present_s_ok_proves_displayed_pixels=false`, `mode1_allowed=false`, `mode2_allowed=false` and `fps_comparison_allowed=false`. Once M provides new differentiated evidence and true full C53 dual-PE lab CI for a substantive fix, S4 can independently re-assess, avoiding another blind local trial.

New S4 branch is separated from previously merged PR #148 Mode0/2 ABBA performance review. That machinery is intentionally **not** run until actual Mode2 correctness and changed displayed pixels have been accepted by the central dispatcher.

## M #184 new root-scope detail, distinct from strict result=2

After M #184 integrated S1's existing bounded rejection-only classifier (source commit `fae2707`), a **future** actual Host same-UID `M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE` event may contain `shape_valid`, `inventory_complete`, `root_matches`, `root_map_missing`, `root_map_changed`, `root_owned_wrong`, `current_chain_child_matches`, `current_chain_child_wrong`, `extra_unscoped`, `extra_other_owner`, and `no_gate_override=1`. S4's parser requires the corresponding true same-UID `ROOT_REJECTION` and checks all counters rather than treating this later message as an earlier observation. When no ROOT_SCOPE appears in the archived original session, the output is **null**.

**Source-based distinction:** `root_result=2` is `UnexpectedOwnedCount` on the **global** `SwapchainReferences` inventory, which also holds extra swapchain roots and per-chain child references. The strict verifier stops before checking individual required roots. An eventual `root_matches=3` with `current_chain_child_matches=1` would show three source-declared matches and an additional candidate child in the bounded diagnostic, but is still not authentic observed game data or permission to remove the original global veto. `inventory_complete=0` means the visitor could not enumerate all owned records; S4 does not infer total map counts. Parent handle equality is not device/epoch proof; display pixels and the cause of the user's frozen screen remain unproven.

The first field archive predates these two Host diagnostics. CI uses only synthetic marker strings and tests no actual source-observed extras. M should first finish native integration and source-specific rejection analysis; S4 will reassess without prompting another blind trial.

## Field-confirmed global-four child scope and M #189 narrow candidate acceptance

Central #29 reports a **second genuine private Mode0 field session** at original UID **30365** (epoch 2): original new implicit root candidates 3, root map matches 3, missing/changed/owned-wrong 0, exactly one current-chain-mapped child, global owned count 4, strict verifier \`root_result=2\`, composite result5, Client \`verified=0\`. This pins the exact original **next-Offer rejection condition** in that field session; it does NOT prove the time at which actual DWM image stopped changing or explain all earlier freezes.

M [Draft #189](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/189) implements a narrow *real Host* path: only global count 4, all three specific root identities verified, one current-chain child matched by handle/COM identity, bounded inventory complete, no foreign/unscoped/missing/wrong map. The same child witness is revalidated between S1 PREPARE and PROMOTE; child replacement, removal, addition, ownership drift, or repeated Reset with residual refs fail closed. Strict original verify still rejects other shapes and previous global-empty old drain remains. Source-native MSVC/compiled artifact success remains separate from an approved real game result.

New independent S4 **conditional** parser \`scripts/s4_m105_current_child_admission_review.py\` examines original *private* Client/Host logs and their SHA256 receipt, using the source \`M105_M_GAME_HOST_NEXT_FFFD_CURRENT_CHILD_ADMITTED\` marker. Expected same UID \`ROOT_REJECTION\` still has \`root_result=2,owned_count=4\` because that is the **strict** (pre-exception) outcome. The new Host marker \`roots=3 children=1 old_drain_required=1 ack=0 pixels=0\` and the eventual source preflight \`result=6 eligible_for_future_COM_promotion=1\` are **candidate-only**. It explicitly disallows inferring installed new Host S3, authenticated 80B ACK, original Client rearm success, changed screen pixels or Mode1/2/FPS. Any unrelated UID, duplicate marker, incomplete source inventory or claimed preflight ACK fails closed.

Use only once the actual new M source was approved and genuine original logs exist; never construct the new markers from the older result5 archive. The local receipt schema is \`ldb.s4.m105.current-child-admission-input.v1\`, with actual original-game Mode0, \`next_offer_uid\`, \`client_log_sha256\`, \`host_log_sha256\`. Usage:

\`python scripts/s4_m105_current_child_admission_review.py --receipt actual-field-receipt.json --client-log actual-client.log --host-log actual-host.log --out private-review.json\`

No raw logs, user filesystem paths or exception stacks belong in the public GitHub issue. This module does not trigger a new game test; central approval and M one-archive ownership remain prerequisites. S4 retains displayed-frame verification independent of Host backend/Present S_OK.

# S4 IPC1 #108 — original NVIDIA reverse-response UID semantics and staged S2 callsite admission

Source under independent review: S2 #109 prepared from pinned branch `0130477092f011aa29050a840c7e9cea6e0664ee`, original NVIDIA `dxvk-remix@9aa74f8dfad2188efbd0f717c64d9f8fa909787e`. This is an incremental gate over already-green compiled PE and real S3 original two-process ring/credit tests, not a game certification.

## Source-exact conditional UID hazard

S3 #112 [native positive/negative CI #49238171682](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49238171682) executes **verbatim original** `Bridge::waitForCommand` (original method SHA256 `a4021c188f0c37ec4e68b7d49e8498832570b79c9e146d30bc0f3ba17be71ee5`) on real independent x86 Client reader vs x64 Host original Command ctor/inline payload/destructor true reverse channel. Its original specific-command `Bridge_Response` with mismatched pHandle UID is preserved + times out; a matched UID then succeeds. Original `Bridge_Any` with `verifyUID=true` can short-circuit command matching and return success on **wrong UID**. This is a conditional hazard, not proof game reached that call path.

## S4 independent prepared Client/Host static callsite audit

`scripts/s4_ipc1_original_reply_uid_callsite_gate.py` inspects final **S2 prepared working source**, scanning explicit `waitForCommand` callsites with a balanced-argument parser (multiline/nested timeout calls). It separates:
- **Explicit authenticated response waits:** `Bridge_Response` with exactly stated `verifyUID=true` and an actual fifth UID argument.
- **Unsafe/needs review:** `Bridge_Any` used in an attempted UID-authenticated five-argument wait; response wait without a clear, explicit matching UID.
- **Non-authentication uses:** `Bridge_Any` Host general module command receive (three arguments), bootstrap `Bridge_Ack` with no per-command UID, and Host wait function declarations. Those must **never be mislabeled as a matching authenticated reverse ACK**, but are not themselves evidence of a wrong UID matching response bypass.

Actual initially conservative fail-closed source scan saw nine `waitForCommand` occurrences, one `Bridge_Any` general receive in `bridge/src/server/module_processing.cpp`, and shorter Host bootstrap/function calls; after classification those are non-authenticated controls, not positive UID validation. Specific `Bridge_Response` calls in the prepared Client use explicit `verifyUID=true,currentUID`. This does not establish actual linked client/host handshake, source identity of the preceding SYN, or installed game progress. Earlier unclassified CI is intentionally RED as the scanner prevented false promotion; newer classifier distinguishes genuine bypass-risk from benign non-auth callsites.

The workflow `.github/workflows/ipc1-s4-reply-uid-callsites.yml` checks out **actual pinned S2 adapter source and original NVIDIA** on Ubuntu/Windows, reruns S2 actual preparation+outer staging, scans the poststaged Client/Host files, saves a machine-readable JSON of exact path/line/command/UID semantics, and runs parser adversarial tests. No synthetic green Game/FPS/Reset or player build.

## Release and A/B gate

S2 current native Windows x86 DLL + x64 Host have been built and loaded in separate OS process negatives, but full `Bridge_Syn→Bridge_Ack→Bridge_Continue` same real GUID+UID attached to actual S2 linked pair remains missing. S3 source-exact positive/negative sidecars are separate. The independent S4 verdict `STATIC_RESPONSE_UID_CALLSITES_VERIFIED_BOOTSTRAP_UNVERIFIED` means no unreviewed static `Bridge_Any` UID bypass in those audited poststaged calls, **not** runtime authorization. Combine with S3 original `syncDataQueue` old-blob overwrite expected-negative and true game visible display only after M/S2 authorizes a unified run. Default OFF, no high-pressure A/B, stable v1.3.8/M100 and M105 frozen-screen P0 unchanged.


## Verified actual poststaged source verdict (both platforms)

[CI #49241731489 Windows+Ubuntu TERMINAL 2/2 SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49241731489), exact pinned S2 source `0130477092f011aa29050a840c7e9cea6e0664ee`, S2 stage script Git blob `80041ad81757423ccb04d8e5905f6c3ff6357189`. Nine candidate occurrences inspected after S2 actual prepare and stage: **five** explicit `Commands::Bridge_Response,...,true,currentUID` source wait callsites (Client device Reset, CreateDevice, module, surfacebuffer, swapchain); one `Bridge_Ack` 2-arg bootstrap; one server `Bridge_Syn` 2-arg setup; one server source `waitForCommand` declaration; **one original Host module `Bridge_Any` 3-arg general message receive**, NOT an authenticated response. There are **zero static `Bridge_Any` five-argument UID authenticated response waits and zero ambiguous `Bridge_Response` arguments** in this S2 stage. The resulting verdict `STATIC_RESPONSE_UID_CALLSITES_VERIFIED_BOOTSTRAP_UNVERIFIED` preserves unverified actual bootstrap/GUID/session and runtime UID authority.

Initial conservative CI intentionally flagged all `Bridge_Any` and shorter waits as unreviewed. The audit distinguished genuine Host generic ingress from authenticated response waits, kept a negative test that rejects `Bridge_Any` with explicit `verifyUID=true`, and closed only this static source-level gate. S3's real x86↔x64 wrong-UID `Bridge_Any` bypass remains a proven conditional original-source risk for *future changed callsites*, not a currently confirmed S2 callsite exploitation. No linked original S2 DLL SYN/Ack/Continue test, game, pixels, high-pressure A/B or release implied.

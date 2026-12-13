# S4 independent M105 original-PSCS production gate — 2026-12-12

Status: **PRE-GAME INTEGRATION AUDIT; no actual-game performance conclusion**.

Source reviewed: M Draft PR #72, head `ef0cf6d823cd371bd90448775e5fd5e783e420a0` (read-only), including:
- `experiments/ipc-3.0/direct-span/m105_original_bridge_client_methods.inl`
- `experiments/ipc-3.0/direct-span/m105_pscs_original_uid_receipt.h`
- `experiments/ipc-3.0/direct-span/m105_host_original_queue_dxvk_dispatch.h`
- M #20 progress through 2026-12-13 00:04 UTC.

This review does **not** modify M-owned bridge source, wire ABI, M90/M99, release or the user's game. The checks below are integration acceptance requirements, not claims that the runtime already passes them. S4 only independently reviews original raw evidence and does not request a separate player build.

## 1. Independently observed static invariants

1. M105 experimental client call path allocates `s_cmdUID` and `s_cmdCounter` while holding the existing original writer mutex. The current source stages UIDs contiguously within a proposed block; preserve gaps **between** original blocks and earlier legacy commands; do not infer UID from `firstSequence` at the Host.
2. A 64-byte source envelope plus `4*N` original UIDs occupies the **same original UploadPool lease** as the unmodified M100 block, and original queue descriptor is one Upload marker. Original physical capacity and slot/generation must bound the loan.
3. The Host-local dispatch compares origin and M100 header session/stream/epoch/lease/block/first-sequence/count/capability, hands the original-lease UID oracle to DXVK V2, and returns without creating a second queue/credit. An in-process synchronous callback is mandatory; `finishRead` must occur **after** V2 completes all CPU use of borrowed bytes.
4. DXVK's CPU Pin lifetime is distinct from GPU completion. No GPU object may be destroyed while referenced by pending graphics execution.
5. S4's M104 phase-2 reviewer already includes five isolated comparisons, fail-closed Host zero body-scan/snapshot/scalar-replay and internal DXVK zero public Set/Draw gates (S4 PR #25, CI #49037694649 SUCCESS).

The above describes SOURCE structure and existing fixture tests, **not live-game execution**.

## 2. Mandatory ordered acceptance cases for M105/M106

| ID | Original-source input | Acceptance evidence / failure boundary | Current status |
| --- | --- | --- | --- |
| P0 | First native-format block at original FIFO `seq0` and `UID0`, no synthetic priming | Source-authored UID 0 is not translated, shifted or discarded; source/Host same original FIFO sequence. Existing CI #49043554106 was pending in the latest M comment. | UNVERIFIED IN THIS REVIEW |
| P1 | Legacy Native before M100, after M100, and between two M100 blocks | Exact original UID order, native-visible reply and original credit wake-ups; no callback reentrance overtakes FIFO | GAME UNKNOWN |
| P2 | Direct batch with 1/2/4/8 draws and allowed UID gaps against previously queued original calls | Record `ordinal→original UID` receipt from original writer mutex; *not* `firstSequence+i` substitute for source UID | GAME UNKNOWN |
| P3 | Writer append/capacity failure before publication | No valid descriptor and no leaked pool credit; original UID/counter state remains coherent; failure wakes waiting peers under original contract | GAME UNKNOWN |
| P4 | Publication succeeds but subsequent step fails | No second publish/replay; original queue transitions to fault/stop, not speculative scalar fallback | GAME UNKNOWN |
| P5 | Host invalid envelope, forged recomputed FNV, wrong UID, epoch, lease, slot generation, length or tail | Rejection before S3 Pin/Set/Draw; exactly one reject/credit disposition; no duplicate ACK or silent V1 downgrade | GAME UNKNOWN |
| P6 | S3 create/replace/retire, identical token reused across epoch/Reset, wrong COM device/kind, in-flight Pin during retire | Verified original control-command order, correct strong Pin ownership and cleanup, stale token rejected | GAME UNKNOWN |
| P7 | Query/StateBlock/Lock/Unlock/Present/Reset, device-loss and required synchronous HRESULT reply amid direct blocks | Forced ordered boundary; original return/reply semantics, no unknown-result replay | GAME UNKNOWN |
| P8 | Receiver throws, process disconnects, Reset races, or original UploadPool loan is revoked | Exactly once original lease completion or explicit fault; no UAF, double release, hung original waiter or invented GPU completion | GAME UNKNOWN |
| P9 | Fully equal rendered state+pixels+original UID/replies in actual loaded original game DLL/Host/official DXVK261 | Independently attributed process/DLL SHA, original queue traces, tested displayed-frame provenance | GAME UNKNOWN |
| P10 | A, C+v5, PUBLIC, INTERNAL and one-variable S2/S3 comparisons, matching batch histogram | Per-1000-Draw exclusive CPU, queue/wait/VA, real scene-specific batch distribution, physical displayed P99/ETW loss; calibrated noise | GAME UNKNOWN |

**No blanket PASS** based on the experimental macro's source compilation, raw fixture pass, synthetic UID receipt or a DXVK raster test alone.

## 3. Source-specific follow-up probes

- The reviewed `m105SubmitOriginalDirect` source currently contains a guard `if(!originalBlock || originalBlock==UINT64_MAX)` for the first original FIFO sequence, while the M update reports a staging-only seq0 experiment. Verify **the exact prepared build/source SHA and entry compiled** before accepting P0. Do not silently normalize source-native seq0 to seq1; preserve both direct-first and legacy-first cases.
- The same function captures `uidStart` once and generates `uidStart+i` while holding the writer mutex. That is a valid same-block contiguous allocation for this proposed batch, but proof must link it to the **actual intercepted D3D9 calls**, not fabricated test calls; original mixed Native replies, gaps, and barriers remain separate obligations.
- The real Host callback path sets `s_readActive` false before `receive(borrowed)`; verify ownership, fault handling and exactly-one `m105FinishOriginal` or `m105RejectOriginal` across thrown receiver and invalid lease. Source review alone does not prove no hang.
- Resource registration at original creation/replace/destroy/Reset remains outside the provided Host-local DXVK adapter; source compile or S3 stand-alone COM attestation cannot establish production resource parity.
- If the M-owned source changes after this review, re-pin exact code SHA and rerun P0–P10 evidence review. A future CI green on a different commit is not proof for the code reviewed here.

## 4. S4 go/no-go at this checkpoint

**GO**: Continue independent S4 offline audit, frozen phase-2 measurement protocol and M-owned original game integration. Latest evidence is a genuine original-source, opt-in interprocess fixture plus real official DXVK raster fixtures.

**HOLD**: M106 user test/package until original game D3D9 callsites, resource lifecycle, Host automatic dispatch, ordered sync replies/Reset and source-authorized UID parity all pass on one locked candidate.

**UNKNOWN**: Actual high-pressure whole-chain saved CPU, actual draw batch distribution, physically displayed P99, long frames >50ms/min, input latency and x86 virtual-address regressions. Do not fill these from FPS screenshots or synthetic fixtures.

References: [central #29](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/29), [S4 #24](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24), [M #20](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/20), [M PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72), [S4 PR #25](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/25).

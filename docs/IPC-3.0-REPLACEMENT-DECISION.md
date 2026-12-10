# PSCS replacement decision — Candidate 08

Candidate 07 [CI 48493639564](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48493639564) compiled and completed matched performance tests, but failed Full IPC regression at C1 x86-to-x64 stream, "RPC wait". Root cause is not established. C8 paired direct/interleaved speedup state 1.239/1.085x, mixed scalar 1.132/1.052x. Do not integrate Candidate 07 or stack it with Candidate 06. Incremental producer-only migration has not approached the mission.

## Revised primary route (2026-12-09)

Replace the middle transport on BOTH ends. Existing LDB is the behavioral reference, not the required implementation. Retain D3D9 wrapper/resource-state semantics and actual x64 D3D9/DXVK execution. Retain existing UploadPool until a measured alternative wins; Candidates 02/03 showed why. Reuse only low-level OS mapping, wake and bounded credits from the existing Channel: do not route new forward or reverse records through generic Encoder/Writer/Reader, Command, or MessageQueue. Keep production untouched until measured.

Candidate 08 introduces a separate header (16 bytes: native opcode, class, UID, object, byte length) and variable-width inline records, max 256 bytes; no dummy envelope opcode or duplicated logical header. One sequence and one ordered command lane; external descriptor, generic scalar body and control records share that lane, and force publication. Reverse responses use the same new core in the hybrid fixture. Per-block publication, checked variable length consumption, credit only after complete handler consumption, explicit lazy deadline flush, peer close/fault checks. Existing lease ownership stays in the payload plane. No extra shared mappings compared with the Candidate 05 fixture. No DXVK fork. Protocol identity is isolated. Explicitly single-owner; multi-caller submission protected by existing test mutex or experimental gate, not claimed lock-free. Faulting a bad later record does not roll back earlier valid records.

## Gates

- Contract fixture: 2-slot wrap, mixed record lengths, forced generic/control boundaries, zero-body records, malformed block rejection before dispatch/credit.
- Windows x86-to-x64 and Linux x64-to-x64 hybrid tests, same logical workload as Candidate 05 (168 samples/platform), now both directions use the new core. Synthetic controls serialize replies within owner gate; not concurrent real production replies.
- Native matched production scalar comparison, C1/C8/C32 (144 samples), same logical opcode/object/UID and scalar fields as Candidate 04. Includes lazy deadline check, lock vs explicit SPSC. Matching command mapping geometry, not full production total mappings; separate candidate lacks real generic API adapter and reverse/upload functionality in this particular scalar comparison.
- Next build an adapter that directly dispatches known D3D9 handlers from the block and implements general parameter/lease/reply/lifecycle contracts, then compare with real production mixed workload. Avoid recreating per-command lifecycle under a different name. Actual D3D9 dispatch and complete ABI are not implemented in this commit; no game build or AV result. Failures block promotion. Target remains removal of material IPC stalls, not a cosmetic 10x scalar-only benchmark. No automatic merge.

Design decision: no further incremental Candidate 06/07 tuning as primary route. Retain old core as reference/fallback only until replacement is qualified. Do not assume tenfold game FPS or fixed single-caller game contract.

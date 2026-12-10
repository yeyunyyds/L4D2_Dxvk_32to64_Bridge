# Candidate 05 — ordered hybrid and multi-caller gate

Candidate 04 [CI 48490490561](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48490490561) succeeded: 144 native Windows paired process samples, actual frozen v1.3.7 Command path versus fixed fixture. Paired median fixed-lock/fixed-SPSC speedup, respectively:

| Workload | C1 | C8 | C32 |
| --- | --- | --- | --- |
| state | 4.105/5.853x | 5.375/11.312x | 6.984/15.699x |
| mixed scalar | 3.841/4.208x | 5.914/11.592x | 6.999/15.392x |

C8 state client complete medians 273.569 vs 24.168 ns/command; client thread cycles 667.412 vs 58.670. Mixed scalar C8 complete medians 303.973 vs 26.668 ns/command; cycles 742.267 vs 65.209. Restricted scalar transport target achieved. This is not a full production protocol replacement or game performance result. Keep Fixed-SPSC as primary candidate. Candidates 02/03 remain rejected.

## New prototype

One authoritative command stream and one sequence number, assigned within the producer ownership gate. Fixed scalar records and external upload descriptors share the same ordered forward stream; external records publish immediately; synchronous controls flush and use a generic reverse reply channel. The Host alone acquires/releases production leases and verifies exact payload and per-caller sequence; no D3D9 execution. End fence confirms all callers' records were consumed and the final block acknowledged. No additional worker copies. All modes use identical mapping budget: 2 MiB upload pool and two 64 x 4 KiB command channels plus their metadata.

Compare explicit single-caller (no lock, never allowed for >1 caller), mutex and atomic ownership gate with 1/2/4 callers. The latter is a bounded-spin/yield experimental gate, not a lock-free multi-producer queue; serializes ownership and holds it through synchronous replies. Does not promise fairness or a safe automatic SPSC transition. The externally fixed caller contract is not established for the game. Record process CPU including every caller, end-to-end wall time, upload/RPC counts, and mapping bytes. 25,001 logical records per caller, 168 samples/platform including warmup. The scalar path includes the end fence; mixed has periodic 1 KiB uploads and control replies. Host time includes startup wait and should not be treated as isolated CPU service latency. No comparison to production yet.

This tests coexistence rather than integrating into game. Still needed: production fast/slow ABI and actual opcode coverage, deadline/idle flush, real multi-thread API contract including concurrent replies, lifecycle/reset/failure regression, representative mixed production comparison, AV and real DXVK. No formal branch or runtime patch modified. If serialization gate materially erodes gains, test actual caller distribution first; do not assume production is single-threaded. No required added mapping beyond this fixture's existing command/reply/upload planes, no AV regression claim.

# IPC 3.0 — P0 audit and P1 candidate 01

Status: source prototype, awaiting native CI evidence. No production integration.

## Existing evidence changes the plan

The repository already contains IPC v2 block transport, shared mappings, bounded credits and wait handshakes. Its documented comparison uses historical v1.2.1 and PR6 baselines, not current v1.3.7 C8. The archived numbers are not a current performance baseline. See [IPC-V2-PERFORMANCE.md](IPC-V2-PERFORMANCE.md). Do not repeat generic block transport or claim a new gain from existing v2 functionality.

The old-layout generator currently assumes protocol 0x00020002 while current transport declares 0x00020004; the P1 workflow deliberately builds the current generic benchmark directly, without that outdated derivation. Existing source is left intact.

## Candidate 01

Use the same v2 Channel, mappings, credit and wake mechanisms in three variants:
- v2-lock: current generic Writer/Reader and a per-call mutex.
- fixed-lock: fixed-stride typed layout with the same mutex obligation.
- fixed-spsc: identical fixed layout, no per-call mutex, strictly single producer.

Fixed record carries opcode, UID, sequence, size, length and payload. It is only a fixture, not the D3D9 protocol. Whole-block bounds proof replaces variable record planning/decoding; data remains valid until the handler completes and the block is acknowledged. All variants retain payload/order checks, bounded storage and completion accounting. Full-payload checks run separately before timing. Same block size, slot count, batch limit and spin policy; record stride differences can change publication count and are reported, not hidden. Both endpoints use a separate protocol identity for the fixed candidate.

The executable does not implement RPC, uploads beyond 256 bytes, multi-producer ordering, actual D3D9 dispatch, reset, or production fault recovery. Do not use it in the game. It exercises ordinary stream wrap, two-slot backpressure, partial final block and 0/16/64/256-byte payloads. No result is a claim about game FPS or AV.

## Next gate

1. Run Windows x86-to-x64 and Linux x64-to-x64 native tests, preserve raw samples.
2. Build a mechanically extracted **v1.3.7 C8** production-equivalent benchmark with actual caller/dispatch boundaries; compare on the same machine and identical workload. Do not use historical A/B as substitutes.
3. If fixed layout is a marginal win, reject it as the main architecture; move to bounded data-plane separation and larger structural changes rather than adding arbitrary workers.
4. Add measured tail latency, fault/cancellation cases, actual API mix, VA accounting and backend comparison before any production integration.

The 10x transport goal and no-material-AV-regression constraints remain unchanged. This commit establishes a testable candidate, not a passed gate.

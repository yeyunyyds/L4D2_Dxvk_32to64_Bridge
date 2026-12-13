# S4 M105 MUP1 versus MUP2 — independently preregistered physical-credit and cost gate

2026-12-13 UTC. Research only; do not modify M100 wire, M-owned MUP1 provenance, main, M90/M99, release, or user's game.

## Original evidence baseline

S2 PR #77 isolated native CPU source comparison (run #49049818650, 7/7 SUCCESS): MUP2 with K16/K64 and 2/4/8 Draw can beat **one-record-per-call MUP1 proxy** on Windows x86, but this is not the original Native+C53 pre-batched path, not actual old PSCS mutex/credit pressure, and not game CPU/FPS/P99. Single-Draw K64 regressed. S1 internal route is a different variable with no established receiver performance gain, and S3 checked registry is a different variable. The main MUP1 public V2 game integration remains P0.

## Source-locked comparison request

M should supply a single binary set (exact original Client/Host/official DXVK261 SHA) built with both opt-in metadata versions. Explicitly negotiate metadata protocol before submitting. For one-variable comparison, keep **public-V2 receiver, original registry, original FIFO, draw/state/input/UID/replies and pixels** equal. V1 and V2 must reject each other's metadata. Record actual game source, device/epoch, original queue/FIFO ownership, full record and physical byte counts, original UploadPool granted capacity, and per-block K and N. If the protocol changes queue publication boundaries, report that difference as a cost, not an invisible constant.

For each block, reviewer enforces:
- MUP1 prefix = 64 + 4N; MUP2 fixed prefix = 64 + 4K, 1 ≤ N ≤ K ≤ 64.
- Exact actual original Pool bytes = sum(prefix + unmodified M100 block bytes); each block must fit its genuine grant.
- Physical FIFO publication count and exactly-once acknowledgement count match actual block count.
- Same input, record layout, UID order, entire pixel/reply digests and identities for both modes.
- Exactly the protocol toggle: no S3 checked nor S1 private path in the MUP1-vs-MUP2 pair.
- CPU from independently measured nonoverlapping Client/Host/DXVK/registry intervals; if any missing or overlapping, report null (not zero). Wall/queue/wait/VA kept separate.
- Do not promote a self-described actual-game origin or hash to independently attested physical evidence.

Example for the **same** six-record, 304-byte M100 golden (one Draw):
MUP1 N=6 physical block 64+4×6+304 = 392 bytes.
MUP2 K64,N6 physical block 64+4×64+304 = 624 bytes, with 232 bytes padding.
The 232 extra bytes are a real metadata cost even if MUP2 saves Client CPU. This is a theoretical size calculation; it is not evidence of actual-game batch frequency.

## S4 executable and evidence limitations

`python scripts/s4_m105_mup2_gate.py --input paired-observations.json --out s4-mup2-review.json`

Input schema `ldb.s4.m105.mup2-paired-v1`; full source/hash, original queue, exact per-block physical sizes, CPU nesting and UID state required. `tests/test_s4_m105_mup2_gate.py` includes mutation cases; workflow `ipc-3-s4-mup2-cost-gate.yml` runs Linux/Windows. This evaluator **does not** collect physical game traces or authenticate user-provided metric claims. It always leaves actual per-scene game histogram, real Pool credit wait, displayed P99 and M106 authorization UNKNOWN/false.

## Stage decision

Continue MUP1 production game semantics and S4 standalone MUP2 cost research. Do not interpret x86 fixture isolated improvement as whole-chain, high-pressure, real original game or displayed-frame gain. MUP2 may be considered for exploration only after real game produced distributions show the winning batch ranges exist, original credit/wake/lock and Host/DXVK costs do not erase gains, and one-package original output/UID/Reset lifecycle is verified. Do not request a separate S4 game installation.

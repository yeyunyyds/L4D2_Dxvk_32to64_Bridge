# IPC 3.0 — S4 evidence-harness handoff (2026-12-11)

Branch: `research/ipc3-s4-evidence-harness`. Source baseline:
`5e7f6d04a3b105c626581b5bd048417d93fc343b`.
Owner: S4 only. No changes to `main`, `experimental/ipc-3.0-pscs`,
runtime hooks, proprietary game source, or the common DXVK/Host ABI.

## Implemented (independent from M71)

- `scripts/s4_evidence_harness.py` consumes **actual runner outputs** from
  `run_c66_real_bridge_merge.py`, not synthetic CPU fixture estimates.
- It requires three complete C70 rounds in forward/reverse/forward order;
  each directory needs `c66-results.json` and `c67-performance.json`.
- Independent receipt checks require four real x86/x64 modes (or all five with
  M71 enabled consistently in every round), all eight
  full-frame hashes per mode, cross-mode and cross-round equality, full Reset
  pre/post markers, positive real Host batch totals, accounting for 152
  original VB/IB Unlocks and 736 original bytes, C66/C68 16–36 actual writes,
  plus C67 split timing consistency. For the optional fifth M71 direct-Draw
  mode, S4 also demands four consumed DXVK v3 resource-bound Draw batches
  both before and after Reset, C54/C55 receiver proofs, and zero direct Draw
  execution in the other modes. A mixture of four- and five-mode rounds fails.
  Unknown or contradictory evidence fails
  the validator; same-workload scheduling fragmentation makes **performance**
  inconclusive, without discarding passing functional results.
- Evidence schema: `ldb.ipc3.s4-evidence.v1`. Each input JSON is SHA-256
  fingerprinted. Per-mode total Host flush time, batch count, actual writes,
  actual bytes, matched-round ratios, reverse/forward bias, and first-to-last
  forward drift are preserved. No FPS numbers are synthesized.
- A provisional `candidate_signal` requires matched batch counts within **and across all
  three** rounds, at most 2x total timing spread, order-direction and forward
  drift within [0.8, 1.25], and C68's *full* Host flush cost <90% of C63 in
  every matched round. Otherwise output `inconclusive` plus specific reasons.
  Even `candidate_signal` is **not** a verified CPU speedup, renderer
  performance result, or L4D2 FPS gain.
- `tests/test_s4_evidence_harness.py` covers twelve correctness/bias cases,
  including M71 fifth-mode Draw/Upload/Reset and mixed-mode rejection.
  `tests/test_s4_evidence_stress.py` covers 64 deterministic faulty/warmup/
  fragmentation injected workloads plus no-FPS assertion.
- Dedicated **source-only** CI:
  `.github/workflows/ipc-3-s4-evidence.yml`, no costly Host/DXVK rebuild.
  All fourteen local `unittest` cases passed before this revision.

## How M runs this on real evidence (manual C70 CI only)

The existing C66/C70 workflow produces the required files only when manually
dispatched with `c70_three_rounds=true`. After extracting the actual,
successful Actions artifact, run:

```sh
python scripts/s4_evidence_harness.py \
  --round c66-process-evidence \
  --round c70-reverse-evidence \
  --round c70-forward2-evidence \
  --out s4-real-evidence.json
```

For the independent source regression, run:

```sh
python -m unittest discover -s tests -p 'test_s4_evidence*.py' -v
```

The standalone source tests *generate artificial fixtures only to verify
rejections*. Their numeric timings MUST NOT be mixed with authentic CI logs.
A missing real C70 artifact means **not yet evaluated**, never a speedup.

## Hand-off/next decision gate

Send `s4-real-evidence.json` to M with the three original C66/C67 files and
source/build SHAs. M may ingest its schema without changing the shared runtime
or ABI. Run C70 only on demand; no extra 3x DXVK cost on every M71 push.

S4 validates M71's **reported** direct Draw receipts, but cannot independently
certify the DXVK native receiver or claim replay avoidance without genuine
real Host-to-DXVK log and pixel evidence. The M71 integration branch currently
adds the fifth mode to the first CI invocation only, whereas optional reversed
C70 rounds still run four modes; this must be corrected by M before using the
combined 3-round result. S4 intentionally rejects inconsistent four/five-mode
rounds instead of comparing them. C70's 8-cycle synthetic workload is **not** an
infected/flashlight-heavy game benchmark. No player FPS claim is permitted.

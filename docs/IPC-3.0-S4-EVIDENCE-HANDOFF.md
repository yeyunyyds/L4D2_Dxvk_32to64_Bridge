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
- Independent receipt checks require four real x86/x64 modes, all eight
  full-frame hashes per mode, cross-mode and cross-round equality, full Reset
  pre/post markers, positive real Host batch totals, accounting for 152
  original VB/IB Unlocks and 736 original bytes, C66/C68 16–36 actual writes,
  plus C67 split timing consistency. Unknown or contradictory evidence fails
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
- `tests/test_s4_evidence_harness.py` covers nine correctness/bias cases.
  `tests/test_s4_evidence_stress.py` covers 64 deterministic faulty/warmup/
  fragmentation injected workloads plus no-FPS assertion.
- Dedicated **source-only** CI:
  `.github/workflows/ipc-3-s4-evidence.yml`, no costly Host/DXVK rebuild.
  All eleven local `unittest` cases passed before branch submission.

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

S4 does **not** certify direct resource+Draw replay avoidance: M71 must provide
real Host-to-DXVK v3 Draw receipts and identical post-Reset pixels for that
separate gate. S4 can extend the independent evidence parser when the M71
receipt schema stabilizes. C70's 8-cycle synthetic workload is **not** an
infected/flashlight-heavy game benchmark. No player FPS claim is permitted.

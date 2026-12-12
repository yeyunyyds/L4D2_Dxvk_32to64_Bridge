# S4 real mixed-pressure CI · independent raw-log audit

**Owner:** S4 (`research/ipc3-s4-evidence-harness`) · **Plan:** Remote-DXVK 2.0 · **Scope:** actual paired x86 Client → x64 Host → customized DXVK, synthetic 128×128 workload only.

- **Source:** [S4 real 3-mode CI #48901663240](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48901663240), artifact ID `16584203115`, name `s4-real-mixed-x86-host-dxvk-pressure`.
- **Raw artifact ZIP SHA-256:** `dfc28514e0287c4c8ae8cf89bde5c09da8ccb690c8413b98cbefd7127534dd57`.
- **Independent re-audit:** `scripts/s4_pressure_archive_audit.py` examines the original ZIP, its `s4-pressure-evidence.json`, three actual Client stdout logs, three x64 Host logs, session provenance, file-level SHA-256, exact M73 execution-route markers, v3 receiver-consumed receipts, C63 upload counts and all per-cycle hashes. Neither a self-declared success flag nor a Synthetic Host can substitute for raw log proof.

## Verified by actual source traces

| Measure | Ordinary Host | Upload v5 | Direct v3 + upload v5 |
|---|---:|---:|---:|
| Genuine x86 Client Draws | 64 | 64 | 64 |
| Host scalar Draw handler entries | 64 | 64 | 0 |
| Genuine customized DXVK direct Draw acceptances | 0 | 0 | 64 |
| Original logical VB/IB Unlocks | 1,216 | 1,216 | 1,216 |
| Source VB/IB update bytes | 5,888 | 5,888 | 5,888 |
| C63 actual Host v5 aggregate batches | n/a | 125 | 124 |
| Reset | once, midpoint | once, midpoint | once, midpoint |
| Complete 128×128 pixel hashes | 4/4 parity | 4/4 parity | 4/4 parity |

All four pixel hashes match across all three independent actual Host process sessions, and each cycle hash differs from the preceding cycles. Receiver-consumed Direct-v3 entries are 32 before Reset and 32 after Reset, agreeing with successful M73 direct route markers. The two scalar modes have 32 scalar Draws on each side of Reset, and no direct acceptances.

## Why there is NO performance gain result

1. **Execution-path proof mode writes many detailed M73/C63 log lines.** The overhead can change the measured hot path; the run is *route_and_pixel_diagnostic_only* per execution plan 2.0.
2. C63 Host v5 batch counts differ **125 versus 124**, despite identical original logical Draw/Unlock work. Comparability of an upload-stage CPU cost cannot be assumed.
3. Only **four readback cycles** were sampled in this smoke (the two epoch-first frames have mandatory cold/warmup effects). Original Client wall-time series in microseconds:
   - Ordinary: `[2937029, 403069, 2764, 2781]`
   - Upload v5: `[2978093, 411887, 3873, 5267]`
   - Direct+v5: `[2862527, 385572, 6980, 6427]`
   This stark startup/Reset skew makes QPC P95 across these samples especially unsuitable as a gameplay p99 or throughput estimator.
4. The only graphics state covered here uses **null VS/PS and null texture binding**. It does not establish flashlight texture/shader/StateBlock coverage or actual game FPS, GPU completion, input latency, x86 VA effects, or physical IPC wire bytes.

**Conclusion:** *actual x86/x64/DXVK Direct Draw + dynamic upload interleaving and Reset passed; matched performance gain remains unproven*. The 64 direct accepted and zero scalar fallback result is genuine for this one bounded test, not an estimate for the game's direct-coverable Draw fraction.

## Reproduce

Download the original artifact from run #48901663240 (do not substitute a C64 or simulated artifact), and run:

```sh
python scripts/s4_pressure_archive_audit.py \
  --archive s4-real-mixed-x86-host-dxvk-pressure.zip \
  --out-json s4-pressure-independent-audit.json
```

The auditer refuses missing logs, SHA mismatch, changed mode/Draw/Unlock input, invalid real DXVK provenance, unexpected scalar replay, v3 receiver-count mismatch, wrong C63 bytes/batches, stale or conflicting pixels, and missing Reset. It never reports synthetic FPS.

**Next:** S4 M75 independent raw Host shutdown receipt validator, physically presented-frame 5× AB/BA long-frame review and observer-on/off noise calibration. Main owns the low-overhead runtime capture hooks; S4 owns interpretation. No additional separate manual game test requested by this synthetic proof.
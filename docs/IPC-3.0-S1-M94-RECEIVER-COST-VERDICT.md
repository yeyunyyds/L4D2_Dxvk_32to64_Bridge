# S1 M94 · Official DXVK 2.6.1 receiver execution-cost verdict

**Decision: do not promote the receiver-side canonical-IUnknown preflight reuse toggle to M96.**
Independent source-only prototype remains default OFF, research draft only. Do not merge, install, enable in the game, or replace any M90/M91/M92 binary.

## Proven inputs, version, and boundaries

- Official public upstream DXVK v2.6.1: `2b1a284f8453baa2bd193709b67e5183074c74ba`.
- Actual Windows x64/MSVC-customized DXVK + Lavapipe Vulkan full CI: [#48968235517](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48968235517), source candidate SHA **`641b9d0babbeac75179596d2033c37bc5dfb1b70`**, **SUCCESS**.
- Real 98 complete same-DLL paired fixture records: 2 workloads × 7 modes × 7 repeats (one untimed warm-up, six reversed-order pairs per workload).
- Draws: 128 per sample; 10 equivalent state/bind/draw records per Draw in the common fixed-function subset. Static repeated state and real alternating *different rasterized pixel* texture. Single-batch 10 records/1 Draw, grouped-batch 80 records/8 Draw. Same D3DCREATE_SOFTWARE_VERTEXPROCESSING device flags for all 7 paths.
- Compare original scalar, v4, original v5, and v5 with one default-OFF optional canonical device-IUnknown preflight lookup hoist. **Original v5 Shader Float4 payload is NOT expressible by v4.** Original programmable 14-record v5 static/churn sample tests additionally run in the same CI, but are not used in the common-subset v4/v5 ratio.
- Real same-DLL color/pixel parity, per-record UID/HRESULT, Shader/Texture valid rendering, malicious resource kind fail-closed, genuine StateBlock Capture/Apply, same-device Reset and lifecycle under M94 switch ON all passed. Old C62 Upload-v5/M79 OOM guard independent regressions also passed.
- No x86 Client, actual Host routing, PSCS IPC overhead, physical Present, real-game FPS or P99 in these isolated tests. The game C+v5 actual draw/batch ~1.10 from M's diagnostic session is not replaced by this controlled 1 and 8 Draw synthetic distribution.

## Direct time comparison: QPC x64 submission wall, μs per 128 Draw

| Workload | scalar10 | v4direct10 | original v5direct10 | v5reuse10 | v4direct80 | original v5direct80 | v5reuse80 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Static / repeated | **48.50** | 152.40 | 197.90 | 164.35 | 92.70 | 125.00 | 114.40 |
| Alternating actual texture | **75.30** | 177.75 | 218.75 | 212.40 | 113.95 | 150.30 | 156.05 |

**For the single-Draw v5 opt-in A/B, paired percent savings versus the unmodified v5 receiver:**
- Static: median +18.485%, 5/6 wins; paired savings `[-22.05, +6.49, +15.76, +21.21, +21.53, +23.57]`%.
- Texture churn: median +2.45%, 4/6 wins; paired savings `[-10.49, -5.71, +2.32, +2.58, +8.94, +16.22]`%.
- 8 Draw: static +15.75%, 5/6 wins, but texture churn -3.795% median, 2/6 wins.

**Complete readback wall is not improved reliably.** Original-v5 versus opt-in v5 full readback in static single-Draw: median paired saving -3.29%, 3/6 wins; texture-churn single-Draw: -3.19%, 3/6 wins. Grouped static: -7.84%, only 1/6 wins. All full-readback samples include possible asynchronous GPU waiting and vary, and are not physical Present.

Windows `GetThreadTimes` returned 0 μs for these sub-millisecond submissions; `thread_cpu_us` sample values are preserved as raw zeros but all derived **thread CPU percentage or CPU net benefit is NULL/UNKNOWN**. No fake extrapolation from QPC wall time.

## Technical interpretation and handoff

1. One new knob only: `LdbDxvkM94IdentityReuseControlV1` is a fixture-only x64 test export, not an environment variable or Host `bridge.conf` option. Default remains 0. It reuses *one canonical COM identity reference only within each v5 preflight*, releases it on all exit paths, and never caches across resource lifetime or device Reset.
2. Independent v5 local single-Draw path remains markedly slower than ordinary D3D9 for equal work, including with the toggle. This says **nothing conclusive about end-to-end cross-process game performance**, because ordinary Host scalar path can have very different overhead.
3. Static improvements do not persist strongly across real texture churn and full readback. The actual game v5 short-batch distribution matters. The M94 candidate **fails the practical same-workload stable-benefit criterion** and must not enter M96.
4. The largest *measured* microbenchmark gap is local native receiver overhead relative to scalar, not the tested single IUnknown root QueryInterface hoist. Do not assume a second speculative DXVK hotpath tweak will solve it without new profiling evidence.
5. M alone should continue the correctly source-matched M89 Host experiment, M91/M92/M97 physical-frame P99 and long-frame A/A & A/B. No extra user game installation for S1; old M90 frozen. S1 will revisit only if M provides actionable actual game per-call/distribution attribution.

## Proof links

- [S1 M94 isolated default-OFF source / Draft PR #59](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/59).
- [Real M94 DXVK261 build, 98 trials, real reset and all independent gates](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48968235517). Evidence artifact ID **16614447168**, `s1-m94-v5-and-v4-receiver-same-dll-proof`. Actual measured branch SHA `641b9d0babbeac75179596d2033c37bc5dfb1b70`. JSON reviewer `s1-m94-v5-common-cost.json`; log `s1-m94-v5-common-cost.log`.
- [S1 M90 actual prior v4 negative baseline, 42 tests](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48965294122), [same original logs repaired reviewer PASS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48967533466).

**Classification: correctness PASS; receiver-only isolated QPC cost partly improved under artificial static repeat; practical 1-Draw texture churn gain INCONCLUSIVE; M96 promotion STOP.**

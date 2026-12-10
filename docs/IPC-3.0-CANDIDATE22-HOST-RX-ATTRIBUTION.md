# Candidate 22 — Host-only receiver spin attribution and Candidate 21 convergence

Status: test-only profiling. No production source, protocol, game binaries, renderer or main/backup branch change in this candidate.

## Candidate 21 qualification

At commit `66643ce1f8d6cdcacf3da2fc9d2e33c79dca4068`, the [experimental three-binary CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48540954719) and [native hotpath matched CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48540954739) both passed. 468 cross-process regression trials, 32 startup cases, x86 and x64 Release compilation, and package hash / build-ID checks passed. Verified test-only build ID `ldb-pscs-native-dev+d3d4616cea84f941`.

The C21 matched scalar fixture produced Native/compat ratios:

| Batch | State | Mixed |
| --- | ---: | ---: |
| C1 | 1.453 | 1.444 |
| C8 | 1.231 | 1.325 |
| C32 | 0.735 | 0.768 |

Do not attribute the across-run C32 variation to the C21 Host decode array edit: this matched scalar fixture does **not** execute the real game Host `server/main.cpp`, where the source-only array initialization change resides. Candidate 20 also saw different C32 ratios on a different runner. Neither experiment measures in-game FPS or real Host rendering costs. Do not claim C21 performance benefit without a relevant controlled comparison.

## Candidate 22 experiment

Refine the existing fixture-only wake profiler to match the Candidate 20/21 policy. Modify only the *generated matched test fixture* to allow the Host receiver's spin count to be selected from 128 and 512 via a test environment variable. The Client reply receiver remains fixed at 128, and no production MessageQueue changes occur.

Run the same executable and logical workload for each condition, with pinned Client/Host CPU affinity, rotating/reversed trial order, one warm-up and eight measured iterations per group. Test C8 and C32, state and mixed. Compare **within each run**:

- Native Host 512 / Native Host 128 end-to-end completion throughput, paired by iteration.
- Native 128 and 512 relative to the same compatibility-path baseline.
- Both Client and Host cycles per logical command, with paired min/median/max and original raw results.
- Ensure each test subprocess completes successfully with expected data, count and x86/x64 PE roles.

The old profiling utility had hard-coded the earlier globally-512 Host policy and changed the Client receive spin as well; those no longer match production and could confound attribution. This variant rejects a changed patch seam, avoids extra spin policies that previously showed no benefit, and performs no automatic adoption.

The tracked workflow is [IPC 3.0 native wake-vs-spin experiment](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-native-wake-profile.yml), and the first Candidate 22 run is [48643074445](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48643074445).

## Verified first result — CI 48643074445

[Windows Host-only RX profile](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48643074445) passed preparation, client32/host64 Release fixture compilation, PE role checks, all 4 groups of paired measurements, and artifact upload. Eight measured same-run pairs after a warm-up for each group; Client receiver remained 128 throughout. Ratios show **Native Host-512 throughput divided by Native Host-128 throughput**, not game FPS.

| Workload | C8 Host 512/128 | C32 Host 512/128 | C32 Native/compat at 128 | C32 Native/compat at 512 |
| --- | ---: | ---: | ---: | ---: |
| State | 0.994× (range 0.980–1.037) | 1.612× (1.573–1.698) | 0.697× | 1.122× |
| Mixed | 1.008× (0.984–1.036) | 1.643× (1.590–1.773) | 0.706× | 1.158× |

C8 Native/compat at Host-128: State 1.143×, Mixed 1.105×. At Host-512: State 1.139×, Mixed 1.111×. The small C8 differences straddle 1× for the direct 512/128 comparison, so higher Host spinning is not justified there by this fixture.

At C32, median Native client cycles/command fell from 707 to 436 (state) and 713 to 435 (mixed) when Host spins increased from 128 to 512, while Host cycles/command rose from 261 to 435 and 256 to 434, respectively. This is a clear synthetic latency-versus-Host-CPU tradeoff; it is **not** a proof of CPU energy efficiency or a renderer FPS gain.

**Decision:** retain the existing *experimental* Candidate 20/21 policy: Client receiver 128; Host C8/C16 128; Host C32 512. No new runtime changes, default batch change, C32-wide switch or production promotion. There is still no matched real-game evidence that changing receiver spin repairs the observed empty-scene FPS regression.

## Decision boundary

Treat high-load real-game FPS and the empty-scene regression as **unresolved**. A synthetic result may support the Host spin policy but does not establish that the C8 empty-scene 208→170 or C32 208→167 FPS gap is caused by the receiver spin. More instrumentation or matched gameplay evidence is necessary. Re-evaluate any new spin change for idle CPU/power and frame-time tails.

Do not merge to main, promote a release, silently broaden Native opcode coverage, or reclassify the existing exit `0xc0000005` observations.

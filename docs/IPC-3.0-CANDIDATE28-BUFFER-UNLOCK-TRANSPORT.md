# Candidate 28 — VB/IB Unlock PSCS payload construction crossover

**Status:** Experimental, test-fixture only. No game/Host runtime patch, new Native opcode, release, tag, or stable/compatibility branch modification.

## Ground truth and precise hypothesis

In the same uploaded Candidate 23 foreground API-wait session, the 14:30–14:35 Client log interval recorded about **18,926,850 VertexUnlock** and **19,333,510 IndexUnlock** completed API calls, a combined **127,535 per wall second** (snapshot boundary approximately 300 seconds). Their nested `ipc_submit` totals were approximately **9.610 s** and **8.318 s**, respectively, over that entire interval. The two phase numbers total ~17.928 seconds across 300 seconds, **not** 17.9 seconds per second, nor a GPU-frame budget. The size distribution of those actual payloads was **not recorded**; the sizes used here are intentionally synthetic brackets, not a claim about game workload bytes.

The current Bridge code already uses `bridge_data::payload(size, ptr, offset, size, flags)` when an ordinary VB/IB shadow Unlock creates a command. An older, incremental construction shape would `send_many(offset,size,flags)` then `send_data(size,ptr)`. Both must carry identical D3D9 arguments and source bytes. It is not safe to skip any Unlock, drop historical shadow bytes, alter any LOCK/DISCARD/NOOVERWRITE flags, merge updates, or change ordered replies to reduce a number in the benchmark.

## Implementation and what it exercises

- The new `tests/ipc-3.0/buffer_unlock_transport_bench.h` exercises the existing **actual x86 Client / x64 Host PSCS transport and Command helpers**, not a standalone fake queue or host D3D9 renderer. The fixture alternates VB and IB Unlock opcodes, retains exactly the same offset/size/flags for each logical command, compares the Host's decoded command payload **byte for byte**, validates strict UID order, and waits for a real cross-process completion ACK.
- `scripts/prepare_pscs_buffer_hotpath.py` imports the frozen source/Native overlay and extends only the generated regression fixture; no production file is changed.
- `scripts/run_pscs_buffer_hotpath.py` pins Client/Host to fixed different logical CPUs, pairs packed and incremental trials with alternating order, executes one warm-up and **5 measured pairs** per group, retains raw JSON including failed cases, reports per-side cycles and submit/complete wall times, and checks compiled role and return status.
- The Windows workflow runs the **unchanged real LockableBuffer template contract suite first**, covering partial historical writes, overlapping FIFO Lock, dynamic DISCARD/NOOVERWRITE, READONLY, upload failure, and cleanup. It then compiles the actual PSCS Client32/Host64 fixture at MSVC Release optimization, validates PE roles, and performs the paired comparison.
- **Important scope limit:** the Command benchmark *simulates* buffer Unlock submissions; the separate LockableBuffer contract suite tests the real template. The benchmark does not execute the full combined game API entry, Host D3D9 backend, shader/renderer, or GPU. Matching decoded fields and bytes does **not** necessarily mean the two variant wire framing/lease decisions are identical. A throughput ratio cannot be labeled pure constructor CPU cost.

## Verifications

- Initial [Candidate 28 CI 48671904216](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48671904216): PASS, VB-only initial comparison at 64 B and 4096 B, C8/C32, five pairs each. The earlier CI run 48671632580 failed on a test-fixture misinterpretation of Bridge_Response UID placement; the test was fixed, not the protocol.
- Expanded [Candidate 28 CI 48672239204](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48672239204): **PASS**, both VB/IB commands alternated, 16 groups × 5 measured pairs = 80 measured pairs, all decoded Host arguments and payloads validated, both Client/Host peer processes exited successfully.

### Expanded within-run results

Entries are **incremental / packed Client submit wall time** (paired median); below 1.0 is faster incremental in this *fixture*, not a game FPS ratio.

| Payload bytes | C8 | C32 |
| ---: | ---: | ---: |
| 16 | 0.940 | 0.943 |
| 32 | 0.939 | 0.950 |
| 64 | 0.938 | 0.943 |
| 128 | 0.930 | 0.932 |
| 256 | 0.750 | 0.954 |
| 512 | 0.980 | 0.968 |
| 1024 | 0.959 | 0.977 |
| 4096 | 0.947 | 0.965 |

Corresponding Client cycles broadly tracked these ratios, including a noticeably smaller C8/256 median cycle improvement (~0.906 instead of 0.750). Hence the C8/256 wall result cannot be treated as a dependable **25% CPU improvement**. There are also broad outliers: C32/64 individual paired wall ratios span about 0.930–1.487, and C8/16 about 0.938–1.335. Do not use a single run's outlier or min to select a threshold.

### Why the initial 4096 B result differs

VB-only first CI saw incremental/packed at 4096 B **1.029 (C8) / 1.033 (C32)**, i.e. slight packed advantage. The later alternating VB/IB run saw **0.947 / 0.965**, i.e. incremental advantage. These are different test-run workloads and scheduling instances; the Host and Client both participate in queue/wake/backpressure. Across-run differences do **not** isolate packet-construction instructions or prove that changing the runtime will reliably improve large uploads.

## Decision and next source-level gate

**Do not change the game runtime yet.** The 16–128 B groups consistently suggest a small construction/transport cost worth isolating, while larger packet results and cross-run variation do not support reverting the entire VB/IB upload path. We still lack the actual game payload-size histogram, diagnostic-OFF FPS reproducibility and a constructor-only controlled timing measurement.

The next narrowly scoped experimental option is: produce a *separately identified, non-default* build that uses incremental construction for **small, nonzero ordinary shadow uploads** only (tentative limit <=128 B), keeps the existing packet path for larger bytes, and retains the original shared heap, optimized lock, FULL_SHADOW, release-on-failure and multiple-lock contracts. The decision requires exact output/Host semantics, paired old/new cross-process throughput, x86/x64 Release and full IPC regressions **before** any user game binary is offered. The threshold is not an adopted optimization at this stage.

Do not conflate this benchmark with a fix for the historical Client exit `0xc0000005` or shared 1×1 DXT1 allocation HRESULT. No VAC safety claim.

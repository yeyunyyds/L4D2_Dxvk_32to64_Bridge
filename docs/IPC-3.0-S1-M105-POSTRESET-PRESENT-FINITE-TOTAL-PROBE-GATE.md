# S1 M105 — finite total original Host post-Reset Present probe budget



**Central #29 / M #76 requested performance hardening.** S1 #152 stopped after two *successful* Host new-implicit-chain Present samples. If original gpD3DSwapChains map lookup always failed, it would still perform an extra map lookup on every future game Present indefinitely. This change caps **total attempts**, not just successful samples.



## Actual original C53 Host behavior



1. AFTER the genuine original Host SwapChain::Present backend HRESULT (never call extra Present), run `beginPostBackendSwapchainPresentProbe()` **BEFORE** any extra `gpD3DSwapChains.find`. It permits a probe only after real backend Reset/ResetEx S_OK, nonpoisoned new Host implicit Link candidate, under 2 accepted samples, under 64 total probes, and no still-pending ticket. No new candidate -> zero probe budget spent or map lookups.

2. When admitted, increment a single-owner original FIFO reader metadata counter and check the existing actual original Host handle-to-COM map matches the already held pSwapChain. A mismatch / old chain / unavailable actual map consumes one of 64 attempts but does NOT fabricate a positive receipt.

3. Only after a real matched new implicit chain, emit existing `S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count=1|2 original_uid=<actual Host UID> original_map_match=1 backend_s_ok=0|1 hr=<actual HRESULT> client_ack_proven=0 new_epoch_verified=0 game_pixels=0`. An unsuccessful HRESULT is not a successful displayed frame.

4. On the 64th attempted actual original backend Present (when fewer than two samples accepted), emit exactly one bounded terminal `S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED attempts=64 matched_samples=0|1 client_ack_proven=0 new_epoch_verified=0 game_pixels=0`. This is an explicit observation-limit classification, NOT proof of an ACK, a valid new epoch, or pixels.

5. On two successes OR 64 total attempts, **all later Present calls skip additional S1 map lookup, shadow scan, per-UID formatting, and logging**. No per-frame heap allocation, COM AddRef/Release/GetDevice, GPU operation, Reset, IPC or new queue. A tiny conditional remains under the source's explicit optional S1 trace guard; no zero-overhead claim.



## Fail-closed evidence boundary



The original Host FIFO reader is single owner: begin cannot be called again before the prior observation is completed. A direct postbackend note without a begun attempt cannot claim success. Failed original Reset, not-yet-existing Link, wrong device, and poisoned shadow cannot spend the lookup budget. Verified rearm is only allowed before any new shadow Link and resets the observer counters; successful samples do NOT reauthorize original game Reset or upgrade new implicit COM to verified.



This is diagnostic only. `client_ack_proven=0 new_epoch_verified=0 game_pixels=0` remains explicit, and the newer M #150 original x86 Client still DISARMS old V2 on Reset. The next authenticated original `0xfffd` + S3 binding remains M-owned, not solved here. Stable v1.3.8, M100 wire, production defaults, original DXVK 2.6.1 remain unchanged. Do not prepare another player package or retest #147.



## Test / integration contract



Linux and Windows native tests cover 64 permanent mismatches plus 4096 additional Present calls with no extra budget, single success plus 63 failures, two-success early exit, misuse of pending ticket, lack of real backend success, lack of fresh original Link, wrong original map and wrong-device poisoned shadow. Python source tests enforce the order `begin probe -> original map lookup -> final note -> terminal exhausted` and original sampled FIFO `original_uid` presence. In a separate CI, actual source-staged original C53 Host64 executable is MSVC-compiled **together with the M one-way Reset canary**, not simulated by a test-only fake Host. This is compilation evidence, NOT in-game execution, ResetEx/Draw/Pixels/FPS evidence.



Review target: experimental M105 research branch only. M selects any final integration into the single central Mode1/2 source build.
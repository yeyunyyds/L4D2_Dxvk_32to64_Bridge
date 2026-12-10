# C8/C16/C32 performance attribution experiment

Purpose: distinguish variability in measured C32/native throughput from a
reproducible protocol regression before changing the IPC architecture or choosing
an automatic gear. Compare the **exact same fixture** using traditional
production-compatibility Command submission vs native typed submission. For
each mode and C8/C16/C32, take ten *paired* observations after a warm-up pair,
alternate order to reduce temporal drift, fix Client/Host to distinct available
CPU affinity masks (if supported), retain Client and Host thread-cycle counts,
and report median/min/max ratios. Fail if either role is wrong, a message is
lost, or any paired process exits incorrectly. Profile output is evidence, not
an FPS claim, and is not a gate on the test-only native game package.

Candidate 14 [48511977672](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48511977672)
showed C32 ratios 0.770 and 0.779; Candidate 15
[48519260154](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48519260154)
showed 0.972 and 1.054. The identical two-API microbenchmark
observed significant across-run variation, so attributing C32 regression to
a particular lock or Host reader stage is presently premature. This profiler
isolates process placement and exposes paired distribution without masking
disappointing measurements. Still does not establish renderer FPS or x86 VA
relief. The native game package is independently gated by its full IPC regressions.
No default gear change, source leak, or main/fallback modification.

First profiler run [48521859897](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48521859897) completed C8/state ten paired samples: median 1.205, range 1.181–1.248, with pinned Client/Host cores. It then failed at C16/iteration -1 with `PSCS_MATCHED_FAIL limits` because the old matched fixture hard-codes batches 1/8/32. This follow-up changes **only the generated profiling fixture** to admit C16, not the production MessageQueue, and fixes a host/client metric column label. No C16/C32 findings yet.

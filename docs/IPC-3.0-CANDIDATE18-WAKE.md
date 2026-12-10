# Candidate 18 — test-only receive wait spin attribution

Candidate 17 fixed-CPU [48522197354](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48522197354) reproduced persistent C32 Native regression against the compatibility Command path: state 0.703× and mixed 0.731×. C8 gained ~1.12×/1.11×. Native Host consumed only about 256–259 cycles/command at C32 versus original Host ~455–471, whereas native Client rose to ~676–677 cycles versus original Client ~474–493.

Hypothesis, not proof: much faster Host runs out of work and arms a kernel event more frequently; Client publication incurs wake and context-switch costs. Test the unchanged binary protocol and Command lifecycle with RX wait spins 128/512/2048/8192, varying only a generated test fixture, never actual production bridge sources. Profile 8 matched process-pairs per policy, fixed CPU affinity, alternated order, compare host and client cycles at C8/C32 and mixed/state. Higher spins cost Host CPU/power; do not promote based on FPS assumptions. If wake hypothesis fails, continue profiling Client mutex and flush overhead.

No modifications to main, v1.3.8 fallback, or the separately gated native game package. Status: run pending.

# Candidate 19 — Host-only 512 spin (opt-in experimental build)

The verified first native game package is still **Candidate 16**, source
`acc34a0e492095b6beae92b12f43156dab06dd18`, build ID
`ldb-pscs-native-dev+4fb6321b616a58bb`. It is preserved as a matched
three-binary rollback/comparison option. The stable v1.3.7 main and v1.3.8
compatibility fallback are untouched.

In a fixture-only receiver-spin experiment
[48522849783](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48522849783),
under pinned Client/Host CPUs and 8 paired observations per policy,
increasing receive spins from 128 to 512 changed C32 state native/compat
median throughput from 1.094 to 1.592, and mixed from 1.109 to 1.610.
Within that same run, native C32 Client cycles per command fell
state 623→426 and mixed 631→434, while Host cycles rose
state 296→426 and mixed 290→433. At C8 the change was negligible.
Beyond 512, larger spins 2048/8192 had no meaningful additional benefit.
Prior runs at 128 and a different CI environment found lower C32 baseline
ratios (0.703/0.731), so treat absolute ratio values as workload/environment
dependent. The *within-run relative* wake-up improvement is more compelling.

Candidate 19 changes **only the experimental prepared Host** wait-spin
argument from 128 to 512 inside native message receive. The x86 Client
reply path remains at 128 and the mapping, IPC protocol, upload leases,
owner lock, Native data record, ordered dispatch and default gear C8 remain
unchanged. This increases short CPU active waiting and may worsen idle
power. It is not automatically rolled into main or v1.3.8.

CI must rerun all 468 cross-process cases, 32 startup pairs, real
Client/Host x86/x64 Release compile, package identity/hash. Real L4D2
A/B requires comparing this new package to Candidate 16 under matching
game settings, high-model scene and flashlight, plus p95/p99 frame times,
Client/Host CPU and available x86 VA. Do not infer game performance
from the synthetic fixture alone. No VAC safety claim. Status pending.

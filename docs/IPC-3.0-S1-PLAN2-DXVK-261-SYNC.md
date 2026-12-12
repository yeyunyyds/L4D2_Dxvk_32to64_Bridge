# S1 · Remote-DXVK 2.0 plan synchronization · official DXVK v2.6.1

**Decision synchronized 2026-12-11 Pacific.** S1 follows the M-owned
[plan 2.0](IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md) and central
[DXVK v2.6.1 baseline decision](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/commit/654e993556da59511b189ca760b855e2e0394b47)
(central Issue #29, 2026-12-12 05:50Z). The exact **new official upstream**
is [doitsujin/dxvk v2.6.1](https://github.com/doitsujin/dxvk/releases/tag/v2.6.1),
commit `2b1a284f8453baa2bd193709b67e5183074c74ba`.
GitHub source identity was independently checked: the commit is titled
`[meta] Release 2.6.1`, and original public D3D9DeviceEx source exists.

**Version integrity:** all existing S1 independent Shader v5 work and
actual CI #48915595313/#48915779269 still use the older disposable
`167f9de161a4f1b71a5e53f6202ac3d241952ae1` DXVK source
(custom 3.2.1). These GREEN runs are legitimate **historical evidence**
of that source's semantics and measured local costs. **They are NOT
acceptance of official DXVK 2.6.1**, cannot be converted into a new
baseline speedup percentage, and must not be mixed with the new
same-source M79 or stable game DLLs. S1's existing original static/CHURN
source fixtures and their artifacts remain immutable for historical
comparison.

## Real completed old-source results (not official 2.6.1)

In the **same executable, same pinned old x64 DXVK, same inputs and
within each six-triplet order-balanced workload**, scalar14, native14
and native112 all passed real texture/VS/PS raster pixel parity,
full StateBlock/Reset and malformed preflight rejection.

| 128 Draws / six ABBA triplets | `scalar14` | `native14` | `native112` | Result |
|---|---:|---:|---:|---|
| Old-source unoptimized S1 static CPU submit, μs | 37.70 | 105.95 | 75.15 | Both native slower than scalar |
| Old-source unoptimized S1 real two-texture + c5/c2 churn CPU submit, μs | 53.05 | 138.45 | 91.25 | Both native slower than scalar |
| Old-source O1 reduced-copy static CPU submit, μs | 55.00 | 166.50 | 126.30 | Both native slower than scalar |
| Old-source O1 reduced-copy real two-texture + c5/c2 churn CPU submit, μs | 97.95 | 198.60 | 148.55 | Both native slower than scalar |

The two source variants were built/tested in **different GitHub Actions
runs** and have substantial host/runner/RT-readback variation. It is
**invalid** to subtract absolute times across the two variants and
claim O1 speedup or regression. Under each variant's own matched
workload, no Direct local CPU-submit gain was established.
Same-process full RT readback is *not* displayed-frame P99 or game FPS.

- Baseline [real DXVK CI #48915595313](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915595313) **SUCCESS**, both static and CHURN strict 18-sample reviewers PASS.
- Optional O1 [real DXVK CI #48915779269](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915779269) **SUCCESS**, both strict reviewers PASS; [MSVC #48915784473](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915784473) GREEN. Draft [PR #34](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/34) **remains isolated and default OFF**. No credible causally paired O1 net speedup, so it is NOT a migration prerequisite.
- Main [S1 Shader/Texture v5 Draft PR #32](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/32) is proven only in isolated old-source DXVK. Its ShaderConstF ABI v5 is **distinct** from existing VB/IB Upload v5; never confuse their negotiation/coverage.

## Official DXVK 2.6.1 migration scaffold — FIRST source gate GREEN

S1 has now created the isolated
[`research/ipc3-s1-dxvk261-port`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/tree/research/ipc3-s1-dxvk261-port).
The source-only CI
[#48938833930](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48938833930)
is **SUCCESS**: genuine GitHub checkout of exact official DXVK v2.6.1,
commit identity and pristine working tree, three original source files
with checked D3D9 rendering/locking/shader anchors and a source SHA256
manifest; deliberate incorrect-repository input is rejected.
The test explicitly writes `custom_overlay_applied=false`,
`actual_d3d9_compiled=false`, `graphics_pixel_parity=null`,
`performance_claim=null`. **This is NOT a v2.6.1 port or
rendering/computation acceptance**. No compiled official 2.6.1 custom
v5 receiver or new-version actual pixels are available yet.

## Updated priorities and exact engineering handoff

**P0 — Upstream version cutover owned by S1, isolated research only.**
Make a *new* disposable S1 port branch for the exact official
`2b1a284f8453baa2bd193709b67e5183074c74ba`. Port only the
independent, default-OFF existing C45→C48→C50→C51→C61 texture-v4→S1
ShaderConst-v5 overlay chain. Verify every old source anchor against the
new public source, reject drift before partial application, and pin the
real MSVC + Vulkan workflow to official v2.6.1. Do not simply update
the old global C48 `PIN` or replace DLLs in M's actual M79 field
artifact: those pinned transform scripts are shared with other historical
research and should retain their original meaning. The new overlay
sequence needs independent source-locked adapters, version-specific
manifest and tagged CI.

**P1 — Same-new-source correctness gates.**
Actual x64 MSVC compiled official v2.6.1 DXVK + genuine Vulkan backend;
separate v3/v4/v5 capability fingerprints and export checks; true
two-stage nonnull texture, VS/PS c5/c2, typed VB/IB and Draw, full
128×128 pixel hashes; StateBlock Capture/Apply, Reset with resource-ID
reuse; malformed/invalid-device/resource/lane/count tests **must have
zero side effects**. Include no-Direct ordinary D3D9 reference built
from that **identical new upstream SHA**. Pixel/input parity is
mandatory before any cost report.

**P2 — Only if P1 GREEN: bounded net-cost review.**
Repeat within-run six-triplet balanced `scalar14/native14/native112`
static and real per-Draw alternating two-texture + VS/PS float4 churn,
identical 128-Draw workload, strict records and full-pixel checks.
Measure D3D9 creation flags explicitly. Previously used SWVP-only
fixture does not activate DXVK's D3DCREATE_MULTITHREADED lock; its
single-lock performance does not establish a game benefit. Do not
infer any game FPS/P99/Host or Client IPC gain from local x64 QPC.
O1 may be rebased *only* if a same-binary/identical-v2.6.1 on/off
cost comparison and full parity demonstrate reproducible savings.

**P3 — M-only paired route integration, gated independently.**
M79 already carries the compiled independent S1 Shader-v5 receiver
**export**, but per
[latest M79 documented scope](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/research/ipc3-m79-oom-recovery-field/docs/IPC-3.0-M79-RECOVERY-FIELD.md)
there is **no original x86 Client→x64 Host Shader-v5 executed route**
and no game benefit receipt. S1's minimal typed resource/ABI
contract, complete preflight with scalar fallback *before execution*,
StateBlock/Reset/real texture semantics and zero partial replay go to
M; M alone edits shared Client/Host/protocol or produces a unified
candidate. M/S4 require same DXVK SHA, authentic Host Direct versus
NativeScalar versus GenericScalar Draw/UID/Reset, actual completed
readbacks, and original presented-frame P99. No unconditional feature
activation, no partial execution and replay, no cross-version DLL mix.

**M79 separate P0 block:** M's current first real-game A-mode session
has independently examined `AppHangB1` WER with no thread stack;
its original Host OOM-null patch passing synthetic Vulkan tests does
not fix or diagnose that Client hang. S1 does not reproduce this using
new DXVK DLLs or request additional user installs: M owns the
first-hang investigation, while S1 can port/validate independently.

## Stop/go decision

S1 should **stop enlarging speculative Direct opcode/batch coverage**
until v2.6.1 same-source compatibility and scoped work reduction pass.
If new-source full pixels/ABI fail, fix or revert the S1 port locally.
If full correctness is green but paired local/net Host CPU or S4 actual
display tails do not improve, retain an optional compatibility
capability default OFF; do not merge O1, widen Direct or claim FPS.
S2/S3 measurements and S4 true game P99 remain separate from S1's
independent DXVK result.

**Artifact boundaries:** historical old-DXVK S1 proofs:
`research/ipc3-s1-render-coverage`; O1 candidate
`research/ipc3-s1-v5-cursor-overhead`. New official-v2.6.1 port must
use a separate branch, own source manifest and CI, and send its exact
commit + findings to S1 Issue #21, central Issue #29 and M Issue #20.

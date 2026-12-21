# IPC3 S1 — isolated render coverage handoff (2026-12-11)

This document describes S1's independently authored tests and additive
research overlay. It is **not** proof of actual L4D2 FPS, not a release,
and is not an authorization for main-node integration.

## Isolation

Branch: `research/ipc3-s1-render-coverage`.
All work is confined to new `scripts/s1_*`, `tests/ipc-3.0/dxvk-direct/s1_*`
and a branch-only CI workflow. The existing public DXVK C45/C48/C50/C51
overlays, C51 v3 export/header, shared Host code, x86 Client, production
wire protocol, `main` and the M integration branch are untouched.
Original v3 remains independently queryable; experimental v4 is an
additional, opt-in, x64-local-only export.

## Implemented experimental artifacts

* `scripts/s1_prepare_dxvk_texture_v4.py` applies C61's already
  source-locked single-lock texture setter extraction after the tested
  pinned C45/C48/C50/C51 overlays, then installs a separate v4
  `SetTexture -> resource bindings -> indexed/nonindexed Draw` executor
  in *disposable pinned public DXVK source*. This is not a game patch.
* `tests/ipc-3.0/dxvk-direct/s1_v4_texture_stateblock.cpp` adds a
  D3D9 StateBlock Apply **barrier** outside the direct batch, a single
  direct batch containing `SetTexture(0,null)` followed by
  `SetTexture(0,texture)`, four fresh resource lifetimes, full
  128x128 pixel parity, UID replies, wrong-kind preflight and malformed
  trailing-data rejection with `executed=0`. StateBlock itself is
  **not** yet an optimized native opcode.
* `tests/ipc-3.0/dxvk-direct/s1_shader_constant_pixels.cpp`
  creates real non-null VS/PS and uses actual VS register c5 and PS c2
  to change rendered output. Ordinary D3D9 constant setter calls
  immediately before a v3 direct Draw are compared with the normal
  Draw, and a deliberately wrong constant must change pixels.
  **ShaderConstants do not yet have a direct receiver opcode**.
* `.github/workflows/ipc-3-s1-render-coverage.yml` builds a pinned
  public x64 DXVK/MSVC DLL, checks v3+v4 exports separately and runs
  the above against Lavapipe, with dedicated workflow scope.

## Verified first independent real DXVK gate

GitHub Actions [S1 CI #48893483187](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48893483187) is **SUCCESS** at source SHA `e226a7c5e0b415bef6756d909cacbc652a5757cf`. This is a real x64 custom DXVK / Lavapipe / MSVC execution, not a source-only check. It recorded:
- `C61_REAL_DXVK_V3_AND_V4_SEPARATE_EXPORT_ABI_PASS`.
- Four `C61_REAL_DXVK_TEXTURE_V4_DRAW_PIXEL_PARITY_PASS` events, each 128×128 full-frame match with 4,753 colored pixels and hash `6b50508d8d5f004b`.
- Four `S1_REAL_DXVK_TEXTURE_V4_STATEBLOCK_PIXEL_PARITY_PASS`, null/rebind, malformed preflight and `executed=0`.
- Four `S1_REAL_DXVK_SHADER_CONSTANT_DEPENDENT_PIXEL_PARITY_PASS` events, plus negative control.

**Important boundary:** those initial shader constant pixels use ordinary D3D9 setters before the v3 direct Draw. This gate proved constant-sensitive rendering, NOT direct constant submission.

## Next S1 v5 shader-constant direct proof (experimental, distinct from green v4)

An independent `LdbDxvkQueryShaderTextureDrawBatchV5` capability is being
developed, with ABI 5 / fingerprint `0x51515635` and the pinned original
Bridge VS/PS float constant opcodes 142/157. A bounded record holds the
original `(StartRegister, Count, Count*float4)` values; values are parsed
and preflight-checked before any native setter/Draw. The DXVK internal
execution under the batch device lock uses the existing true
`SetShaderConstants<...>` method, not another public D3D9 call. No
production source or v3/v4 receiver was modified.

The new `s1_v5_shader_direct_pixels.cpp` fixture writes deliberately wrong
public VS/PS constants, submits correct values in one native Draw batch,
then checks full pixels and `Get*ShaderConstantF` state. A variant with
mutated *native constant payloads* must paint different pixels. Invalid
constant count must reject with `executed=0`; v3/v4/v5 exports must all
remain independently negotiable. **Validated** by real DXVK/Lavapipe Windows CI #48895606100; its
exact source SHA and scope are recorded below.

## Strategy 2.0 sync: Remote-DXVK, S1 continuous-render execution

The controlling plan is [IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md at
`experimental/ipc-3.0-pscs`](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/blob/experimental/ipc-3.0-pscs/docs/IPC-3.0-MAIN-SUBNODE-EXECUTION-PLAN.md),
content blob SHA `fa736a3f0573ddff3859efc27d78abd5c29d1c2e`, **version 2.0,
2026-12-11**. The integration branch owns the roadmap; no old local
subnode copy overrides that plan. S1 supplies proven isolated render
semantics and the evidence needed to choose the next opcode **by measured
frequency/cost of interruptions**, not by ability to grow the opcode list.

### Second independent real-DXVK validation: v5 direct VS/PS constants

[S1 Windows CI #48895606100](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48895606100)
is **SUCCESS** at commit `170c09ec582c0313e1ab96bcf75477207599f7a6`.
This is the pinned public x64 DXVK DLL built using MSVC and executed
against Lavapipe, **not** a paired Bridge or real-game benchmark.

- `S1_REAL_DXVK_V3_V4_V5_SEPARATE_EXPORT_ABI_PASS`: all three independently
  negotiated capabilities remain present; v3 and v4 are unchanged.
- Four `S1_REAL_DXVK_V5_DIRECT_SHADER_CONSTANT_PIXEL_PARITY_PASS` events:
  128×128 full-frame equality to ordinary D3D9, 5,253 colored pixels,
  identical hash `4d0dc1af4fa23e6d`, VS register c5 + PS register c2.
- `S1_REAL_DXVK_V5_SHADER_CONSTANT_NEGATIVE_CONTROL_PASS`: modifying only
  the **native batch constant values** changes pixels; malformed constant
  count rejects with `executed=0`. Public D3D9 getters read back
  the values actually written by the native receiver.
- Previously proven v4 direct texture/StateBlock boundary and original
  scalar constant-sensitive tests re-ran and passed in the same job.

An additional v5 adversarial gate was subsequently authored at commit
`f2024cdad433cd3db4f72f7aef8ba6d73e5e83ad`: checks nine separate
wrong-size, range, count, object and trailing-garbage cases. Before each
test the Draw-state and VS/PS registers are primed to detect partial
mutation. **This extension is not proven until a separate exact-head
Windows job logs `S1_REAL_DXVK_V5_ADVERSARIAL_ZERO_SIDE_EFFECT_PASS`.**

### Read-only contiguous execution / barrier evidence

The version-2.0 offline tool `scripts/s1_direct_coverage.py` accepts an
**existing, ordered JSONL snapshot** with `seq`, `frame`,
`device`, `opcode` and optionally `epoch`, `preflight_ok`,
`route`, `fallback_reason`, `fallback_wall_ns`.
It cannot capture, replay, change, or time a running game. It exposes
stage-specific *opcode* eligible-record share, consecutive intervals
with Draw, interval length, draw density, 128-record-boundary risk, and
explicit fallback reasons with separate sample distributions. An
**observed** direct Draw share is included **only** if every Draw in
the capture is labeled by the recorder. Missing costs are `null`;
overlapping timings are never summed to manufacture frame savings.

- v3: state, sampler, stream, VB/IB, VS/PS, Draw.
- v4: v3 plus texture opcode 113.
- S1 v5: v4 plus VS/PS float constants opcodes 142/157.
- **Draw denominator correction:** the original pinned public Bridge enum
  also includes `DrawPrimitiveUP` (131), `DrawIndexedPrimitiveUP` (132),
  `DrawRectPatch` (163), and `DrawTriPatch` (164). They are included
  in observed D3D9 Draw totals and treated as *unsupported native barriers*,
  rather than excluded to inflate Direct Draw share. The receiver currently
  supports only opcode 129/130 Draw. Distinct Remix API DrawInstance calls
  are not silently conflated with D3D9 Draw.
- All other opcodes remain **barriers** in the static profile, not assumed
  irrelevant or safely removable. `preflight_ok=false` forces a barrier
  despite otherwise eligible opcode.
- Optional float-constant metadata (`constant_start`,
  `constant_count`, `payload_bytes`) is checked against the actual
  S1 v5 receiver format: 1..14 float4 vectors per native record,
  VS 256-register and PS 224-register limits, and exactly
  `8+16*count` native bytes. Violations are flagged as prospective v5
  barriers. Missing payload metadata is separately counted as unknown.
- The offline Python tests verify three profile differences, observed route
  nullability, malformed input, register-range/count/byte limits, unknown
  payloads, cross-device/Reset boundaries, and the 128-record batch cap.
  [CI #48902082434](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48902082434)
  passed **10/10 tests**, SHA
  `603b8987c80a2b5f4d5023d0e2802475c24fe5fd`. This uses
  **synthetic fixtures, not game performance data**.

Run read-only offline analysis on a real ordered capture, if available:

```sh
python scripts/s1_direct_coverage.py --input evidence-ordered.jsonl --output s1-continuity-report.json
```

Synthetic example (not a game observation):

```json
{"seq":1,"frame":42,"device":"example","epoch":0,"opcode":142,"constant_start":5,"constant_count":1,"payload_bytes":24}
{"seq":2,"frame":42,"device":"example","epoch":0,"opcode":130,"route":"direct"}
```

Actual direct Draw share is output only if **every** Draw has its true
`route`; real fallback cost requires measured `fallback_wall_ns`
samples and `fallback_reason` labels. Missing data remains null.

### Alignment with S4's actual low-overhead M75 route receipt

S4's independent `scripts/m75_review.py` consumes real bounded per-session
Host counters `route.direct`, `route.native_scalar`,
`route.generic_scalar`, `route.executed_draws`, and
`route.duplicate_uid_count`, with explicit Reset epochs. That route
summary remains the **authoritative practical route share** in timed A/B
runs. The S1 per-command JSONL input is *optional offline diagnosis* and
does **not** justify per-Draw text instrumentation in an M75 timed run.
S1 opcode-level intervals and S4 actual route/presented-time outcomes
must not be fused without verified common session/device/epoch identity.
This preserves M75's low-overhead measurement contract.

**Immediate M/S4 integration request:** when low-overhead route evidence
is available, preserve the true original sequence with frame/device/Reset
generation and Draw route. Capture only at a known low-overhead point;
do not turn on per-Draw string logs for formal timing. Feed existing
snapshots to this standalone analyzer, then prioritize only interruptions
with both measured frequency and independently attributable cost.
S1 does not edit M/S4 runtime instrumentation or common Host routing.

## S1 v5 follow-on real-renderer gates (2026-12-11)

- [Live DXVK CI #48902109028](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48902109028)
  **passed**. It built the actual pinned public MSVC x64 DXVK and executed
  four cycles of each: nine malformed constant/header/object/length
  preflight cases with no changes to D3D9 state; a native 14-vector
  VS constant range with an overlapping later c5 update and surviving c18;
  the v5 full-pixel parity (5,253 colored pixels,
  hash `4d0dc1af4fa23e6d`). v3/v4 exports and texture tests remained
  green. This pass is **not** a game performance or paired-process result.
- `tests/ipc-3.0/dxvk-direct/s1_v5_shader_stateblock_reset.cpp`
  adds a separate *new* real-DXVK fixture: two Draws in one v5 submit
  with VS/PS changes between the Draws, matching ordinary D3D9 full pixels;
  StateBlock Capture/Apply as an ordered scalar fence, followed by a
  native v5 Draw **without resending any shader constants**; StateBlock
  recapture of the opposite values and native v5 re-entry; and a genuine
  same-device `IDirect3DDevice9::Reset` after the second of four cycles.
  Device/default-pool resources and declarations are recreated after Reset,
  with original resource IDs deliberately reused. Unlike the older
  resource-recreation-only tests, this invokes the actual D3D9 Reset API.
  Runtime results are **pending** exact-head CI; no claim of success before
  actual pixel/Reset logs are captured.
- Independent [fast MSVC source CI #48905999146](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48905999146)
  **passed** compilation of all five separate C++ fixtures under the
  Windows SDK. That reduces turnaround before full DXVK compilation;
  it does not prove execution or Vulkan raster correctness.

The v5 receiver remains separate ABI 5 / fingerprint `0x51515635`,
not M's independently named VB/IB Upload v5. StateBlock operations are
**barriers**, not assumed native commands. S1 will hand M only the
independently verified capability/receiver contract and required fences;
M owns paired x86/x64 Host integration and rollback.

## S1 2.0 combined program/texture proof queue

`tests/ipc-3.0/dxvk-direct/s1_v4_multitexture_stage.cpp` now tests
real two-stage FFP texture modulation, two independently created
same-device textures, native null/rebind on stages 0 and 1, matching
ordinary D3D9 pixels, texture-stage-1 removal changing pixels,
StateBlock Capture/Apply barrier, wrong resource-kind full-batch
preflight and recycled original resource IDs across four lifetimes.

`tests/ipc-3.0/dxvk-direct/s1_v5_texture_shader_combo.cpp` independently
tests **one native v5 batch that uses all of the following together**:
nonnull vertex and pixel shaders, VS c5/PS c2 float constants, a
real UV-sampled texture bound with original opcode 113, typed VB/IB,
and indexed Draw. It compares all 128×128 pixels against ordinary
D3D9. Two independent negative controls remove the typed texture
binding or change only the *native* PS float4 payload, respectively;
both MUST change actual pixels. Four cycles recycle the same resource
IDs and validate per-command original UID/HRESULT. No source/data in
these tests is derived from game implementation.

Both additional CI probes are linked to the isolated S1 pinned DXVK
workflow; latest relevant runs are
[real renderer](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906685148)
and [fast source compile](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906679525).
**Pending validation: neither is a PASS before the exact-head CI
completes.** To avoid repeated costly full DXVK compilation when
multiple S1 commits are made, the real-renderer workflow now uses a
branch-scoped concurrency group with `cancel-in-progress`; the newest
branch code supersedes older jobs *using the same concurrency key*.
The deterministic existing v3/v4/v5 checks remain part of this CI.

## Complete independent combined-receiver sign-off · 2026-12-11

[**S1 pinned MSVC x64 DXVK+Lavapipe CI #48906685148 — SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906685148)
validated exact test/receiver SHA
`40f128c301b4c342267da193f83780292746285c`.
This is a real compiled custom DXVK, **not** a simulated renderer,
paired x86 Client/x64 Host, or actual L4D2 game benchmark.

Verified per four independent live cycles:

| Test | Observed CI signature / results |
|---|---|
| v4 independent Stage 0 + Stage 1 textures, StateBlock/null-rebind | `S1_REAL_DXVK_TEXTURE_V4_TWO_STAGE_PIXEL_PARITY_PASS`, 4/4; colored=4753; hash `1730555fb39daa51` |
| v5 direct two Draws in a **single** native submit with VS/PS constant changes between | `S1_REAL_DXVK_V5_CONTIGUOUS_TWO_DRAW_PARITY_PASS`, 4/4 |
| Scalar StateBlock Capture/Apply followed by native Draw without re-uploading shader constants | `S1_REAL_DXVK_V5_STATEBLOCK_CAPTURE_APPLY_PARITY_PASS`, 4/4 |
| True same-device `IDirect3DDevice9::Reset`, after second cycle; resource ID reuse and subsequent renders | `S1_REAL_DXVK_V5_ACTUAL_D3D9_RESET_PASS after_cycle=1` |
| v5 true UV-sampled texture + nonnull VS/PS + PS/VS constants + typed VB/IB+Draw in **one** native submission | `S1_REAL_DXVK_V5_TEXTURE_SHADER_COMBO_PARITY_PASS`, 4/4, colored=5253; hash `a766cb1e2b3e914d` |
| Removing the native texture or changing only the native PS float4 | `S1_REAL_DXVK_V5_TEXTURE_SHADER_FLOAT_NEGATIVE_CONTROLS_PASS` |
| Legacy ABI v3/v4, v4 original texture pixels, v5 14-float4 overlap and invalid preflight | Original real-DXVK probes still pass in **the same** run |

The x64 receiver can now be considered **isolated rendering semantics
ready for an M-owned feature-gated integration attempt** for the tested
opcodes and resource kinds. It is **not** proof that a Client-published
IPC command is decoded in that receiver, that scalar and direct Draw
routes are exclusive end to end, or that Host+DXVK total work is lower.
S1 must not extend unmeasured opcodes without new interruption/fallback
evidence. S4's bounded executed-Draw receipts and actual presented-frame
timing remain authoritative for acceptance/performance decisions.

## Pinned x64 DXVK local execution-cost screen — pending measurement

After passing *correctness*, the S1 branch now tests the **actual source
of possible downstream savings**, without extending the receiver's
opcode list. The opt-in real-DXVK probe
`s1_v5_texture_shader.exe <custom-dxvk-d3d9.dll> --local-cost`
compares three ways to execute **identical** 14-command/Draw workloads:

| Label | Real x64 DXVK code path | 128 Draw trial |
|---|---|---|
| `scalar14` | Ordinary `IDirect3DDevice9` public setters and Draw | 128×14 public calls |
| `native14` | Experimental S1 receiver, 14 records + one Draw per submission | 128 direct calls, same 1792 records |
| `native112` | Experimental S1 receiver, eight Draws/112 records per submit | 16 direct calls, same 1792 records |

It warms up all three, then runs **six alternating forward/reverse three-mode trial sets**
under the same actual resource objects, shaders, texture contents, draw
geometry, presentation parameters and pinned software Vulkan runtime.
Every trial starts with the same clear and must reproduce **the same
128×128 full-frame rendered pixels**. The benchmark uses one QPC span for
the CPU-side API/receiver **submission wall** and another, overlapping
span from initial clear through `EndScene` and synchronous
`GetRenderTargetData`. The second is not actual Present/display timing.

The fast source-only MSVC gate
[CI #48908423207](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908423207)
is **SUCCESS** for the new probe. Independent strict review
`scripts/s1_review_local_dxvk_cost.py` ensures exactly 18 measured
samples, matching compiled medians, ordered six balanced triples,
nonnegative and noncontradictory time fields, and exact 112-record group
cap. Python parsing tests (6) passed alongside 14 continuity tests in
[CI #48908506869](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908506869).
A built-in local-only directional hint requires positive reductions in
at least five of six pairs for **both** submission and completion, and
at least 5% median improvement. Anything else is inconclusive/negative;
even a hint is not a throughput, game performance, or release gate.

The actual real pinned-DXVK result and artifact are checked in
[CI #48908527293](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908527293).
**No cost number is claimed before that CI completes.**

Fundamental limits: the study has no x86 Client, PSCS publishing, x64
Host scalar route, real GPU driver or physical presented frame; QPC
wall spans can include deferred GPU queue effects. The source command
count and visual work are held constant by design, but the ordinary
D3D9 path and native receiver have different validation sites. The
two measured spans overlap and MUST NOT be summed. Not all native
128-record caps are hit; grouped 112 is one conservative option.

If `native112` fails to beat `scalar14` on these full local measures,
**stop enlarging opcode coverage by inertia**. Request S3 Host-side
attribution and S2 source-side reducibility evidence before new S1
execution experiments. Even if `native112` wins in this lab, actual
M/S4 paired workload, equivalent normal-scene behavior and physical
presented-frame tails are mandatory to claim user benefit.

## First real x64 DXVK downstream cost result — NEGATIVE (2026-12-11)

[**Real x64 DXVK/Lavapipe CI #48908527293 — SUCCESS**](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908527293),
tested source/workflow SHA `91afc78fb41a8f4e3e379ff3a714227efd362263`.
The strict reviewer accepted all **18** measured 128-Draw trials, the
matched pixel hashes in all three paths and the exact compiled
medians; `native14=inconclusive_or_negative` and
`native112=inconclusive_or_negative`. The timings below are in
**microseconds per 128 real Draws**, medians over six forward/reverse
triplets, and are from a **local x64 DXVK fixture only**.

| Real same-input mode | CPU submit wall median (μs) | Full clear→EndScene→synchronous RT readback median (μs) | Submit relative to public scalar |
|---|---:|---:|---:|
| `scalar14` (public D3D9, 14 commands/Draw) | 56.20 | 2,470.95 | baseline |
| `native14` (v5 14-record submit each Draw) | 181.00 | 2,712.95 | **3.22× slower** |
| `native112` (v5 112-record submit / 8 Draws) | 139.90 | 2,668.35 | **2.49× slower** |

For true same-pair (not simply median ratios), `native14` is slower
in **6/6** submission and **6/6** complete trials. `native112`
is slower in **6/6** submission and **3/6** complete trials. The
complete-readback medians (about 8–10% higher) have noticeable variation
and are **not** evidence of a stable displayed-frame regression.
The submission CPU overhead, however, is consistently adverse in this
specific static-state synthetic load.

**Reason NOT to extrapolate:** the original workload sets the *same*
RenderState, same texture, same VS/PS programs, same VS/PS constants
and unchanged VB/IB on each Draw. Ordinary public DXVK D3D9 setters
can hit inexpensive same-state paths, while the S1 receiver still
validates a bounded packet and authenticates typed COM refs per
`submit`. This is a valid comparison of one exact workload, but
not an accurate model of frequent real-game state churn or the Host's
independent preflight. It cannot establish a negative or positive
game FPS effect. S1 remains default OFF; **adding more opcodes or
increasing arbitrary batch limits is not justified** by this result.

**Important single-lock experimental limitation discovered in source audit:**
the local S1 fixture creates its D3D9 device using
`D3DCREATE_SOFTWARE_VERTEXPROCESSING`, without
`D3DCREATE_MULTITHREADED`. In the exact pinned public DXVK revision,
`D3D9DeviceEx` initializes `m_multithread` from
`BehaviorFlags & D3DCREATE_MULTITHREADED`, and
`LockDevice()` acquires that mode-dependent guard. Therefore the
static 3.22× / 2.49× numbers do **not** demonstrate the cost of repeated
enabled D3D9 device locks versus S1's single-lock strategy. They
primarily compare the public setter/state fast path with the receiver's
extra authenticated resource/payload preflight and native parsing.
Actual production Host device flags are **not established** by this
x64-local fixture. Any future enabled-MT test must be paired, use
identical rendering settings, and explicitly report the flag; no
runtime D3D9 thread policy change is recommended on this basis.

**Next discriminating experiment:** preserve all 14 original commands
and visible Draw order but alternate *genuine* texture identity and
float VS/PS register values each Draw, comparing the same three paths.
If even this high-churn local x64 test has no stable net win, S1's
single-lock/direct-coverage approach should be *paused* until S3
independently quantifies typed COM validation, Host lookups/credits and
DXVK execution as disjoint phase timings. The real M75/S4 process
route and physical displayed-frame P99 remain needed for any claim.

### High-churn verification gate — corrective CI rerun

The first high-churn actual DXVK
[CI #48911692869](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48911692869)
**FAILED in the new Python receipt parser, not DXVK**: pinned
DXVK compiled, original v3/v4/v5 raster, VS/PS/texture/StateBlock/Reset
regressions all passed; the ordinary static cost run also produced all
18 measured records and matching medians (`scalar14=63.20 µs`,
`native14=199.55 µs`, `native112=136.50 µs`). The new strict
reviewer incorrectly anchored a regex to the **end of the entire
multiline log** rather than each sample line. It therefore rejected
the genuine static file before high-churn execution began; **no
high-churn pixels or timing were measured by this failed CI**.

Fixed `scripts/s1_review_local_dxvk_cost.py`: both records and median
patterns use `re.MULTILINE` and optional Windows `\\r` before line
end; the static/churn explicit labeling, 18/18 samples and strict
mixed-log refusal stay intact. Parser-only audit
[CI #48915572571](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915572571)
is **SUCCESS**. The actual pinned DXVK complete rerun
[CI #48915595313](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915595313)
runs both static and alternating real-texture/VS/PS workloads; its
actual-churn result remains **pending**, not assumed green.

## Evidence interpretation / known gaps

A successful C61 source overlay does **not** prove the DLL compiles or
that texture pixels are equivalent. Only a green, exact-head Windows
workflow including live v4 export and all three executable probes
establishes the independent x64 DXVK S1 gate. Early CI
#48893063685 was blocked by a Windows Ninja-relative
`glslangValidator.exe` path; CI #48893280813 exposed a Meson
`-j` argument ordering error. Both are infrastructure/compiler-command
issues, not evidence that rendering or the v4 implementation is correct.
The isolated S1 workflow is the authoritative status source.

Unproven: genuine paired x86 Client/x64 Host dispatch of S1 v5 shader
constants; native StateBlock protocol;
failing Reset/device loss and concurrent release; all texture kinds
and multiple texture stages; any game/frametime improvement. Existing
C60 paired-Bridge Reset pixels still used **legacy** SetTexture.

## Minimal integration proposal for M (not applied)

1. Do **not** alter `LdbDxvkQueryResourceDrawBatchV3` or existing
   DXVK v3 ABI. Negotiate separate `LdbDxvkQueryTextureDrawBatchV4`
   with ABI=4 and fingerprint `0xC6106963`; require exact match.
2. For opcode 113, retain the existing `(Stage,ResourceId)` x86
   payload. Host snapshots a typed x64-local `IDirect3DBaseTexture9`
   COM reference (kind 5), same-device identity and bounded lifetime.
   Never send native COM pointers through IPC.
3. Before submitting any batch, perform full preflight; preserve
   per-record UID/HRESULT, contiguous Draw order, null binds,
   Reset/resource-generation fences and original fallback **before**
   native execution. Never replay a partially executed batch.
4. StateBlock Capture/Apply/Release and six shader-constant setters
   remain ordered scalar barriers until independently versioned
   direct receiver functionality and real pixels prove equivalent.
5. Integration only after M's true two-process receipt and a matched
   ordinary-vs-direct workload, then a single combined actual game
   run. Synthetic pixel parity or elapsed QPC time is not game FPS.

Source license boundaries: only pinned publicly available DXVK and
public NVIDIA Bridge definitions; no proprietary or game source.

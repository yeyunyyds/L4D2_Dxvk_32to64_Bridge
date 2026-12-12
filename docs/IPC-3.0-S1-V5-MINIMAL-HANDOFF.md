# S1 → M · Minimal independently proven DXVK shader-float direct receiver

**Plan:** Remote-DXVK 2.0, integration plan blob
`fa736a3f0573ddff3859efc27d78abd5c29d1c2e`.
**Owner:** S1 research branch `research/ipc3-s1-render-coverage`.
**Status:** isolated live x64 DXVK+Lavapipe semantics **proven**,
paired x86 Client / x64 Host consumption **NOT proven**, game performance
**unmeasured**. This is a **draft-only review/handoff** in PR #32, not a merge authorization or release.

## Validated receiver

- Independently negotiated `LdbDxvkQueryShaderTextureDrawBatchV5`;
  ABI `5`, fingerprint `0x51515635`. The implementation is
  `experiments/ipc-3.0/dxvk-direct/s1_v5_shader_receiver.{h,cpp}`,
  composed by `scripts/s1_prepare_dxvk_shader_v5.py` after v4.
- The receiver extends independently the pinned v3/v4 native records
  with public original Bridge opcode 142 `SetVertexShaderConstantF`
  and 157 `SetPixelShaderConstantF`. It DOES NOT add I/B shader
  constants or StateBlock operations. **M's VB/IB Upload v5 is
  a different capability; do not reuse its symbols, version negotiation
  or payload interpretation.**
- Native constant record has original 16-byte header
  `{opcode:u16,lane:u16,uid:u32,object:u32,bytes:u32}`, followed by
  `{startRegister:u32, vector4Count:u32, float4[vector4Count]}`.
  Exact `bytes=8+16*vector4Count`, `1 <= vector4Count <= 14` and
  `bytes <= 256`. The pinned VS register range is
  `0..255` (`start+count <= 256`), PS `0..223`
  (`start+count <= 224`); no unbounded copies or pointer payloads.
- The ResourceRef array is x64 Host-local only. It may contain typed
  `IDirect3DVertexBuffer9`, `IDirect3DIndexBuffer9`, nonnull
  VS/PS shader and `IDirect3DBaseTexture9` pointers resolved from
  original x86 resource IDs. **Never put raw COM pointers in PSCS IPC**.
  Same-device COM ownership/QueryInterface and unique resource IDs are
  validated before the first native mutation.
- Preflight rejects the entire batch on malformed record count,
  alignment, payload length/range, object ID, wrong resource kind,
  duplicate `(resource ID, type)` sidecars, unknown opcode or stale device.
  **Important: this receiver does not itself enforce global UID uniqueness
  or monotonicity across native batches; M must enforce UID/exclusive
  execution at its shared Host route boundary.** It reports `executed=0`
  when rejecting before any mutation. A partially executed/unknown
  batch must **never be scalar-replayed**. Preserve original UIDs
  and each HRESULT in order. The receiver runs its internal setters and
  Draws under one DXVK device lock; M must not nest another DXVK device
  lock around this call.

## CI evidence and verified limits

- [S1 real x64 DXVK #48895606100](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48895606100):
  full-frame parity vs ordinary D3D9 for VS c5/PS c2, 4 fresh resource
  generations, 5,253 colored pixels and hash
  `4d0dc1af4fa23e6d` each; wrong native values change pixels;
  public `Get*ShaderConstantF` returns native-written values; v3/v4/v5
  exports negotiate separately. Source SHA
  `170c09ec582c0313e1ab96bcf75477207599f7a6`.
- [Extended S1 real x64 DXVK #48902109028](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48902109028):
  9 adversarial preflight cases in each of 4 cycles, rejected without
  visible side effects; one maximum 14-float4 VS range and overlapping
  c5 last-write-wins with c18 preserved in all 4; original v4 texture
  tests remain green. Source SHA `e9174aef0ac0f8b079c8beca6ac96fc01f07ebb7`
  (the tested behavior originated in `505c01c8`).
- [S1 exact-head pinned real DXVK #48906685148](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48906685148)
  **SUCCESS**, source `40f128c301b4c342267da193f83780292746285c`:
  v4 dual Stage0/1 textured raster (4/4 hash `1730555fb39daa51`);
  v5 two Draws in one native submit with changing shader float constants;
  StateBlock Capture/Apply then native Draw without resending constants;
  actual same-device D3D9 Reset with resource-recreated follow-on Draw;
  v5 single-submit *combined* real UV texture, nonnull VS/PS, VS c5 and
  PS c2, VB/IB and Draw (4/4 colored=5253,
  hash `a766cb1e2b3e914d`), including texture/PS constant negative
  controls. These exact tested x64 semantics are accepted in isolation.
  They do not establish x86 Client/x64 Host integration, FPS gain or a
  real device-loss path.

## Minimal M opt-in and barriers (proposal only)

1. **Do not touch the stable ABI v3 receiver.** Keep M74 v4
   `SetTexture` first and separate. Negotiate v5 only on a matched
   custom DXVK after validating receiver size, all opcode fields,
   fingerprint and SHA. Default must remain original Host scalar.
2. Source x86 ShaderConstantF API is not itself an immutable native
   payload. Once the existing Host identifies a validated
   original-UID command, it must encode the exact bounded v5
   canonical float layout while retaining original UID/HRESULT
   expectations. Do not split one generic ShaderConstantF call into
   multiple synthetic-UID v5 records to bypass 14-vector bounds.
   If `count>14`, payload unknown, or no feature handshake: fence and
   use the original scalar command **before** any direct execution.
3. StateBlock Create/Begin/End/Capture/Apply, `Get*ShaderConstant*`,
   Reset, unexpected resource lifetime events, unknown opcodes,
   `Set{Vertex,Pixel}ShaderConstant{I,B}`, DrawUP and Patch commands
   are still scalar/barrier operations. Flush preceding supported
   native segment in order, execute barrier exactly once, then
   re-probe subsequent contiguous supported segment.
4. For every Draw track true executed route, UID, device and Reset
   generation. A Draw cannot execute on both direct and scalar
   routes; no rollback/replay after partial direct execution.
5. Keep telemetry low overhead in actual game A/B. S4's
   M75 bounded per-session executed Draw route summary is the
   performance evidence. S1's optional offline
   `scripts/s1_direct_coverage.py` only classifies opcode barriers;
   synthetic shares or CPU microbenchmarks **cannot establish
   FPS/frametime improvement**.

## Remote-DXVK 2.0: performance scope and stop/go rule

S1 v5 replaces per-command Host D3D9 `Set*ShaderConstantF` dispatch
and per-command DXVK frontend lock ingress with a bounded, single-lock
internal setter+Draw execution. It **does not** erase the original x86
game's API call, x86 Client shadow/validation, UID allocation, original
IPC bytes, Host lookups or the actual DXVK shader-constant data update.
It is therefore not a general CPU-work elimination mechanism; extra
per-batch preflight and typed COM validation can offset dispatch savings.

The archived C43 high-stress ON-window counters report roughly
327,945 Host ShaderConstant calls/s and 183k TextureBinding calls/s;
their combined *instrumented* Client submit spans total approximately
0.1298 seconds of accumulated CPU span per second (about
5.65 ms/Present proxy). This **is not** a recoverable downstream DXVK
budget: those are source-side and diagnostic measurements, not a
per-frame independent critical-path timing. Do not apply 46% source-side
span share as a predicted S1 v5 FPS improvement.

**First verified local cost decision (not game performance):** the first
real x64 DXVK static-state 18-sample CI
[#48908527293](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908527293)
compares 128 Draws with 1,792 original setter/Draw commands,
yielding scalar14=56.20 μs, native14=181.00 μs and native112=139.90 μs
median CPU submit spans. Both native paths are **6/6 worse** than public
D3D9 in paired comparisons. The higher grouped Direct cost is not a
Host/Client game regression: it lacks IPC and uses non-multithreaded D3D9
creation. The pinned public DXVK skips unchanged VS/PS constants when
`UpdateStateConstants` says no data changed. This original static
workload repeats exactly the same c5/c2 values. The S1 native path
still performs full typed resource authentication and reads each
native record even when state does not change.

An extremely rough *linear timing decomposition*, **not a validated
CPU stage attribution**, is: eliminating 112 native submissions by
grouping 8 Draws reduces the measured local CPU span by 41.1 μs,
or ~0.37 μs per avoided submission under constant load/implementation.
That leaves 139.9 μs total for 16 grouped submits and 1,792 records;
it is **not** justified to assume that caching typed QI alone would
erase the remaining gap, nor to add nested Host/GPU timings.

A subsequent same-CI independent workload alternates two genuine
same-device texture objects and two distinct VS/PS float4 constant
values on every Draw. This removes the unchanged shader-constant
fast-path ambiguity while retaining identical original command counts,
real pixels and the same Direct routing semantics. Its real DXVK
result remains pending
[#48911692869](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48911692869);
the combined and standalone local MSVC source checks have passed.
Only **within-workload** comparisons are order-balanced; avoid
attributing across-run shifts in the static/churn absolute times to
the algorithm.

Go/no-go after M75/S4 route receipts:
- If constant/texture barriers frequently interrupt a large share of
  verified real Draws **and** the Host+DXVK matched workload shows
  reproducible end-to-end CPU reduction without x86 ordinary-scene
  regression, S1 may extend only the measured high-cost missing opcode.
- If direct Draw share improves but complete Host+DXVK CPU time or
  presented-frame tails do not, **stop expanding this receiver** and
  investigate duplicated validation, data motion or S2 source-side
  eliminability before adding opcodes.
- If most constant records exceed the validated 14-vector bound,
  treat them as scalar before execution and record their sizes; do
  **not** silently split commands or report v5 coverage for them.
- Unknown or absent real-game timing is `null`, not zero. Synthetic
  DXVK correctness CI cannot resolve game bottlenecks.

## Rollback / isolation

The entire S1 v5 path is only an independently negotiated
x64-local export compiled into disposable pinned public DXVK.
A missing/mismatched capability or any preflight failure routes
to pre-existing scalar logic **before executing anything**.
Do not turn on by default. No shared M Host, x86 Client, protocol,
release tags, main branch or game-source-derived content was edited.

**Next acceptance needed from M:** a separate genuinely paired
x86→x64→custom-DXVK 3-route opt-in run including texture v4 and float
constants v5, Reset both sides, matching baseline pixel hashes,
per-Draw direct/native/generic route accounting, and exact original
UID/HRESULT. S1's independent x64 proofs are necessary but not
sufficient for M acceptance.

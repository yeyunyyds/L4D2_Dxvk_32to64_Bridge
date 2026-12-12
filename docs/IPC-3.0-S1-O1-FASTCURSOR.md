# S1 O1 · Native v5 reduced-copy cursor decoding (isolated experiment)

**Owner:** S1, child branch `research/ipc3-s1-v5-cursor-overhead` based on the independently tested [S1 shader/texture v5 Draft PR #32](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/32).
**Scope:** pinned public x64 DXVK and isolated receiver. Default Bridge/Host/Client and shipping code are untouched. O1 is **an experimental source transform, not a confirmed speedup**.

## Why this exact change

The actual same-input x64 DXVK three-way ABBA test
[CI #48908527293](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908527293)
measured CPU submit wall median /128 Draw:
`scalar14=56.20µs`, `native14=181.00µs`, `native112=139.90µs`.
The two direct paths lost in 6/6 paired CPU-submit trials. Pixel results
matched perfectly, but the workload repeatedly submitted identical
public D3D9 state; the device did not specify
`D3DCREATE_MULTITHREADED`. Thus this is **not** an empirical Host or
actual-game route result.

Source inspection found two O1-specific, unconditionally repeated
data-motion points in the isolated S1 v5 receiver:

1. Every record (even short RenderState/SamplerState/Draw commands)
   initialized a `uint32_t data[64]` in complete preflight and copied the
   full payload, despite resource lookup only needing small fixed fields.
2. The copied v4 `D3D9DeviceEx` executor promoted
   `uint32_t f[6]` to `uint32_t f[64]` and copied every payload to it.
   Float VS/PS constants were copied **again** into the correctly aligned
   local `float constant[4*14]` buffer.

## Implemented small, reversible research delta

- Outer complete preflight still validates `payloadValid` and all
  records before any mutation, including count, bound, every typed QI,
  same-device ownership, opcode/object ID and resource-kind consistency.
  Original per-record UIDs/HRESULTs are preserved, but **the receiver
  does not independently enforce global UID uniqueness across batches**:
  M owns execution-route exclusivity and UID attestation.
- For resource-binding opcodes only, copy a checked maximum of 24 bytes
  into `uint32_t data[6]` for resource-id lookup. No full temporary
  initialization or unnecessary float payload copying in preflight.
- For original nonconstant commands, read at most six DWORDs directly
  into the 24-byte `f` array in the locked executor. For validated
  `SetVertexShaderConstantF` and `SetPixelShaderConstantF`, copy only
  the two fixed DWORDs `(start,count)` into `f`, then copy the exact
  original float array **once** from `payload+8` into an aligned local
  array. Preserve the original setter and HRESULT semantics.
- **No** changes to the ABI v5 version/fingerprint/export, header or
  original opcode IDs; **no** global resource cache, synthetic COM
  pointer in x86 IPC, omitted QI, changed Draw order, synchronization
  bypass, or partial native replay.

## Comparison and gates

**Required for acceptance:** the same complete real x64 DXVK CI must
pass v3/v4/v5 ABI compatibility, four-cycle pixel parity, negative pixel
controls, nine malformed preflight zero-side-effect conditions,
StateBlock Capture/Apply, actual Reset and two Draws in one native
batch, both `--local-cost` static and `--local-cost-churn` actual
texture/VS/PS float replacement, each six AB/BA sets with strict
18-sample JSON review. **Full-pixel correctness precedes cost.**

O1 optimization CI:
[real DXVK #48915779269](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915779269)
— status pending. Baseline same-workload unoptimized CI:
[#48915595313](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48915595313)
— status pending. Separate runner runs are **not randomized A/B
against each other**; don't calculate an end-to-end game FPS gain from
their absolute wall-clock deltas. A large consistent reduction merits
a same-binary selectable A/B test and M/S4 routed Host evidence; a
negative/small delta stops O1. No further opcode coverage without
evidence of actual interruptions.

**Stop conditions:** any pixel/HRESULT mismatch, a failed negative
control, altered reset/texture binding, mismatched v3/v4 ABI, a
rejected malformed command with `executed != 0`, or inconsistent
complete preflight. In all cases revert O1 to S1's proven base and
retain it as a **negative result**. Do not optimize away COM ownership
or remove DXVK synchronization to chase the local microbenchmark.

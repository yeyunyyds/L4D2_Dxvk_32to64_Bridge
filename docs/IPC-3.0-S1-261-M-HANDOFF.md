# S1 → M minimal official-DXVK-2.6.1 Shader-v5 handoff

**This is an engineering input, not permission to merge or install in L4D2.**
[Full real x64 DXVK 2.6.1 proof #48939507404](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48939507404)
**SUCCESS**, tested research source SHA
`ddc565d27656d2d5cd4ceab8f9bea75d05f371e6`,
exact official source `2b1a284f8453baa2bd193709b67e5183074c74ba`.
The S1 v5 receiver is graphically correct in tested isolated
x64 MSVC/Vulkan, including two-stage texture, VS/PS float,
StateBlock and real Reset, but **local Direct CPU submission cost is
larger** than ordinary DXVK in every 6/6 paired static and
every 6/6 paired high-state-churn trial. Do not turn it on by default.
It has **never executed original x86 Client→x64 Host shader-v5 Draws**.

## Versioned entrypoint & supported subset

- x64-local DLL export `LdbDxvkQueryShaderTextureDrawBatchV5`;
  call with `ldb_s1v5::Abi=5` and
  `ldb_s1v5::Fingerprint=0x51515635u`, reject incompatible
  or absent `ReceiverV5::size`, opcode list, limits or pointer.
  **Do not substitute the different C62 VB/IB Upload-v5 ABI**.
- After full source-side eligibility check, call synchronous
  `ReceiverV5::submit(IDirect3DDevice9*, deviceObjectId,
  recordBytes, totalBytes, recordCount, localResources,
  resourceCount, perRecordResults, resultCapacity, &executed)`.
  Native record header is 16 bytes and each record includes its
  original opcode/UID/device object ID, with bounded native payload.
- Supported: RenderState, SamplerState, SetTexture incl legal
  stage 0 and stage 1 / explicit null rebinding, SetStreamSource,
  SetIndices, SetVertexShader, SetPixelShader,
  SetVertexShaderConstantF(142), SetPixelShaderConstantF(157),
  DrawPrimitive, DrawIndexedPrimitive. A v5 submit must include
  an actual Draw and must not exceed the **advertised**
  `maxRecords/maxRefs`. Floats are exactly
  `startRegister:u32, vectorCount:u32, float32[4*vectorCount]`,
  `1<=vectorCount<=14`, VS range within 256, PS within 224
  registers and native payload <=256 bytes.
- All other opcodes including StateBlock manipulation/Apply/Capture,
  query, resource creation, public Device Reset/ResetEx, resource
  release and unknown synchronization must be treated as **scalar
  barriers**. Flush preceding eligible prefix while preserving
  ordering and exact UID/HRESULT, then process original command
  and begin a new optional prefix. No moving texture and shader
  constants across an observable barrier.

## Resource, replay and error red lines

1. The x86 Client only sends the **original value-layout bytes,
   real resource IDs and original UIDs**; no COM pointers or x64
   addresses may cross IPC. Only the x64 Host can resolve a resource
   ID to an actual same-device typed COM object and supply it via
   `ldb_s1v5::ResourceRef` for the synchronous native submit.
2. S1 receiver verifies all records and all supplied resource
   QI/types/owning device COM identity **before executing anything**.
   Duplicate `(resource ID, kind)` sidecar entries reject. This
   does **not** prove original global UID uniqueness across submits,
   or that one Draw hasn't already executed in another Host route:
   M must independently enforce these invariants.
3. Only `BadInput`, `WrongDevice`, or `Unsupported` with
   `executed=0` and known no-side-effect preflight are candidates
   for ordinary scalar processing **of the original sequence**.
   Any `PartialFailure`, nonzero `executed`, or uncertain
   result is **not replayable**; stop/propagate error instead of
   duplicating Draws or writes. Do not treat a failure HRESULT from
   an individual executed record as a failed whole-batch preflight.
4. M owns deterministic Release/Reset epoch and stale-resource
   rejection, real two-stage texture ID and COM lifetime,
   StateBlock round-trip, source UID exactly once, original
   HRESULTs and x64 Host route exclusivity.
5. Source-lock all three same-binary components and shaders to
   matching official DXVK 2.6.1. M79 old 3.2.1 custom patched
   DLL cannot be replaced piecemeal with this experimental
   2.6.1 receiver; keep prior field artifact unchanged.

## Minimal measurement gate before any promotion

M may test a **default OFF, opt-in** Host branch only after its
own full real x86→x64 route match, not merely DLL export presence:
capture original Host *executed* NativeScalar/GenericScalar/Direct
Draw counts, original UID/device/session and Reset epochs, actual
once-only Draw delivery, full-pixel same-input ordinary-vs-v5
path, correct fallback and negative malformed batches.
Keep normal and flashlight pressure conditions comparable.

S1 local official-2.6.1 medians /128 Draw:
**static** scalar14 104.35 μs, native14 232.50 μs,
native112 170.40 μs; **actual constant/texture churn**
102.65 / 247.05 / 184.10 μs. Every native CPU-submit
paired trial loses, and synchronous full pixel readback only
provides noisy 3/6 static and 4/6 churn nominal native112
wins. Thus local no-IPC results do **not** establish a
recovered Host budget or expected game improvement.
Use S4 independent original physical presented-frame P99,
P50/P95, >50ms long frames, actual Client/Host queue/credit
and observer ON/OFF overhead; do not sum nested CPU scopes.
Keep missing results null, not zero.

**Engineering recommendation:** migrate v2.6.1 receiver
compatibility as an isolated research capability. Do not
widen S1 opcodes, auto-merge O1, promote as performance candidate
or change stable defaults without M/S4 net end-to-end gain.
Current first-game Client AppHangB1 is a separate M-owned
investigation; S1 port does not resolve it.

# S2 GI1 · Client non-Native Generic inline direct construction (source candidate)

**Plan:** Remote-DXVK 2.0 (integration plan blob `fa736a3f0573ddff3859efc27d78abd5c29d1c2e`).
**Independent branch:** `research/ipc3-s2-generic-inline-reserve`.
**Baseline integration SHA at fork:** `ac4cf33f5eac9bf0a4e588e86558e65d3fe8d26f`.
**Owner:** S2 source command construction only; M exclusively owns the shared
Client/Host entrypoints, releases, PSCS shared transport/ABI and actual game
experiments. This is a CPU-only bounded contract; no in-game FPS claim.

## Source observation and reason for the experiment

In the current PSCS Client compatibility adapter
(`scripts/prepare_pscs_bridge_adapter.py`), Generic inline commands are
first serialized into `m_inline`, then copied into the StreamWriter PSCS
block at `m_writer->append(...,m_inline.data())`. The distinct
`submitNativeScalar` path and prior `prepare_pscs_direct_submit.py`
already study **fixed Native/scalar commands**; GI1 deliberately does not
duplicate those paths. Large Generic data can instead use a separately
owned upload-pool lease; this experiment **does not** change external
descriptor or payload lifetime/credit rules.

The only proposed change is for a selected, fully recognized, bounded
**non-Native Generic inline body**: after exact-length and codec
preflight, let the original command body encoder fill a reserved,
unpublished region in the already-owned PSCS write block. Commit the
unchanged 16-byte header **only when the full body is complete**.
This could remove a staging-to-block memcpy, not the original source
payload load, client-side command state work, Host parsing, DXVK work or
GPU submission. Never report fewer wire bytes: the physical PSCS blocks
remain exactly identical.

## Critical ABI and lifetime boundary

The **Generic PSCS header** has the fields
`{uint16 opcode,uint16 lane,uint32 legacyFlags,uint32 object,uint32 bytes}`.
For Generic, `header.legacyFlags` is **not the native command UID**.
Existing generic codecs maintain their legacy semantic UID inside their
original body. GI1 is explicitly opaque to that body; the **same**
existing body generator must be used for old staging and direct
construction. No assumption about actual ShaderConstant/Texture field
layout is used by the candidate. The synthetic test creates its own
opaque body with a per-record UID solely to independently check that
the new writer cannot modify the codec bytes or reorder replies.

- `preflight()` is side-effect-free: known Shader F/I/B/Texture
  family, nonzero opcode and 4-byte-aligned nonzero inline body at
  most 256 bytes. Unknown/Readback/Reset and bad alignment/size return
  `NeedsOriginalPath` before touching the queue or UID.
- One original writer-mutex owner must hold the uncommitted region.
  `direct()` accepts a caller-provided exact-length encoder, only
  advances used bytes and committed records after full construction,
  and copies no intermediate body. It preserves the original header
  bytes and source UID inside the opaque body.
- `force`, capacity and 128-record flush boundaries behave
  identically between old and direct modes. The source wire header,
  effective reply UID/HRESULT, block tail, credits and order must remain
  exactly unchanged, not merely produce identical rendered pixels.
- A codec that throws, writes a short body or fails after reservation
  leads to `FaultNoReplay`: the attempted record is never published
  and the queue cannot replay it through the original scalar path.
  A sink/credit failure also faults. If preflight did not begin, only
  the already-existing ordinary path may run.
- All original x86 pointers and COM resources remain strictly in
  the x86 process; no new cross-architecture pointer sharing, new
  lease, durable pending buffer, protocol or DXVK dependency.
- The test's source-owned fixed 4-KiB PSCS block is merely a model of
  the existing shared block writer. Source integration must reuse M's
  actual bounded PSCS credit, producer-closure, deadline and fault
  semantics. One successful CPU test does not prove those cases.

## Verification: exact same bytes, not guessed FPS

`tests/ipc-3.0/test_s2_generic_inline_direct.cpp` runs 64,000
seeded records including multiple Generic inline Shader/Texture
families, ordinary unknown, Reset and readback barriers, source UID
rollover and variable aligned payload sizes. Old staging and direct
paths use the **exact same opaque body serializer**. It compares
every physical block byte, block record count, flush boundary, tail,
opaque body UID, opcode, flags and resource ID, forced flush count and
total true wire bytes. Independently accounts for temporary body-copy
bytes eliminated, while forbidding any claim about real game FPS
or whole-client wall-clock speed.

Negative tests reject bad opcode/zero/oversized/unaligned bodies,
unknown codecs and Reset *without any mutation*. Short/throwing
encoders and failed sinks cannot commit or trigger scalar replay.
CI compiles and runs under strict Linux GCC and actual 32-bit and
64-bit MSVC, isolated from M/S1/S3.

## Admission, stop and M integration contract

Only if this independent proof passes **and** real S2 exact source
counters show the residual Generic inline body-copy cost is material
should M consider an opt-in method on the existing PSCS StreamWriter
that reserves its *current* block under the original writer mutex,
exposes a writable slice to the existing frozen body encoder and
commits upon full validation. Proposed flag
`LDB_S2_GI1_DIRECT_GENERIC_INLINE=1`, **default OFF** with unique
build/source receipts.

M must first verify the exact *real* legacy codec bytes (not this
fixture's arbitrary body), UID/HRESULT, client-local getters, StateBlock,
Reset, unknown commands, partial failure, cross-process credits,
buffer lifetime and final x64 Host playback with genuine pixels.
Measure Client submit CPU and source intermediate copies for matched
command traces, and reject a method that merely reduces copies in a
synthetic toy without improving real critical-path wall time. Never
promote a successful synthetic byte parity into a production merge.

**Status at source submission:** candidate, native architecture CI
under review, no live Client/Host proof yet.

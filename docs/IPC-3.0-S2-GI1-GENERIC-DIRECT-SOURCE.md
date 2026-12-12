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


## Independent result and go/no-go · 2026-12-11 Pacific

**Correctness: PASS (standalone real CPU executable), integration: NOT
TESTED, gameplay performance: UNKNOWN, source-time signal: MIXED.**

[CI #48908670409](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908670409),
source/CI commit `7d4fd97e1dbdf36b418dd944802dc750f9ba1421`,
successfully compiled/executed strict GCC Linux, native MSVC x86 and
native MSVC x64. The frozen upstream Generic staging source SHA checks,
64,000 exact body/header/UID/flags/block boundaries/Reset/unknown
randomized records and negative preflight/no-replay gates passed.
The same synthetic 64k workload produced **20,000 blocks and 9,372,312
physical wire bytes** in *both* paths; selective direct encoding
eliminated **4,745,888 stage-to-block copied bytes** only. Original
IPC bytes and number of commands are unchanged.

The same CI also ran an **eight-pair source-only ABBA CPU microbenchmark**
(32,768 records/pair, prewarm, fixed input, identical sink/hash). Median
nanoseconds across pairs:

| Compiler/runtime | Old staging | GI1 direct | Relative to old |
| --- | ---: | ---: | ---: |
| Linux GCC x64 | 1,859,858 | 1,794,490 | ~3.51% faster |
| Windows MSVC x86 | 1,434,550 | 1,438,900 | ~0.30% slower |
| Windows MSVC x64 | 1,090,200 | 1,126,550 | ~3.33% slower |

**Decision:** no consistent improvement across either relevant Windows
architecture. These microbenchmarks also omit real Client locking,
D3D9 shadow state/validation, CPU-GPU pipeline, persistent queues and
actual in-game traffic. Under Remote-DXVK plan 2.0, this candidate
**does not justify M integration or another detailed codec rewrite**
without new measured Client evidence demonstrating that inline
staging copies are a material fraction of the game-thread critical
path. Preserve this as an independent validated *negative* CPU-result
artifact. DO NOT infer any increase in game FPS or patch production
Client/DXVK.

The later small regression adds a separate "prior block committed then
next command partially failed" no-replay scenario. It uses unchanged
GI1 writer code, and has its own subsequent CI run; do not use the
earlier green result as evidence for a later test revision.


### Final regression and repeat benchmark

[CI #48908763310](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48908763310),
source commit `4d103e07e7329b76fd40816cfadb31a9911f1afd`,
**SUCCESS** on all three compiler/architecture stages. The additional
`S2_GI1_PRIOR_COMMIT_THEN_PARTIAL_FAULT_NO_DUPLICATE_PASS` test verifies
that a fully sent first command is retained exactly once after the
next command's body encoder fails midway; no later UID is replayed.
Actual reconstructed byte streams and stage-copy counts were unchanged.

Repeated, same-input synthetic median nanoseconds after normal CI
scheduling variation:

| Runtime | Old staging | Direct | Interpretation |
| --- | ---: | ---: | --- |
| GCC x64 | 1,428,791 | 1,383,423 | ~3.18% faster |
| MSVC x86 | 2,074,200 | 2,029,900 | ~2.14% faster |
| MSVC x64 | 1,496,550 | 1,542,050 | ~3.04% slower |

Across the two separate passing CI invocations, MSVC **x86 changed
from ~0.3% slower to ~2.1% faster**, while MSVC x64 was slower
in both. The synthetic timing dispersion and architecture disagreement
make a CPU benefit **inconclusive** even with exact eliminated
intermediate copies. The original stop/no-integration decision stands.

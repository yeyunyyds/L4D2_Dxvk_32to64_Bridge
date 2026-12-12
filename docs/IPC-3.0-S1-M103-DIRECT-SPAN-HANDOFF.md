# S1 M103 — official DXVK 2.6.1 original M100 direct-span receiver

**Status: independent research only, default-OFF; real build and raster CI must pass before independent acceptance. No M105 Host or x86 Client integration is claimed.**

## Authority and source pins

- M100 original native M100 ABI v1 `m100_contract.h` SHA256:
  `1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff`.
- M100 golden vector SHA256:
  `fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a`, exactly 304 bytes.
- DXVK official public commit: `2b1a284f8453baa2bd193709b67e5183074c74ba` (v2.6.1).
- Existing independent S1 v3/v4/Shader-v5/C62/M79 overlays fixed at
  `ce8da1f35bc0b606bb85de0743aa9414d4783a4c`, not custom DXVK 3.2.1.
- Exact source cutover is source locked by `scripts/s1_261_m103_direct_span.py`.
- New M103 **native x64 DLL-local ABI**, NOT a replacement wire:
  `LdbDxvkM103QueryDirectSpanReceiverV1(abi=1, fingerprint=0x3133304d)`.

## Actual native receiver handoff

`experiments/ipc-3.0/direct-span/m103_dxvk_receiver.cpp` is compiled into the real customized official DXVK `d3d9.dll`. The original `m100_contract.h::decodeOnce` scans and validates all 1–64 record headers/payloads/checksum exactly once, caches one bounded `DecodedBatch`, then S1 asks the injected **S3 read-only registry** to Resolve+Pin each referred native x64 COM resource. S1 independently checks real COM kind and owning device before any D3D9 setter/Draw; all pins and QI refs are released at synchronous return. No Host record body scan, Host snapshot or Host command-by-command scalar replay is present in this module.

The DXVK-local apply pass reads cached descriptions and issues state/Draw to the **same actual DXVK device** in wire order. This first implementation still calls DXVK's own D3D9 setters/Draw once per original command; it is **not** a proven one-lock private GPU fastpath or zero front-end work. Do not portray local COM calls as completely eliminated DXVK replay cost. There is no cross-call resource cache, local shadow client state, or hidden v5-to-v4 transcoding.

## M105 verified entry for the ordered consumer

The original V1 Query/Submit remains available for the original standalone test.
For integration, load the symbol named by `ldb_s1m103::VerifiedExport`
from the same source-verified x64 DLL. Its type is checked at compile time
against `ldb_m105::ConsumeBorrowedFn`. Fail negotiation if this export is
missing. Legacy Submit does not check the queue's UID evidence.

1. Keep the original M105 `deliverHead` gate. Bind a
   `ldb_s1m103::VerifiedContext` to the authoritative Host device and key.
   Supply the actual three-party handshake, output storage and record capacity.
   Keep the context, results and resource callbacks alive for the synchronous
   call. Do not share mutable output across simultaneous calls.
2. Set `Receiver.context` to that context and `Receiver.consumeBorrowed`
   to the verified export. Provide all three read-only ResourceApi callbacks.
   The returned hostLocalObject must be an IUnknown interface pointer.
   Preserve its pin cookie until release. M retains grant ownership and ACK.
3. The verified entry checks the entire device key, fingerprint and exact
   capability masks. After a single M100 decode it checks each cached UID at
   `firstSequence + i` using the original queue oracle. A monotone UID cannot
   substitute for this evidence. No resource lookup runs before all UIDs pass.
4. Bindings are pinned before apply. The device identity check uses COM
   identity and the registered Host device ID. Scoped release covers failures,
   including a successful acquire that returned a mismatched owner.

The imported M105 seam is byte-identical to commit
`868543e51635a5b862f6840f1847dc9a719edc3f`. The overlay checks both
M105 and the M100 handoff header against pinned SHA-256 after CRLF normalization.
The fixture links S3 M102 at `f61d1dba0f1ff328d1d00a67d5309e069dd9ceb3`
using the original registry and strong COM ownership. It supplies six
known ordinal–UID pairs locally. The original V1 test still uses its
standalone callback provider. Neither fixture replaces the actual Host.

### Reading the diagnostic output

Leave `VerifiedContext.costs` null for normal use. The instrumented sample
reports thread cycles for the decode including FNV, UID checks, M102 pin,
COM checks, apply and release. These are single-call diagnostic intervals
with clock overhead. The separate hash-only loop reads the fixture body
outside the receiver. It cannot isolate the exact in-decoder FNV cost.
Storage counts are bounded array sizes, not allocated bytes per Draw.
The preflight reads the original bodies, the pin pass rereads resource tokens,
and apply rereads parameters and copies each constant range to aligned storage.
The shader constants are not a second serialization of the block.

## Exact acceptance and limitations

The first real fixture loads the same genuine x64 built `d3d9.dll`, produces original independent M100 304B native vector from original M100 fixture, and checks the exact SHA256. It creates an actual 128×128 render target, a VertexDeclaration with **32-byte** real VB vertices, INDEX16 IB, 2×2 **nonnull** textured sampler, genuine compiled vs_3_0/ps_3_0 shaders with c3/c5, performs one real indexed Draw both through ordinary D3D9 and through M103, and demands **all pixels**, returned UID500–505, six original HRESULTs and shader constant state equal. Mutated last Draw (re-signed checksum) must reject without state side effects/pins. Stale resource generation must reject and release all previous pins without state effects. Existing S1 independently green Shader-v5 StateBlock/Reset/C62/M79 tests execute against the **same new DLL**, but those tests alone do not yet show M103-specific Reset/texture-replacement lifecycle correctness.

The M100 original 6-record fixture does not include shader-object binding; **the same VS/PS shaders are prebound** before scalar and M103 submissions. Original M100 v1 does not encode these objects and M103 does not secretly add wire fields. Query/StateBlock/Reset/Lock/Present/replies remain the ordered compatibility channel; do not pass them through no-reply M100 spans.

Any failure before applying record 0 returns `PreflightRejectedNoEffects`. During apply, an unexpected D3D9 failure returns `PartialExecutionStopNoReplay` or `DeviceLost`, never scalar retry. The async no-reply v1 path does not synthesize original synchronous API HRESULTs and must only be used where M100's verified capability/semantics allow it. Exact test output is not gaming FPS, overall IPC CPU, displayed P99, or an M105-ready game build.

## Reproduction

- Workflow: `.github/workflows/ipc-3-s1-m103-real.yml` (Windows Server 2022, MSVC x64, real software Vulkan ICD).
- Builds a real modified official 2.6.1 DXVK `d3d9.dll` after the established S1 v3/v4/v5/C62/M79 chain, then adds **only** M103.
- Generates the native M100 golden and rejects a SHA mismatch before GPU tests.
- Runs `s1_m103_real.exe <built-dxvk-dll> m100-native-golden.bin` followed by existing independent S1 ABI, raster, Shader-v5 StateBlock/Reset and C62/M79.
- The verified fixture changes the registered texture, checks changed pixels against scalar output, rejects the old token, and resets the registry. A registry reset does not establish D3D9 device Reset behavior. M103-specific device Reset, StateBlock and paired CPU trials remain separate gates. M105 must further establish original Client-to-Host CAS handoff and 0 Host per-record replay.

**Do not merge to M90/M99/stable/main; no separate user game install.**

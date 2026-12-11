# C44 — Is an unchanged PSCS Native batch consumable by a custom DXVK receiver?

**Status: YES to a synchronous, host-local bytes/ABI handoff in a standalone test; NOT YET to skipping production Host D3D9 replay or improving gameplay FPS.** This experimental proof does not modify Bridge runtime, DXVK binaries, the production wire, release defaults, main or backup. Never install this CPU-only test as a game patch.

## Source-backed architecture check

LDB PSCS Native already stores a sequence of `Header { uint16 opcode; uint16 lane; uint32 uid, object, bytes; }` followed by a fixed 32-bit scalar payload, each record aligned to 4 bytes. `sizeof(Header)==16`. The native lane is `4`, and `submitNative` appends `(op, Native, uid, object, n*4)` with the original field bytes. The Host has `drainNativeScalar` and normally copies up to six words to a small array, looks up the local D3D9 device/resources, switches by opcode and calls `device->SetRenderState`, etc., then issues optional responses. Therefore **eliminating that little memcpy alone is unlikely to change the dominant architecture**.

At initialization, the production Host uses `LoadLibrary(\"d3d9vk_x64.dll\")` in vanilla-DXVK mode, or `LoadLibraryExA(\"d3d9.dll\")`, then `GetProcAddress(\"Direct3DCreate9\")` and constructs a **Host-local** D3D9 device. A modified DXVK DLL *could* expose a second versioned, optional batch entrypoint discovered by `GetProcAddress`; a missing export must preserve the existing Host path. That entrypoint **does not exist** in stock DXVK.

Inside DXVK, `D3D9DeviceEx` owns D3D9 shadow state and dirty flags. `SetRenderState` performs state checks; `DrawIndexedPrimitive` calls `PrepareDraw` and can aggregate consecutive indexed draws. The internal `DxvkCsChunk` stores C++ command objects and callable closures, not architecture-neutral serialized packets. Copying those command objects directly from a different process or bitness is **not possible**. A new receiver must still decode the PSCS bytes and translate them into DXVK's own state/CS operations, ideally by reusing its existing private state and draw logic.

## What the C44 portable proof actually demonstrates

- `experiments/ipc-3.0/dxvk-direct/pscs_dxvk_batch_probe.h`: a **proposed** Host-local DLL ABI `LdbDxvkQueryBatchV1`, an explicit size/ABI/protocol-fingerprint handshake, and a two-pass parser for the existing 16-byte PSCS Native records.
- This CPU-only parser accepts a **const pointer into the original published block** and never repacks the payload. All headers, widths, lanes and total record length are validated **before any callback**. Unknown opcode, generic/upload lane or truncation fails closed.
- It preserves record order and UIDs, and treats a backend failure after partial application as `IncompleteExecution`: **never replay the same partially executed batch as ordinary D3D9 commands**.
- `tests/ipc-3.0/dxvk-direct/test_c44.cpp` tests original-memory identity, preflight boundaries, malformed records, unsupported widths, UID order, partial execution and ABI mismatch, including a Release configuration (using throwing checks rather than `assert`).
- `scripts/check_c44_dxvk_seam.py` rejects drift from the precise existing PSCS Header, Native wire lane and one-to-one Host path.
- [C44 Windows/Linux CPU-only CI](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/workflows/ipc-3-c44-dxvk-direct.yml). The tests deliberately do **not** link, patch, benchmark or load a real DXVK DLL.

**The proof only establishes that a whole Native prefix can be handed to a hypothetical DXVK receiver without *Host-side* payload repacking.** Actual performance, DXVK GPU semantic equivalence, input lifetime integration, DLL compatibility, release viability and third-party configuration support remain unproven.

## Why an actual bridge-aware implementation is difficult

1. **Backend-specific ABI:** D3D9 is a public stable ABI; DXVK internal command/state classes are not. Changing the DXVK version can break an in-process extension. Version and exact protocol fingerprint are mandatory; never silently cast an arbitrary D3D9 device pointer.
2. **Command ownership:** Current PSCS reader owns the shared memory block and returns credits after processing. A DXVK CS thread is asynchronous. The new DLL must *consume bytes synchronously* and construct **owned** internal commands before reporting success and releasing shared memory. A raw retained pointer into the IPC block would be a use-after-free/reuse risk.
3. **Mixed lanes and ordering:** The fast path may consume only an uninterrupted Native prefix. Any Generic/Upload/Control record, StateBlock, required response, query/reset or unknown opcode falls back *before execution*; no overtaking or independent dispatcher.
4. **Host-local object references:** PSCS record `object` and texture/shader IDs are **handles**, not DXVK pointers. Resource lookups and lifetime management must be performed in the Host-local DXVK receiver or by a stable Host-provided mapping. A Client x86 pointer must never cross as a pointer.
5. **HRESULT and failure recovery:** With per-command Host HRESULTs enabled, a batch must return a compatible response for every UID, in order. An applied prefix plus failure cannot safely rerun through the old Host.
6. **Semantic costs:** Merely moving the Host switch into DXVK changes **where** decoding happens. Even direct batch dispatch may still invoke the same private D3D9 state methods, and DXVK already deduplicates dirty state and groups draws; the main cost may not disappear. A speedup requires lower total end-to-end Host+DXVK CPU cost or fewer commands, not just a new API name.

## Recommendation / stop-go decision

**Feasibility: plausible. Expected FPS gain: unproven, with nontrivial engineering risk.** Do not replace IPC2/IPC3, or start a full DXVK fork yet.

**Next C45 (the first genuinely decisive experiment):** on a separate experimental-only build, implement a custom **DXVK x64 DLL** export/QueryInterface extension for a *small exact-width scalar subset*, with Host feature negotiation and automatic fallback if absent. Keep unmodified PSCS block format and use the existing Host reader/credit lifetime. First implement **identical state behavior** and compare Host API class CPU cost in a synthetic workload with the *same* command sequence. Only then refactor DXVK private state application to benefit from holding one lock/decoding a batch; don't duplicate the full D3D9 frontend. Require unit and loaded-DLL integration tests, exact device identity and per-command optional replies before any gameplay test.

**Go** if the custom receiver both preserves identical state/ordering and demonstrates a substantial reduction in **end-to-end** Host+DXVK per-command CPU time, especially ShaderConstant/TextureBinding/VertexInput. **Stop** if it merely shifts the same calls into DXVK without lowering cost, or demands substantial duplication of DXVK's state engine; resume Client pre-UID state-delta work (C43). Do not infer benefits from C44's CPU-only in-memory pointer test.

# Candidate 46 — opt-in x64 Host → custom DXVK batch handoff

**Status: source integration, NOT GAME READY.** This is a separate CI-only x64 Host experiment. It does **not** modify main or a stable distribution, does not package a custom DXVK DLL alongside the Bridge, and it is NOT a tested replacement for any retail/runtime D3D9 DLL.

## Upstream and receipts

- Transport remains the existing pinned PSCS Native x86 Client, one shared-memory writer, one original reader, no extra UID generator and unchanged wire format.
- DXVK target is **C45 ABI v1**: the custom x64 DLL from [C45's real Windows MSVC build](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48707119342), not the independent ABI v2/DXVK 2.6.1 experiment. Never mix these incompatible variants.
- `scripts/prepare_pscs_c46_host.py` applies only **after** the ordinary PSCS Native overlay, refusing unmatched native source digests. `scripts/prepare_pscs_native_build.py` includes the new receiver header in the frozen source identity. `scripts/prepare_pscs_c46_receipt.py` makes a unique `ldb-pscs-c46-host+...` build identity.
- The package/compiler gate requires **only x64 Host** to compile with `LDB_PSCS_C46_HOST_DIRECT=1`. The x86 Client and x86 Host compile without the extension. The runtime is **OFF by default**, even for the experimental Host, and requires explicit Host process environment `LDB_C46_DXVK_DIRECT=1`. No automatic release promotion.

## What was connected in the Host source

The new `drainNativeDxvkBatch` uses the original pending Native peek, reader mutex and block credit ownership. It gathers a **single-device**, uninterrupted prefix of `SetRenderState` and `SetSamplerState` Native records, minimum two commands, maximum 128, without copying or repacking the payload. Generic, Upload, Draw, shader, stream, index, other device and unknown records stop the candidate at the first barrier. The following record stays unconsumed for the existing reader.

Only if the runtime toggle is on and API-wait timing is **off**, the Host queries `LdbDxvkQueryBatchV1` from its already-loaded D3D9 module. A missing/incorrect DLL export or a receiver rejection with **zero executed operations** falls back to the normal per-record Host path, without changing ownership. Backend partial application, unexpected results or a reply UID mismatch fails closed rather than replaying an already executed command.

On full success, the Host validates the full UID/HRESULT result array before emitting responses. It preserves original order of diagnostics/history, color-state tracking for selected RenderStates, optional per-UID replies and block credits. For the high-detail per-API timing mode, it deliberately falls back to the normal method so its per-call latency accounting is not silently altered.

The **C45 custom DXVK v1 implementation still calls its existing concrete D3D9 setter methods**. It has not yet removed the frontend's lock/state work. The most it can save in this phase is outer Host switch/COM dispatch and some per-record overhead; no FPS expectation is justified until measured.

## Proven C46 compile milestone (2026-12-10)

[CI run 48709315456](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48709315456) **all three jobs passed**: Windows and Linux receipt tests plus a real MSVC Release build of a matched x64 Host, x86 Client and x86 Host. The Host build emitted `C46_MATCHED_HOST_COMPILE_PASS ldb-pscs-c46-host+ceb4c0fb7f51d7e8`. The verifier inspected the actual compiler database: `LDB_PSCS_C46_HOST_DIRECT=1` is present only on the x64 Host, never on the x86 roles. It also verified matching build-ID strings, architecture roles and SHA-256 of the three Bridge binaries. The default runtime direct-path flag remains **OFF**.

The first run [48709158402](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/48709158402) correctly failed at an MSVC overload mismatch: `Channel::data(Block&)` cannot accept a `const Block&`. The subsequent fix explicitly borrows the writable queue Block object to obtain a **const byte pointer** while retaining the original reader mutex and credit ownership. No new reader or copying path was added.

**What this does NOT prove:** The patched DXVK DLL and the C46 Host have not yet exercised an actual Host-local D3D9 device together in one end-to-end process. No GPU/Present validation, no pixel equivalence test and no FPS gain claim. The CI artifact intentionally contains build evidence only; there is no installable matched DXVK+Host package.

## Mandatory validation before any game install

1. Windows x64 Host, x86 Client, x86 Host must compile as a matched build ID. Verify `compile_commands.json` independently; do not infer a macro was applied just because the workflow completed.
2. Run all existing PSCS Native/generic/upload reply and startup tests unmodified. Ensure no new consumer exists and block credits are handed back only after synchronous custom DLL execution and Host bookkeeping.
3. Load **the exact C45 v1** x64 DLL and the new x64 Host together in a controlled executable; confirm device identity, ABI fingerprint, 0-UID, per-record HRESULT, mixed-boundary fallback, DLL-absent fallback, and fail-stop. The existing C45 export-only test does not cover this.
4. Only after those gates can a user optionally run a brief single-scene FPS comparison with diagnostic instrumentation **off**, including a default Host path on the same modified DXVK DLL as the A/B control.
5. If Host+DXVK CPU cost does not fall materially, abandon moving the Host loop into the DXVK DLL and return to the C43 pre-UID Client state-delta direction.

**Current decision:** Preserve working C45 ABI v1/PSCS Native fallback; C46 is experimental scaffolding for the first in-process Host→DXVK forwarding, not a demonstrated rendering optimization. Do not install the C46 artifact on top of an official Bridge package or mix any C45 ABI variants.

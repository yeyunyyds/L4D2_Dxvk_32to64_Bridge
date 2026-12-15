# S1 M105 — REAL official DXVK 2.6.1 UID-V2 DrawIndexed return receipt (in-process only)



## Why this is the missing independent stage



Current M105 original Host `deliveredBlocks` and `decodedRecords` are counters of **accepted typed V2 blocks/records**. They do **not** prove the official261 receiver actually returned from public `IDirect3DDevice9::DrawIndexedPrimitive`. This change captures the **actual HRESULT immediately after that very call** inside the true M103 custom official DXVK261 D3D9 receiver. No inference from Host block success alone, and no pretence this public COM Draw is C50's private unlocked direct CS dispatch.



## Implementation / private stable footprint



- `s1_m105_dxvk_v2_draw_return_receipt.h`: 72-byte trivially owned POD snapshot + owner-thread counter. One private in-process query ABI (`Abi=1`, dedicated Fingerprint) for exactly **the same current native thread** that synchronously invokes the M105 V2 `submit`. The query copies data, contains NO COM pointers, raw HMODULE, IPC or session addresses. Wrong abi/fingerprint/size/null or uint64 saturation refuses an evidentiary snapshot without overwriting the destination.

- `scripts/s1_m105_dxvk261_v2_draw_return_overlay.py` source-locks the **original** git blob of `m103_dxvk_receiver.cpp` and source receipt from the officially pinned DXVK261 stage. It modifies only a disposable prepared `dxvk/src/d3d9/m103_dxvk_receiver.cpp`; includes the optional private header, adds `thread_local` metadata, increments **registry-admitted V2 submit calls** only after RegistryV2 structural admission, and records Draw counters only after the `DrawIndexedPrimitive` call returns, **only while `requireOriginalUid` was actually true**. The M103 v1 diagnostic export, M105 v2 receiver ABI, M100 304-byte wire / original C53 queue, all clients and hosts, and stable v1.3.8 remain byte-identical.

- New exported `LdbDxvkM105ReadThreadDrawResultV1(Abi,Fingerprint,Snapshot*,sizeof(Snapshot))` reads that one thread's counters; a Host may bind this optional export from the **same module** as the already-verified V2 receiver. The original `LdbDxvkM105QueryDirectSpanReceiverV2` and all acceptance semantics remain unchanged. No new client command, no new producer, no global lock/atomics or per-draw formatted log. Ordinary Host legacy D3D9 Draw and M103 V1 diagnostic submissions do NOT increment the counters.



Snapshot names and meanings: `registryAdmittedV2SubmitCalls` is only valid-registry V2 entry, **NOT** UID or Draw success. `v2DrawCallsReturned` is the number of actual public D3D9 DrawIndexedPrimitive HRESULTs returned after complete original UID verification; `v2DrawD3DOk` requires **exact `D3D_OK`**, `v2DrawOtherResult` includes other HRESULTs and `v2DrawDeviceLost` is an explicit subset. `lastVerifiedOriginalOrdinal`, `lastVerifiedOriginalUid`, `lastReturnedHresult` expose one most recent same-thread DXVK Draw result, not proof of a matching Client ACK. S_FALSE is not counted as D3D_OK. `overflow` invalidates subsequent queries. A returned D3D_OK is CPU API-success testimony **NOT** asynchronous GPU command execution, rendered image, Present or changed DWM/display pixels.



## Exact source and native test



The private header is compiled on Linux and Windows and verifies six cases: no fake Draw, wrong ABI/small output rejects, valid RegistryV2 submit without a Draw is not success, D3D_OK versus device lost vs other failures with actual UID/ordinal retained, independent counter instances, and uint64 overflow. Python tests source-lock the original M103 exact Draw call / original UID source path, test abort on source drift and forbid duplicate injection.



More importantly the Windows official261 job composes the *real pinned original DXVK261 + existing v3/v4/v5/C62/M79 + M103 V2* once, then source-injects only this small S1 diagnostic into the actual M103 implementation. A **copy** of canonical existing `m105_m102_m103_real_dxvk.cpp` (source-pinned by Git blob) adds snapshots immediately after the actual original V2 raster submit and after **the actual Host S3 borrowed original queue -> official DXVK261 V2** submit. It asserts ordinary direct D3D9 baseline Draw does not affect the counters, that exactly one original UID 505 / ordinal 1005 Draw returned D3D_OK per real V2 submit, and that a stale duplicate Host lease cannot count another Draw. Both routes retain unchanged original textured triangle full-pixel parity. Real software Vulkan Lavapipe is used only for this isolated CI fixture; no real L4D2/game process launched. No new game package or user retest.



## M #76 selective integration and critical gaps



**Do not confuse a global DLL counter with one game session.** The counters are native-thread-local rather than process-global: read **before and after** one synchronous original Host FIFO head V2 submit on the same thread, check expected counters monotonically and compare last original UID/ordinal against trusted source data. In the current original game typed callsite (one Draw per block), a delta of 1 Draw+D3D_OK with verified UID supports precisely one DXVK **API-return** event for that Host submission. The Host must cache this private export once at Device bind; avoid `GetProcAddress` or formatted logging for every Draw. If the export is absent, called from another thread, counter saturated, concurrent same-thread interposition occurs, or difference is ambiguous, classify `DXVK_DRAW_RETURN_UNATTESTED`, not success.



Host accepted blocks, official DXVK Draw HRESULT, original Client typed published UID, and S4 visible pixel proof are **four different** gates. Current M #157 completed only actual Client32 postreset `nextEpoch` source-local witness; second 0xfffd original FIFO Offer/true Host ACK/new S3 rearm and actual in-game typed Draw remain unavailable. Do not benchmark Mode2-in-map without new authenticated epoch. M retains exclusive single-package build ownership. This branch contains no production Host adaptor hook, no new original game V2 session, no FPS or physical compositor proof.
# S1 M105 P0 — real original Host64 implicit COM-owned Release event trace

## Scope after accepted M/S1 research #128

M's merged research HEAD `38bfcd74e19d78520175476a2d42f80cfbe62ff7` already contains [#128](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/128), which proved actual `SwapchainReferences` COM ownership in native MSVC. **Missing:** that prior proof does NOT attest whether any original game's actual Host64 reader processed `LinkSwapchain`, direct owner-0 `LinkBackBuffer/LinkAutoDepthStencil`, their real `IDirect3DSurface9_Destroy`/`Bridge_UnlinkResource` COM releases and map erasure BEFORE original `0xfffc` STOP/Reset. A successful original `0xfffc` S3/Pool/COM finalizer for VB/IB/Tex is not proof of old implicit Surface ownership cleanup.

This branch introduces a **source-locked, default OFF** observation overlay, with **zero** new GPU, COM getter/Release/AddRef, backend Reset, original IPC/UID, queue, threads, allocations in event hotpath, M100 or stable changes.

## Actual C53 Host64 provenance and event sites

M #121 real `gpD3DSwapChains` map and HostOwner, M #123 genuine Client32 implicit Link UID, and S1 #126 true original SwapChain Present UID source stage must already have produced a valid source SHA receipt. **Only then** `scripts/s1_m105_stage_real_host_implicit_reset_trace.py` patches the disposable `.deps/dxvk-remix/bridge/src/server/main.cpp`. It refuses source drift, duplicates, absent real Source receipts and non-default-OFF Reset.

The stages are guarded under **all** `_WIN64`, `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1` and `LDB_S1_M105_P0_IMPLICIT_REF_TRACE=1`; they cannot enable gameplay by themselves. The three observation hook families are:

1. Actual original FIFO Host `IDirect3DDevice9Ex_LinkSwapchain` after real `gpD3DSwapChains[pClientSwapchain]=pSwapChain`; Host original `LinkBackBuffer` and `LinkAutoDepthStencil` after real `gpD3DResources[pSurfaceHandle]` insertion. The parent device identity is the genuine decoded original `pD3DDeviceHandle`. Pre-owner Links are valid candidates, not falsely rejected.
2. Actual original `IDirect3DSwapChain9_Destroy` **after** existing LDB `gSwapchainReferences.release(pHandle)` and real `gpD3DSwapChains.erase(pHandle)`. Actual `IDirect3DSurface9_Destroy` and `Bridge_UnlinkResource` branch on the *one original* `gSwapchainReferences.release(pHandle)` return and real subsequent `gpD3DResources.erase(pHandle)`; only a genuine returned owned release AND observed map erasure may retire that tracked handle. The original safeDestroy fallback and all original case body order are preserved. No second COM Release. Host explicit owner-tagged SwapChain9_GetBackBuffer children are already released by the original LDB `releaseChildren(owner)`; those are not relabeled as direct owner=0 Links.
3. On actual original `0xfffc` Host reader case, **before** M's literal `m105ResetPositiveGateEnabled=false`, a read-only report samples the old-link ledger: enumerated bounded state, total links, confirmed original reference releases, live chain/backbuffer/depth and original link observed. It explicitly logs `reset_authorized=0 game_pixels=0`. The report never authorizes the Host positive 72B ACK or new D3D9 Reset. No raw HWND, x86 handle, COM pointer, command UID, path or player/session identifier is logged.

The 256-slot fixed-capacity source-neutral ledger independently refuses duplicate original handles, wrong source device, missing parent Link, wrong Kind, overflow, and attempts to mark a reference released when the actual LDB reference-owner returned false or map entry was not erased. Missing source events are **UNKNOWN**, not proof of leak or confirmed cleanup. Snapshot `AllObservedOldReferencesRetired` means only the **observed subset**, never all D3D9 COM refs or user-visible recovery. A future positive backend Reset would require *separate* M S3/Pool/owner/STOP, actual full Host COM inventory cleared, original backend HRESULT S_OK and original x86 same-epoch ACK before advancing ledger epoch; the diagnostic is never itself a reset gate.

## CI and integration boundary

Small workflow `s1-m105-real-host-implicit-reset-contract.yml`: 12 original source-positive/negative test cases, and native original-reader event state model on Linux and Windows; no game binaries. Workflow `s1-m105-real-host-implicit-native.yml` reuses the **same exact M #126 original C53 source-preparation chain** and previous #121/#123/#126 stages, then compiles **one authentic original Host64 x64 MSVC target** with the independent new trace macro; it does **not** re-run physical original Client32 process tests, rebuild the official DXVK 2.6.1 backend or build a user ZIP. Required compiler attestation is `S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED`, in addition to the preexisting M Host/map/Present attestation markers. On compile pass a source manifest SHA is archived, no executable is uploaded.

**M one-way Reset canary #127 remains the exclusive owner** of real `0xfffc` positive gate and irreversible Host S3 retire. Its optional x64 canary source order is separate and must be explicitly composed by M if either experimental module is imported. Do **not** automatically overlay S1 staging onto M's canary, change `m105ResetPositiveGateEnabled=false`, or bypass the unproven real COM completion condition.

## Interpretation

- `LiveOldImplicitReferences`: at least one recorded old implicit reference has not yet been witnessed released on the real original Host mapping path.
- `AllObservedOldReferencesRetired`: all records *seen by this trace* had real return-positive LDB ref release + map erase; cannot exclude other refs, missed records, external game refs or actual backend failure.
- `NoVerifiedImplicitLink`: no trustworthy Link identity for this source/epoch.
- `PoisonedOrOverflow`: source mismatch, duplicate/overflow/failed tracked Release or wrong old handle identity. Fail closed and never call it Reset-ready.

No player launch, no stable v1.3.8 or M100 change, no Mode1/2, M106, FPS, no assertion physical compositor frames changed and no new user test/ZIP. Independent S4 physical displayed-frame evidence remains mandatory before freeze resolution claims.

# S1 M105 — REAL original Host postReset SwapChain Present witness, independent of M105 Endpoint

## Why the first true Mode0 game Reset still leaves one Host-side missing receipt

The first user single-session official261 original game produced real Host old implicit COM release, Reset backend S_OK, Client original UID72 drain, fresh Client new Link, and actual visible moving menu/map. Yet the existing M105_GAME_HOST_PRESENT_ENTER/RETURN log was emitted only when `ldb_m105_host_runtime::active()!=nullptr`. The original one-way Reset detached that V2 Endpoint. **The absence of later Host sampled Present log does not establish that no Present occurred**, and old first-two samples cannot certify postReset mapping.

The actual `server/main.cpp` genuine original `IDirect3DSwapChain9_Present` already retrieves `pSwapChain` and calls its backend `Present`. This S1 change adds exactly one read-only observation *AFTER* that actual backend return. Unlike the existing M105 sampled log, the event is associated with the actual postbackend **new implicit chain candidate** held in the S1 shadow and verified against the real `gpD3DSwapChains` current original Host map; it is not conditional on an attached V2 endpoint. The injector source-locks the preexisting `original_uid`-tagged M105 sample and the actual original Host case boundary before it touches prepared source.

## Evidence contract

- No claim before a real `Reset` or `ResetEx` backend D3D_OK and observed original COM-owned old ref drain; a non-S_OK Reset never enables the candidate.
- The actual original postReset `LinkSwapchain` adds a source-device-matched, unique candidate handle to the existing bounded S1 **UNVERIFIED shadow**; neither Host backend S_OK nor candidate validates x86 ACK.
- Actual Host SwapChain Present return invokes a metadata-only method with `rpcHeader.pHandle` (original swapchain handle) and independently checks existing `gpD3DSwapChains[handle] == pSwapChain` COM pointer identity without calling extra getters or AddRef/Release. Map mismatch, old handle, wrong-device shadow or shadow poison cannot certify a new Present.
- At most TWO log lines per Host process capture first two matched backend Present returns. Each log identifies `backend_s_ok=1/0` for its actual D3D9 HRESULT. An error return is a **witness of attempted actual backend Present** only; never success or displayed pixels.
- Log marker `S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count=1|2 original_map_match=1 backend_s_ok=0|1 client_ack_proven=0 new_epoch_verified=0 game_pixels=0` is **Host local evidence**. It does not provide x86 same-UID/ACK proof, DXVK GPU draw completion, S4 actual pixel changes or image correctness. M must join this with the existing original Client postreset UID stream and independent S4 frame evidence.
- Existing `#144` fail-closed late-ACK shadow semantics are retained; the observation never promotes an unverified candidate or erases old COM references.

## Proven only by source/native CI, not new player run

The short Linux/Windows original trace native suite covers before-Reset, failed backend, new candidate absent, actual map mismatch, stale handle, poisoned candidate and first/second sample saturation. In a separate source-exact Windows CI, the original entire Host64 C53 `server/main.cpp` is staged with S1 trace + M experimental one-way Reset canary and MSVC-compiled; successful compilation proves that the actual original production case has the inserted read-only hook, **not** a game invocation. The preexisting sampled Present includes an `original_uid` suffix injected by the original S1 Present UID stage; we source-lock this full line rather than a shorter synthetic shortcut.

**No runtime package, no repeated user test, no game ResetEx assertion.** M alone may selectively import optional S1 evidence to next one-package Mode1/2 central review, and must not use it as a positive Reset authorization. Stable v1.3.8, M100 and current game defaults unchanged.
# IPC1 F07.7 — Host payload lifetime map

**Branch:** `research/ipc1-f07-monotonic-credit-lab`  
**Purpose:** static admission review of the F06 Host adapter against F07's separate ring/lease model. This is not a runtime proof or an integration patch.

## Reviewed source and method

Primary baseline: NVIDIA `dxvk-remix`, commit `9aa74f8dfad2188efbd0f717c64d9f8fa909787e`, file `bridge/src/server/main.cpp`. F06 applies the LDB adaptation patch at `research/ipc1-full-port-surface-parity:patches/l4d2-bridge.patch`, excluding the seven original IPC transport files. F06's added pin/validation helpers must be read alongside this baseline.

Line references below are to that immutable upstream `main.cpp`; they identify command handlers, not the line numbers of the F06 diff. “Blob” means a data-queue blob obtained by `DeviceBridge::get_data` / `get_data(&ptr)` (or its F06 wrapper); inline/scalar serialization is distinguished from these blobs. For full serialization types, re-open the exact prepared F06 tree before implementing an adapter.

## Opcode and payload inventory

| Opcode / operation | Direction and source | Host's final CPU read / copy boundary | Lease implication | Remaining uncertainty |
|---|---|---|---|---|
| `IDirect3D9Ex_CreateDeviceEx` (339–363) | Client → Host: fullscreen display mode via `PULL_DATA`; presentation parameters via `get_data` (338–340). | Values are consumed while reconstructing parameters and calling `CreateDeviceEx`; no IPC pointer is deliberately retained. | Keep request storage valid through decode/copy into Host locals. | Backend may rewrite parameters; failure/ownership semantics require real D3D9. |
| `IDirect3D9Ex_CreateDevice` (365–398) | Client → Host: presentation parameters blob (373–375). | Decode into local `D3DPRESENT_PARAMETERS` before backend call. | Borrow through decode only if decode owns/copies every field. | Confirm the raw structure has no nested pointer dependence; runtime not covered. |
| `IDirect3DDevice9Ex_DrawPrimitiveUP` (1348–1359) | Client → Host: transient vertex bytes blob (1353–1356). | Backend call receives the pointer directly; handler has no explicit copy before the call returns. | Hold lease through the complete backend call, not just dequeue. | Whether backend copies/stages synchronously or retains pointer is unproved; D3D contract and DXVK implementation need checking. |
| `IDirect3DDevice9Ex_DrawIndexedPrimitiveUP` (1361–1379) | Client → Host: index blob then vertex blob (1371–1376). | Both pointers are passed to one backend call. | Both leases must survive until backend call returns; atomic multi-blob preflight/publication is needed. | Backend retention/fence behavior and partial second-blob decode failure. |
| `IDirect3DVolumeTexture9_UnlockBox` (2190–2230) | Client → Host: packed volume data, either one blob under `SEND_ALL_LOCK_DATA_AT_ONCE` or one blob per row (2207–2223). | Host copies every row into the backend's locked box, then calls `UnlockBox` (2228). | Hold each source lease through its row `memcpy`; multiple rows are multiple sequential blob reads in the default build. | Macro/build configuration, row sizes/pitches, backend Unlock ownership, GPU completion. |
| `IDirect3DVertexBuffer9_Unlock` (2391–2420) | Client → Host: ordinary blob, reserved data-ring span, or SharedHeap allocation (2405–2416). | Host copies to backend Lock pointer, then backend `Unlock` (2416–17). | Ordinary/reserved/shared source must remain valid through the copy; F06 pin must be released on every exit path after last read. | Backend memory and asynchronous GPU use are separate from IPC source lifetime. |
| `IDirect3DIndexBuffer9_Unlock` (2477–2506) | Same three source modes as VB (2491–2503). | Copy into backend Lock pointer, then `Unlock`. | Same lease boundary and cleanup audit as VB. | Same backend/device-loss questions. |
| `IDirect3DSurface9_UnlockRect` (2575–2613) | Client → Host: ordinary blob or SharedHeap span, with incoming pitch and format metadata (2585–2609). | Row-wise copy into backend locked surface before `UnlockRect` (2610). | Lease through the final row copy; shared allocation pin through the same boundary. | Validate rectangle/pitch arithmetic and all error exits; GPU ownership after unlock is unknown. |
| `IDirect3DVolume9_UnlockBox` (2665–2705) | Client → Host: packed volume data, one full blob or per-row blobs (2681–2697). | Row copy into locked volume, then `UnlockBox` (2702). | Lease through final row copy; per-row mode must not retire a command before all rows are copied. | Same build-mode, pitch, backend unlock and GPU questions as volume texture. |
| `IDirect3DQuery9_GetData` (2737–2762) | Host → Client: backend writes Host heap scratch; reply emits HRESULT plus result blob (2743–2755). | Host copies scratch into reply blob before deleting scratch (2752–59). | Independent response-side reservation must remain valid through response publication; request borrow is unrelated. | Baseline emits a blob for any `SUCCEEDED` result, including potentially `S_FALSE`; F06 tightens to `S_OK`. Confirm every result type/size and empty-result contract. |
| `ReturnSurfaceDataToClient` / `IDirect3DSurface9_LockRect` readback (function 223–267; handler 2566–2573) | Host → Client: backend locked surface bytes copied into response blob. | CPU copy occurs in `begin_data_blob` region before backend `UnlockRect`. | Reserve response capacity before or while holding backend lock; response bytes are owned by transport after copy. | Allocation failure / abort must still unlock; F06 error handling and backend readback behavior need runtime coverage. No GPU fence proof. |
| `RemixApi_SetConfigVariable` (3156 onward) | Client → Host: variable name and value as two data blobs in F06 (upstream uses data queue pulls). | Both are copied into Host `std::string` objects before invoking Remix API. | Two request blobs; lease each through string construction; preflight both as one command. | Bound lengths, malformed second blob, API pointer retention (c_str lifetime only covers call unless copied). |
| Debug text / diagnostic payload | Client → Host: text blob, F06 handler reads with `get_data` (F06 diff near upstream 3430). | Stream/string formatting consumes bytes during handler. | Lease until formatting/logging has finished. | Logging callback behavior and length bounds; diagnostic traffic is not a graphics payload but still occupies transport. |
| Remix API serialized structures and bridge handles (e.g. CreateMesh / CreateMaterial / CreateLight and destroy/draw handles; upstream 2886–2947, 3122–3153) | Client → Host: typed serialized fields plus `get_data()` bridge-handle tokens. These are not equivalent to a large contiguous image/buffer blob. | Deserializer builds Host-owned structures; handle token is read before API call. | Any variable serialized byte spans need per-field lease tracing; token storage must be copied before retirement. | Nested arrays, strings, pNext extensions, and whether Remix retains pointers require separate API-specific review. Do not infer lifetime from VB/IB. |
| `Bridge_SharedHeap_AddSeg/Alloc/Dealloc` (2783–2804) | Client → Host: inline control metadata, no graphics blob in these handlers. | Scalars are consumed by command decode. | These commands govern storage lifetime; allocation/deallocation must be ordered against outstanding borrowed spans. | Cross-process allocation identity, stale IDs and deallocation while pinned require integration tests. |

The inventory focuses on payload-bearing opcodes and storage-control commands. Ordinary `PULL` scalar/object fields are inline command serialization, not automatically data-ring blobs. The separate Module queue is not covered by this Device-queue audit.

## F07 integration consequences

1. A transport lease ends at the **last CPU read**, which varies by opcode: after the copy for VB/IB/surface/volume uploads; after the backend call for UP draw calls that receive the pointer directly; after response publication for output blobs.
2. Request and response rings need separate lifetime accounting. Query and surface readback write response payloads even when the request carried only scalars.
3. Multi-blob commands need whole-command capacity preflight. Indexed UP and two-string config calls must not publish/retire a partial command.
4. SharedHeap pins protect storage from reuse only while held. They do not establish GPU completion. Deallocation must also reject or wait for active pins.
5. The F07 standalone tests show modeled CPU leases, mixed-bitness transfer, and process lifecycle. They do not prove the production Host uses these boundaries, nor backend pointer-retention, D3D9 staging, device-loss or GPU fence behavior.

## Admission gate

Before a real adapter is considered:

- trace every Device and Module opcode that reads or writes a blob/reserved span in the exact prepared F06 source;
- document acquire/release on success, backend failure, malformed input, timeout, shutdown and peer exit;
- establish backend pointer escape for UP draw and any other calls receiving IPC memory directly;
- independently verify response publication for Query and surface readback, including empty results and failed reservations;
- test SharedHeap pin/deallocation races and multiple-blob preflight;
- keep original IPC1 transport untouched and F07 under a distinct versioned profile.

## Status

Static source review only, pinned to upstream `9aa74f8dfad2188efbd0f717c64d9f8fa909787e` plus the F06 non-transport patch. F07.6's five CI jobs validate the standalone CPU ring/lifetime laboratory, mixed-bitness process interaction, lifecycle cases, and source isolation. They do not run DXVK, D3D9, production Bridge adapters, or a game. The original default 96 MiB UID30 pre-header credit failure remains blocking; this document does not admit a transport replacement or player build.

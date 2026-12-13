# M105 Original Host ordered-head → DXVK261 UID-V2 runtime handoff

**Research source only, not a user-installable game build.** Base is M [PR #72](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/72), with S2 typed original Client integrated in [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76). Nothing is merged into v1.3.8, M90 or M99.

## Precise supported path

1. Existing x86 `DeviceBridge::m105SubmitOriginalTyped` (opt-in): original mutex, authoritative `s_cmdUID/s_cmdCounter`, S2 preflight under lock, final M100 write to original UploadPool, one 0xfffe marker on original FIFO. Unknown, null unbind, sync, Query, Reset and unsupported operation must remain legacy **before** any UID/loan publication.
2. Existing x64 `DeviceBridge::waitForCommand()` holds original ordered queue read ownership. Newly staged `m105OriginalHeadReady()` checks exact current 0xfffe marker and read ownership *without reading an opcode body*. Host `server/main.cpp` now places this discriminator **before** Native or generic COM handling when `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1`.
3. `ldb_m105_host_runtime::consumeOriginalHead<DeviceBridge>()` invokes existing `m105ReadOriginalDirect(authenticated session,stream,epoch,...)` synchronously. Original lease stays borrowed through `submitOriginalBorrowedToRealDxvkV2` and its S3 checked `ResourceApi`; V2 directly consumes original mapped block and validates original per-command UID against original lease prefix. Success invokes original `m105FinishOriginal`, returning original FIFO credit exactly once. Failure poisons original reader, exits server loop and **never scalar-replays a possibly partially applied Draw**.
4. The x64 runtime `Endpoint` requires original trusted device identity, full negotiated M100 capabilities, a bound official DXVK261 V2 COM device/export and a real S3 registration/retirement/UID/Pin/Release resource adapter AND an installed Host lifecycle ledger with the exact same S3 identity. `install` rejects all unbound/incomplete endpoints. Exactly one stream is supported at first; another stream must not publish M100 until explicitly covered. `uninstall` requires Client publication stopped, original queue drained and all synchronous consumers exited.

## Source-lock installation and evidence

Run `scripts/prepare_m105_original_host_v2_dispatch.py` **only after** original Native+C53, M105 original UploadPool/seq0 staging and the M105 Typed Client staging, all pinned by their original manifests. It edits only the disposable prepared `.deps` tree:
- `src/util/util_bridgecommand.h`: guarded Host-only current-head observer.
- `src/server/main.cpp`: guarded original FIFO M100 head dispatch before native/generic.
- `src/util/ipc_full`: source-locked M-owned V2 Host adapter and its immutable contract headers.

No separate queue, no new shared ABI, no resource snapshot and no extra packet parsing on Host. Raw original source is not committed to this research branch.

- First typed actual Windows x86→x64 original Bridge and full compiler: [CI #49045338876](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49045338876) SUCCESS (before Host runtime addition).
- Initial new Host V2 source-gate run [#49046678563](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49046678563) rejected on Windows CRLF vs Git Blob hash. This was source-pin staging, **not real Host V2 compilation or raster**. Canonicalization now retains full SHA pin.
- Real Host V2 source-lock + full Native+C53 x86/x64 compile, and x86 original queue → x64 original-head probe: `.github/workflows/ipc3-m105-host-original-v2.yml`. **Original first Host V2 source compile and cross-process queue passed [CI #49048211599](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49048211599). Updated lifecycle-gated Endpoint code requires its own current HEAD CI.**
- Separate x64 `test_m105_host_ordered_v2_compile.cpp` verifies no Endpoint is installed and the real M-owned Host V2 types compile.

## Remaining binding work owned by M

A. Bind **actual game's** Host `IDirect3DDevice9` to the **same official DXVK261 module** via `HostDxvkV2::bind` on successful original device creation. Couple `DeviceKey` to a stable original session/stream/epoch and Host-local device identity, never a cross-process C++ pointer. Provide actual negotiated three-party capabilities *before* x86 Typed publication.

B. At ordered real Create/Destroy/Reset events register S3 verified COM objects and send authenticated source resource ID ↔ M100 slot/generation/epoch/kind receipts in original reply/control lane. x86 `Receipts::confirmedCreate` MUST only occur after real ordered Host confirmation under original source Writer lock. `beginRetire` fences the token immediately on Destroy; `confirmedRetire` frees identity only after Host ACK. Device loss/Reset requires draining and retiring old in-flight references, disabling Host Endpoint and clearing stale epochs before enabling a fresh session.

C. Use `ldb_m105_host_runtime::attachVerifiedGameDevice(endpoint, hostReceiver, deviceKey, actualD3D9Device, exactDxvkModule, verifiedS3Api, originalHostLedger, negotiatedCaps)` only after (A)/(B) complete. It calls the official DXVK261 V2 `GetProcAddress` handshake via `HostDxvkV2::bind`, requires the *exact same* installed `Ledger<4096>` S3 registration/retirement/original-UID oracle and verified S3 Pin/Release callbacks, then atomically installs one authenticated Host Endpoint. After disabling Client publication and draining all original loans, call `detachVerifiedGameDevice` **before** releasing the game COM device or S3 registry. Until then **the experimental Host hook is intentionally unbound and rejects M100**. Do not enable Client Typed submission when Endpoint is absent.

D. Then run one **actual source-linked x86 Client → x64 Host original FIFO → official DXVK261 V2 + S3 canonical resource** paired-process pixels/UID/barrier/Reset test. Only after all original lifecycle and device controls pass should M prepare the single A/C-v5/M105 same-binary M106 candidate, S4 cost, displayed P99 and FPS. Current Host source wiring **is not game performance evidence**.

No M106 package or release authorization.

## Actual Create/Destroy source anchors and reply limitation (new)

Review of the **pinned upstream** original Bridge at `9aa74f8dfad2188efbd0f717c64d9f8fa909787e` shows the Host existing `server/main.cpp` real CreateTexture/CreateVertexBuffer/CreateIndexBuffer handlers place the created COM object into `gpD3DResources[pHandle]` and then invoke `SEND_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE(hresult,currentUID)`. The original Client `d3d9_device.cpp` sends the same source ID and calls `WAIT_FOR_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE`. **The existing response is optional and carries only HRESULT**. Therefore it does not meet S3 trusted resource-token ACK requirements.

New production-ready contract components, staged by original Host V2 source-lock script (but **not yet wired to old Create/Destroy callsites**):
- `m105_host_source_lifecycle_receipts.h`: bounded Host ledger. Uses original ordered UID oracle, verified S3 `onRegister/onRetire`, Host COM object pointer, and an explicit original reply-lane callback. Creates unique monotonically advancing generations for a given `sourceId` and device epoch; ACK delivery failure faults and fences reuse. `retired` revokes the S3 COM ref **before** original Host `safeDestroy` to prevent refcount/COM lifetime anomalies.
- `m105_original_lifecycle_reply_wire.h`: exact **64-byte x86/x64 ABI** for authenticated Client-facing resource receipts (session, original ordinal + UID, stream, epoch, sourceId, S3 token, event). `applyAuthenticated` rejects forged/absent original reply proof and applies it to the x86 receipts only while holding the original Writer/resource mutex.
- Existing source `m105_source_resource_receipts.h`: immediately `beginRetire` at original Client Destroy before publishing old control, and only clear after authenticated Host retirement reply.

Validation: Host ledger [#49048361583](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49048361583) **SUCCESS**; 64-byte reply ABI + x86/x64/Linux UID/session/epoch/generation/retire tests [#49048456539](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49048456539) **SUCCESS**. These verify strict native components **not** an actual legacy reply extension.

**M's remaining actual patch** is to (1) change experimental Create* handling to always produce and await an original ordered UID-correlated success reply including the new 64-byte receipt, not just old HRESULT; (2) plug the exact onRegister and reply callback into each successful VB/IB/Texture Host Create handler and apply the reply before enabling x86 Typed; (3) fence original Client Destroy, retire S3 before Host resource release, and wait for the authenticated retirement reply; (4) on Reset/DeviceLost stop publication, drain, invalidate old epoch and require a new negotiated session. If any prerequisite is missing, use legacy only **before publishing an M100 block**, never infer token confirmation from the old HRESULT.

# S1 M105 P0 — original Host Present Owner/reader provenance

This S1 branch is an isolated child of M [PR #76](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/76), **not installed into the game** and does not alter the M original FIFO, M100 ABI, stable v1.3.8 or DXVK261. It closes one concrete data-authenticity flaw: M's currently staged original Host Device/SwapChain Present diagnostics increment a path-local counter when \`ldb_m105_host_runtime::active()!=nullptr\`. That global check does not prove the Present device belongs to the authenticated M105 original Host S3 session. Existing real game frozen Mode0 Host \`Present=S_OK count=600\` **cannot** by itself be attributed to the original Client's frozen D3D9 device.

## Direct source changes

- \`experiments/ipc-3.0/direct-span/m105_original_create_device_host.h\`: adds a **single read-only original Owner method** \`sampledOriginalPresentDeviceOnReader(actualPresentDevice)\` and precheck \`originalPresenterOnQueueReaderThread()\`. An atomic Win32 reader-thread ID is published only AFTER the old \`0xfffd\` CreateDevice has actually installed the S3-verified original Host session; cleared on successful original Owner detach. The method checks SAME genuine FIFO reader thread **before accessing non-atomic** \`session_\`, \`s3_\`, \`installedKey_\`. It requires the existing checked S3 \`OriginalD3D9S3Device::isFor(installedKey_,actualPresentDevice)\`; the owner already retains the actual Host COM reference, no new pointer snapshot or second resource table.
- \`experiments/ipc-3.0/direct-span/m105_p0_owner_present_attestation.h\`: two optional ready-to-import Host-local \`deviceOnOriginalReader<OriginalBridge>(IDirect3DDevice9*,HWND)\` and \`swapchainOnOriginalReader<OriginalBridge>(IDirect3DSwapChain9*,HWND)\` helpers. **Unknown/off-thread/no-session** returns default \`Snapshot{}\` before optional D3D metadata inspection; the SwapChain path executes \`GetDevice()\` only after same old FIFO reader check, validates the returned device against that same S3 Owner, and always releases \`GetDevice\` COM reference. Does not touch the raw \`active()->receiver\` pointer or enqueue a second command.
- \`m105_p0_present_surface_probe.h\` is an exact copy of the earlier S1 #92 **native-verified** DXVK261 read-only HWND, RT0 vs implicit backbuffer and swapchain metadata probe, with no GPU readback, Present, Flush or Query.

## Optional *M-owned* staged Present sampling

The existing M source already logs only sample milestones 1/2/3/16/60/120/600 around the real original \`l4d2_api_wait::backend\` call. **If M chooses to integrate**, keep that exact backend wait/present call unchanged and call one S1 wrapper at an EXISTING sampled ENTER point, not every frame. One reference example:

~~~cpp
// ORIGINAL server/main.cpp, inside existing sample gate only;
// DeviceBridge is the existing original Host ordered-reader type.
const auto attested =
  ldb_m105_p0_owner_present::deviceOnOriginalReader<DeviceBridge>(
    pD3DDevice, hwnd);
const bool originalGameDevice =
  attested.presentBelongsToAuthenticatedSession;
// Unknown must remain UNKNOWN (not "no game Present").
// SwapChain path: swapchainOnOriginalReader<DeviceBridge>(pSwapChain,hwnd).
// Do NOT print actual HWND/pointer, private paths, or serialize this structure.
~~~

S1 now supplies an **optional source-locked staging script** `scripts/s1_m105_stage_original_host_present_owner.py`: run it only after M's actual `prepare_m105_original_create_device_runtime.py`. It requires the generated Host bytes to match the previous M overlay manifest and copies exactly the two S1 headers into the original `ipc_full` path. It injects the read-only wrapper at the TWO EXISTING sampled Host Present ENTER points before the unchanged backend call. It only compiles if M explicitly defines both `LDB_M105_EXPERIMENTAL_QUEUE_HOOK` and `LDB_M105_P0_OWNER_PRESENT_AUDIT`; the latter remains OFF by default. S1 provides source staging; activation and actual prepared original Client/Host build remain M-owned. A static test of staging is not equivalent to a completed original game build. Before enabling the optional sample, M must demonstrate its actual backend Device/SwapChain Present switch executes on the original \`0xfffd\` reader thread. If the backend uses a worker, these methods conservatively return unknown; bypassing that check is forbidden. The original Host Owner's non-atomic S3/session state is allowed to be read only on the verified serial reader. Do not install a new worker thread/unsynchronized Hook merely to sample.

The sample's \`presentWindowOwnProcess=false\` can be legitimate because the game HWND may belong to the 32-bit Client rather than 64-bit Host. An offscreen RT0 distinct from swapchain backbuffer can be ordinary deferred rendering. A successful native backbuffer comparison or \`D3D_OK\` does not show that the operating system compositor or monitor updated pixels. The S1 #95 original ZIP chronology and S4 genuine displayed-frame evidence remain independent requirements.

## Verification and limits

[Windows native original Owner/S3 + source-only staging CI #49098034071 TERMINAL SUCCESS](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49098034071), job #151029465841. It compiled actual x64 M original Host+S3 COM types, logged `S1_M105_P0_ORIGINAL_READER_PRESENT_GATE_SOURCE_PASS uninstalled_unknown=1 wrong_thread_unknown=1 non_dxvk_device_unknown=1 no_com_getter_when_unknown=1 no_game_pixels=1`, passed **4/4** synthetic original source-stage fail-closed tests, and passed `S1_M105_P0_ORIGINAL_HOST_READ_THREAD_SOURCE_LOCK_PASS`. The original Client32/Host64 prepared C53 game executable with this *optional audit* remains NOT compiled/tested; no actual game frame claim.

The Windows x64 native source-gate CI compiles the **actual M original Host Owner + actual S3 \`m102_registry.cpp\`**. Negative controls require uninstalled Owner / foreign reader / genuine system D3D9 without accepted official261 UID-V2 session to remain UNATTRIBUTED; optional wrappers must never dereference fabricated COM pointers or run metadata getters when the Owner is unknown. Source-lock step refuses moving non-atomic S3 access before checking reader identity and refuses using global \`active()\` as Presenter authority.

This proves only correctness of a fail-closed **unarmed** original Owner and source integration compatibility, **not** a positive game M105 session or screen movement. The previously [S1 #92 official261 Windows genuine D3D9-native test #49088364640](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/actions/runs/49088364640) separately proves original native Device9/SwapChain/HWND surface inspections including wrong/missing expected device negatives; it does not prove this current Owner's actual game accepted session. Combine positive M game provenance with genuine dynamic pixels only when M's Reset safe path is complete.

The old Mode0 frozen package should **not** be rerun; no Mode1/2, FPS/P99 or M106 until the single M-owned repaired package passes actual Reset and moving-display gates.

# M105 P0 — actual original Client32 Reset/ResetEx rebuild Ready boundary (production source, no game execution)

## Central #29 scheduling priority

After M #141 physically bound the complete source-extracted original Host64
`0xfffc` case to the real C53 FIFO reader header, central explicitly halted
additional test adapters. The next acceptance target is an entire original
game Client32 ↔ Host64 executable session with old COM retirement, Reset
backend, matching UID72 ACK, Writer reopen, actual new Link/Backbuffer/Depth
and subsequent Present, followed by S4 independent physical displayed-frame
confirmation. **A compiled executable is not evidence that this session
has executed.**

S2 [#140](https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/pull/140)
found a concrete defect in the **actual original** added LDB
`bridge/src/util/device_reset.h::ClientState::complete`: the void
`commit()` callback can signal `failTransport()`, but the original method
immediately writes `m_ready=true` and returns backend `D3D_OK`. This
contracts a false Ready even though `cooperative()` will later return
`D3DERR_DEVICELOST`. It does **not** prove this happened to the user's
frozen main menu.

## Minimal actual Client32 opt-in source fix

`scripts/m105_p0_stage_actual_client_postrebuild_ready.py` demands the
*exact original* `patches/l4d2-bridge.patch` and M `prepare_m105_original_create_device_runtime.py`
Git blob SHAs. It checks the prepared original C53
`bridge/src/util/device_reset.h` **byte for byte** against the file added
by the original patch, and the prepared real `client/d3d9_device.cpp`
against the existing `work/m105-original-create-device-activation-overlay.json`
actual source SHA. Any drift or duplicate patch fails before writing.
It only modifies those two files in the disposable prepared source tree.

When BOTH `REMIX_BRIDGE_CLIENT` and `LDB_M105_EXPERIMENTAL_QUEUE_HOOK=1`:
- `ClientState::complete` checks actual `transportFailed()` after its
  original void `commit()` and again immediately after updating `m_ready`;
  detected failures return `D3DERR_DEVICELOST` and keep Ready false.
  The original default legacy build branch remains unchanged.
- Both original `Reset` and `ResetEx` callsites, **inside** the real
  `m_resetState.complete(result, [&]{...})` lambda, inspect the local
  `m_pSwapchain`, `m_pImplicitRenderTarget`, optional
  `m_pImplicitDepthStencil`, and `gbBridgeRunning`. Only for
  `m105ResetBackendExpected`, an invalid local rebuild or lost Bridge
  poisons M's original Client lifecycle and `failTransport()` before
  `complete()` can report Ready.

Critically, reopening the original Writer remains **before** sending the
genuine new implicit Link commands (original S2 barrier is unchanged).
Client-local wrapper existence is a *necessary* but not sufficient
condition: it is NOT independent confirmation that the Host processed those
links, a new Presenter was rebound or the DWM displayed a fresh frame.
No new RPC, UID, FIFO/UploadPool calls, COM getters, or new Reset gate.

## Acceptance and limits

Linux compiles and executes the **actual extracted ClientState** C++ with
the M105 flag ON (healthy, backend failed, prior transport failure and
failure DURING original rebuild callback) and OFF (unchanged legacy behavior).
Windows CI stages actual NVIDIA C53 Bridge source in the original precise
preparation order, runs this source-locked surgical patch, then compiles
the **full real Win32 Client `d3d9.dll` and Win64 Host `L4D2Bridge64.exe`**
using the repo's own Meson + MSVC build paths. Both PE machine identities
and SHA256 outputs are recorded. This workflow does NOT execute the game,
install DLLs, bundle an experimental player ZIP, test DXVK ResetEx or grant
positive Host Reset `0xfffc` (which remains `false` by default).

After source and full executable build go green, the **first unverified
runtime boundary** remains the complete game's original Host dispatch:
source-authentic old implicit COM release → actual `0xfffc` in the
running Host → Reset/ResetEx successful backend → original source
consumes matching ACK → Client Writer reopen/new implicit Links →
subsequent Host Present → independent S4 moving displayed frames.
One centralized default-off Mode0 run, if authorized, should cover
this in the same session. No FPS or Mode1/2/M106 trials before display
correctness; stable v1.3.8 and M100 protocol remain untouched.


## Hard offline boundary verified against actual NVIDIA original Host entrypoint

The original production C53 `server/main.cpp::wWinMain` is not a
standalone test RPC server. Before `ProcessDeviceCommandQueue()`, it
requires the real client-invoked unique GUID and matching bridge version,
initializes the original shared reader/writer channels and resources, waits
for the client-originated `Bridge_Syn`, gets the client process handle,
initializes the D3D9 backend, sends `Bridge_Ack`, and waits for genuine
`Bridge_Continue` before entering the original command switch.
Running its PE file with invented command-line arguments or just observing
an executable exit would NOT execute its original `0xfffc` Reset path.

Thus the source+full PE32/PE64 compilation here is the correct final
offline check for the Client readiness fix. The **first missing proof**
remains an actual original client/game process completing that handshake,
issuing the original Reset/ResetEx within one session, and then producing
new authentic implicit Link and Host Present events. Recreating all this
with another ad-hoc native adapter is explicitly outside central #29's
priority. After a centrally reviewed one-shot default-off Mode0 package,
the same game run should capture the joined source/Host S1 old COM release
and fresh shadow, original UID72/Writer ACK result, S2 Client readiness
markers, and S4 independently verified moving displayed pixels.

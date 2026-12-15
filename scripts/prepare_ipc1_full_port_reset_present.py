# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""F05: repair outer Reset/Present adaptation without editing NVIDIA IPC1.

Reset response uses the original queue's non-consuming peek and one total
deadline; no new reply, wire field, queue, credit or transport algorithm.
This is not a fix for the original data-queue liveness rejection.
"""
from pathlib import Path
import argparse
import json

from prepare_ipc1_nvidia_original import ROOT, prepare, assert_bytes
from prepare_ipc1_full_port_surface import once, sha
from prepare_ipc1_full_port_buffer import case_region
from prepare_ipc1_full_port_query_state import stage as stage_query, span

DEVICE = "bridge/src/client/d3d9_device.cpp"
SWAP = "bridge/src/client/d3d9_swapchain.cpp"
RESET = "bridge/src/util/device_reset.h"
HOST = "bridge/src/server/main.cpp"

def stage(source):
    source = source.resolve()
    assert_bytes(source)
    dp, sp, rp, hp = (source / p for p in (DEVICE, SWAP, RESET, HOST))
    d = dp.read_text(encoding="utf-8")
    s = sp.read_text(encoding="utf-8")
    r = rp.read_text(encoding="utf-8")
    h = hp.read_text(encoding="utf-8")
    marker = "template<bool EnableSync>\nHRESULT Direct3DDevice9Ex_LSS<EnableSync>::"
    receive = span(d, marker + "receiveResetResponse(", "\ntemplate<bool EnableSync>")
    updated = once(receive,
      "[&]() { return Result::Success == DeviceBridge::waitForCommand(Commands::Bridge_Response,\n      300000, nullptr, true, uid); },",
      """[&]() {
      // Original waitForCommand takes a PER-ATTEMPT duration, not a deadline.
      // Preserve the queue and UID wire, bound only this mandatory RPC wait.
      const ULONGLONG start = GetTickCount64();
      while (gbBridgeRunning) {
        const DWORD slice = bridge_reset::waitSlice(start, 300000u, GetTickCount64(), 100u);
        if (!slice) { return false; }
        Result peekResult;
        const Header header = DeviceBridge::getReaderChannel().commands->peek(peekResult, slice);
        if (peekResult == Result::Success) {
          // This single FIFO boundary cannot legally consume another UID.
          return gbBridgeRunning && header.command == Commands::Bridge_Response && header.pHandle == uid;
        }
        if (peekResult != Result::Timeout) { return false; }
      }
      return false;
    },""")
    updated = once(updated, "if (!gbBridgeRunning) { return D3DERR_DEVICELOST; }",
                   "if (!gbBridgeRunning) { m_resetState.failTransport(); return D3DERR_DEVICELOST; }")
    d = once(d, receive, updated)
    for method in ("Reset", "ResetEx"):
        body = span(d, marker + method + "(", "\ntemplate<bool EnableSync>" if method == "ResetEx" else "\nHRESULT syncOnPresent()")
        changed = once(body, "    initImplicitObjects(presParam);",
          """    initImplicitObjects(presParam);
    // Ready means local rebuild completed with the original bridge still live.
    // This is NOT independent proof of Host Link or visible pixels.
    if (!gbBridgeRunning || !m_pSwapchain || !m_pImplicitRenderTarget ||
        (presParam.EnableAutoDepthStencil && !m_pImplicitDepthStencil)) {
      m_resetState.failTransport();
      gbBridgeRunning = false;
      return;
    }""")
        d = once(d, body, changed)
    r = once(r, "    commit();\n    m_ready.store(true);",
      "    commit();\n    if (transportFailed()) { return D3DERR_DEVICELOST; }\n    m_ready.store(true);")
    # Original semaphore errors were positive Win32 codes in an HRESULT API.
    sync = span(d, "HRESULT syncOnPresent() {", "\ntemplate<bool EnableSync>")
    changed = once(sync, "return ERROR_SEM_TIMEOUT;",
                   "gbBridgeRunning = false; // late Present credit must not satisfy a later frame\n      return D3DERR_DEVICELOST;")
    changed = once(changed, "return ERROR_OPERATION_ABORTED;", "return D3DERR_DEVICELOST;")
    d = once(d, sync, changed)
    ex = span(d, marker + "PresentEx(", "\ntemplate<bool EnableSync>")
    ex_new = once(ex, "  assert(m_ex);", "  if (!m_ex) { return D3DERR_INVALIDCALL; }\n  if (!m_resetState.ready() || !m_pSwapchain) { return D3DERR_DEVICELOST; }")
    d = once(d, ex, ex_new)
    s = once(s, "  if (syncResult == ERROR_SEM_TIMEOUT) {\n    return ERROR_SEM_TIMEOUT;\n  }",
             "  if (FAILED(syncResult)) { return syncResult; }")
    # Audit that the existing LDB Host paths still contain the mandatory
    # reset result and the presenter/Steam window route; do not duplicate them.
    for name in ("Reset", "ResetEx"):
        body = case_region(h, "IDirect3DDevice9Ex_" + name)
        for token in ("configureOverlayPresenter(PresentationParameters)", "ServerMessage response(Commands::Bridge_Response, currentUID);",
                      "response.send_data(hresult);", "if (pSwapChain) { pSwapChain->Release(); }"):
            if token not in body:
                raise ValueError("host reset path missing: " + name + " " + token)
        if "SEND_OPTIONAL_SERVER_RESPONSE" in body:
            raise ValueError("mandatory reset response replaced by optional response")
    for token in ("overlayPresentWindow(", "gOverlayPresenter->findReShade()", "gOverlayPresenter->route(original)",
                  "updateSteamWindows(", "gSwapchainReferences"):
        if token not in h:
            raise ValueError("retained presentation feature absent: " + token)
    for p, value in ((dp,d),(sp,s),(rp,r)):
        p.write_text(value, encoding="utf-8", newline="\n")
    assert_bytes(source)
    receipt = {"profile":"IPC1-full-port-F05-reset-present",
               "original_seven_unchanged":True, "client_device_sha256":sha(d),
               "client_swapchain_sha256":sha(s), "reset_state_sha256":sha(r),
               "host_sha256":sha(h), "reset_wait_total_budget_ms":300000,
               "reset_wait_original_peek":True, "reset_wrong_uid_consumed":False,
               "present_failure_hresult":True, "host_presenter_source_retained":True,
               "host_link_runtime_verified":False, "game_pixels_verified":False,
               "runtime_proven":False, "player_ready":False,
               "original_liveness_negative_still_applies":True}
    out = ROOT / "work/ipc1-full-port-reset-present.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_FULL_PORT_RESET_PRESENT_STAGED",json.dumps(receipt,sort_keys=True))

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=ROOT/".deps/ipc1-full-port-surface")
    a=p.parse_args()
    if a.source.exists():
        p.error("fresh source path required")
    prepare(a.source)
    stage_query(a.source)
    stage(a.source)

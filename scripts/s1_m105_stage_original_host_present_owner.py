#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 optional read-only original Host Presenter diagnostics, NOT default game.

Run ONLY after M's source-locked prepare_m105_original_create_device_runtime.py
in the same prepared original C53 Client32/Host64 source checkout.
Does not change original Present call, backend wait, FIFO, or Reset.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

SRC = ROOT / "experiments/ipc-3.0/direct-span"
DEST = UTIL / "ipc_full"
HOST = UTIL.parent / "server/main.cpp"
PREV = ROOT / "work/m105-original-create-device-activation-overlay.json"
OUT = ROOT / "work/s1-m105-p0-present-owner-optional-overlay.json"
FLAG = "LDB_M105_P0_OWNER_PRESENT_AUDIT"
GUARD = ("#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) "
         "&& LDB_M105_EXPERIMENTAL_QUEUE_HOOK && defined(" + FLAG + ") "
         "&& " + FLAG)
HEADERS = ("m105_p0_present_surface_probe.h",
           "m105_p0_owner_present_attestation.h")
PRESENT = (
    ("pSwapChain->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion, dwFlags)",
     "SWAPCHAIN",
     "ldb_m105_p0_owner_present::swapchainOnOriginalReader<DeviceBridge>(pSwapChain,hwnd)"),
    ("pD3DDevice->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion)",
     "DEVICE",
     "ldb_m105_p0_owner_present::deviceOnOriginalReader<DeviceBridge>(pD3DDevice,hwnd)")
)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def patch(host):
    include='#include "ipc_full/m105_original_create_device_host.h"'
    if host.count(include) != 1:
        raise ValueError("S1 original M105 Host Owner include missing or duplicate")
    host = host.replace(include, include + "\n" + GUARD + "\n"
                        '#include "ipc_full/m105_p0_owner_present_attestation.h"\n'
                        '#pragma message("S1_M105_P0_ACTUAL_C53_HOST_PRESENTER_AUDIT_ENABLED")\n'
                        "#endif", 1)
    for original, path, sample in PRESENT:
        line = ("        const auto hresult = l4d2_api_wait::backend("
                "[&]() { return " + original + "; });")
        if host.count(line) != 1:
            raise ValueError("S1 exact original Host " + path
                             + " backend Present source changed")
        extra = (
            GUARD + "\n"
            "        if(m105PresentSample) {\n"
            "          const auto m105P0OwnerPresent=" + sample + ";\n"
            "          Logger::info(\"S1_M105_GAME_HOST_PRESENT_OWNER path=" + path
            + " count=\"+std::to_string(m105PresentNum)"
            + "+\" authenticated=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentBelongsToAuthenticatedSession))"
            + "+\" backbuffer=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.backbufferRead))"
            + "+\" rt0_is_backbuffer=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.rtIsPresentBackbuffer))"
            + "+\" hwnd_alive=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowAlive))"
            + "+\" window_client_area=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowHasClientArea)));\n"
            "        }\n"
            "#endif\n"
        )
        host=host.replace(line,extra+line,1)
    if host.count("S1_M105_GAME_HOST_PRESENT_OWNER path=")!=2:
        raise ValueError("S1 original Host sampled paths not exact")
    return host

def main():
    staged=json.loads(PREV.read_text(encoding="utf-8"))
    key=HOST.relative_to(ROOT).as_posix()
    before=HOST.read_bytes()
    if digest(before)!=staged["source_sha"][key]["after"]:
        raise RuntimeError("S1 original Host must follow exact M CreateDevice staging")
    if staged["game_session_auto_enabled"] or staged["bridge_conf_default_enabled"]:
        raise RuntimeError("refuse optional Presenter probe on auto-armed M105")
    items={}
    for name in HEADERS:
        data=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
        target=DEST/name
        if target.exists():
            raise RuntimeError("duplicate S1 original Host Presenter header")
        target.write_bytes(data)
        items[target.relative_to(ROOT).as_posix()]=digest(data)
    after=patch(before.decode("utf-8")).encode("utf-8")
    HOST.write_bytes(after)
    OUT.write_text(json.dumps({
       "schema":"ldb.s1.m105.p0.real-original-host-present-owner-optin.v1",
       "source_sha_before":digest(before), "source_sha_after":digest(after),
       "host_path":key, "headers":items, "runtime_default_enabled":False,
       "requires_m105_original_queue_hook":True,
       "requires_explicit_compile_flag":FLAG,
       "backend_present_changed":False,
       "new_ipc_or_gpu_readback":False,
       "real_game_pixels_proven":False,
       "actual_game_probe_compiled_or_executed":False,
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("S1_M105_P0_ORIGINAL_HOST_OWNER_PRESENT_SOURCE_STAGED_PASS "
          "optin_only=1 device=1 swapchain=1 no_new_queue=1")

if __name__=="__main__":
    main()

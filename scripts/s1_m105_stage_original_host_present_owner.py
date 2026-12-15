#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 optional read-only original Host Presenter diagnostics, NOT default game.

Adds Owner read-side provenance ONLY to already-PREPARED C53 ipc_full header.
The tracked M CreateDevice Host/Client source and its exact git blob LOCKS are
UNCHANGED; S1 overlays only after M's validated native staging.
No new game Present, FIFO, Reset, IPC or default runtime feature.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

SRC = ROOT / "experiments/ipc-3.0/direct-span"
DEST = UTIL / "ipc_full"
HOST = UTIL.parent / "server/main.cpp"
PREV = ROOT / "work/m105-original-create-device-activation-overlay.json"
OWNER = DEST / "m105_original_create_device_host.h"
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
     "ldb_m105_p0_owner_present::swapchainOnBackend(m105PresentClaim,pSwapChain,hwnd)"),
    ("pD3DDevice->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion)",
     "DEVICE",
     "ldb_m105_p0_owner_present::deviceOnBackend(m105PresentClaim,pD3DDevice,hwnd)")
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
        # Keep EXACTLY ONE original l4d2_api_wait::backend call and ONE
        # unchanged real Device9/SwapChain9::Present call. Only the closure
        # body gains a sparse, read-only metadata inspection BEFORE Present,
        # on the existing actual backend execution thread. All original
        # S3/Session/DeviceKey state is inspected on the FIFO reader BEFORE
        # the synchronous backend() call, never from that backend thread.
        line = ("        const auto hresult = l4d2_api_wait::backend("
                "[&]() { return " + original + "; });")
        if host.count(line) != 1:
            raise ValueError("S1 exact original Host " + path
                             + " backend Present source changed")
        reader=(
            GUARD + "\n"
            "        const auto m105PresentClaim=m105PresentSample?\n"
            "            ldb_m105_p0_owner_present::captureOnOriginalReader<DeviceBridge>():\n"
            "            ldb_m105_p0_owner_present::BorrowedOriginalPresentClaim{};\n"
            "        ldb_m105_p0_surface::Snapshot m105P0OwnerPresent{};\n"
            "#endif\n")
        backend=(
            "        const auto hresult = l4d2_api_wait::backend([&]() {\n"
            +GUARD+"\n"
            "          if(m105PresentSample)\n"
            "            m105P0OwnerPresent="+sample+";\n"
            "#endif\n"
            "          return "+original+";\n"
            "        });")
        trace=(
            GUARD + "\n"
            "        if(m105PresentSample) {\n"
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
            "m105P0OwnerPresent.presentWindowHasClientArea))"
            "+\" window_visible=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowVisible))"
            "+\" window_host_process=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowOwnProcess))"
            "+\" window_monitor=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowHasMonitor))"
            "+\" window_focus_match=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentWindowEqualsFocus))"
            "+\" window_override=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.explicitDestWindowOverride))"
            "+\" present_params=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.presentParametersRead))"
            "+\" backbuffer_valid=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.backbufferValidDimensions))"
            "+\" backbuffer_width=\"+std::to_string("
            "m105P0OwnerPresent.backbufferWidth)"
            "+\" backbuffer_height=\"+std::to_string("
            "m105P0OwnerPresent.backbufferHeight)"
            "+\" client_width=\"+std::to_string("
            "m105P0OwnerPresent.clientWidth)"
            "+\" client_height=\"+std::to_string("
            "m105P0OwnerPresent.clientHeight)"
            "+\" surface_equal_size=\"+std::to_string(uint32_t("
            "m105P0OwnerPresent.surfaceDimensionsEqual))"
            "+\" swap_effect=\"+std::to_string("
            "m105P0OwnerPresent.swapEffect)"
            "+\" backbuffer_format=\"+std::to_string("
            "m105P0OwnerPresent.backbufferFormat)"
            "+\" session_tag=\"+std::to_string(m105P0OwnerPresent.sessionTag)"
            "+\" stream=\"+std::to_string(m105P0OwnerPresent.streamId)"
            "+\" epoch=\"+std::to_string(m105P0OwnerPresent.deviceEpoch)"
            "+\" swapchain_tag=\"+std::to_string(m105P0OwnerPresent.swapchainTag)"
            "+\" window_tag=\"+std::to_string(m105P0OwnerPresent.windowTag)"
            "+\" phase=BEFORE_PRESENT_ON_BACKEND\");\n"
            "        }\n"
            "#endif")
        host=host.replace(line,reader+backend+"\n"+trace,1)
    if host.count("S1_M105_GAME_HOST_PRESENT_OWNER path=")!=2:
        raise ValueError("S1 original Host sampled paths not exact")
    return host


def gitblob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def patch_owner(text):
    """Surgically extend ONLY the imported original M Host Owner; reject drift."""
    def one(old,new):
        nonlocal text
        if text.count(old)!=1:
            raise ValueError("original M Owner source drift at " + old[:85])
        text=text.replace(old,new,1)
    one("#include <Windows.h>\n",
        "#include <Windows.h>\n#include <atomic>\n")
    one("  uint32_t installedOriginalX86DeviceHandle_=0;\npublic:",
        "  uint32_t installedOriginalX86DeviceHandle_=0;\n"
        "  // S1 read-only original FIFO reader identity; never global Endpoint.\n"
        "  std::atomic<DWORD> presentingOriginalReaderThread_{0};\n  // Borrowed, NOT refcounted; S3 retains the exact original COM Device9.\n  IDirect3DDevice9* originalPresenterExpectedDevice_=nullptr;\npublic:")
    one("    loanFence_=std::move(verifiedLoans);\n    return true;",
        "    loanFence_=std::move(verifiedLoans);\n"
        "    originalPresenterExpectedDevice_=realHostDevice;\n    presentingOriginalReaderThread_.store(GetCurrentThreadId(),\n"
        "        std::memory_order_release);\n    return true;")
    method="""  // Read-side only: same serialized original Host FIFO reader owns
  // the original CreateDevice, V2 head, Reset and this sampled Present.
  // Never access non-atomic s3_/session_ on a foreign callback thread.
  bool originalPresenterOnQueueReaderThread() const noexcept {
    const DWORD owner=presentingOriginalReaderThread_.load(
        std::memory_order_acquire);
    return owner && GetCurrentThreadId()==owner;
  }
  // The original S3 registry retains this genuine COM Device9 and
  // authorizes exact sessionNonce/streamId/epoch/Host DeviceKey.
  // A raw global active() endpoint alone cannot attribute a Present.
  IDirect3DDevice9* sampledOriginalPresentDeviceOnReader(
      IDirect3DDevice9* actualPresentDevice) const noexcept {
    if(!originalPresenterOnQueueReaderThread() || !actualPresentDevice)
      return nullptr;
    if(!installed() ||
       !s3_->isFor(installedKey_,actualPresentDevice))return nullptr;
    return actualPresentDevice; // borrowed only within THIS reader callback
  }
  // Diagnostic-only identity, read on the SAME original FIFO Reader
  // after S3 checked this very IDirect3DDevice9 and current Host DeviceKey.
  bool sampledOriginalPresentKeyOnReader(
      IDirect3DDevice9* actualPresentDevice,
      ldb_m105::DeviceKey& out) const noexcept {
    out={};
    if(!sampledOriginalPresentDeviceOnReader(actualPresentDevice))
      return false;
    out=installedKey_;
    return true;
  }
  // Split-phase provenance: read Owner/DeviceKey on original FIFO Reader,
  // but execute all D3D9 COM getters INSIDE the already-existing backend
  // callback. The original reader waits synchronously, so Reset/detach
  // cannot retire this S3-owned borrowed COM device until it completes.
  bool sampledOriginalPresenterClaimOnReader(
      IDirect3DDevice9*& expected,
      ldb_m105::DeviceKey& key) const noexcept {
    expected=nullptr;key={};
    if(!originalPresenterOnQueueReaderThread() || !installed() ||
       loanFence_->closed() ||
       !s3_->isFor(installedKey_,originalPresenterExpectedDevice_))
      return false;
    expected=originalPresenterExpectedDevice_;
    key=installedKey_;
    return true;
  }
"""
    one("  // Called from the actual original Host64 DeviceBridge queue loop, AFTER\n",
        method+"  // Called from the actual original Host64 DeviceBridge queue loop, AFTER\n")
    one("    installedOriginalX86DeviceHandle_=0;return true;",
        "    installedOriginalX86DeviceHandle_=0;\n"
        "    originalPresenterExpectedDevice_=nullptr;\n    presentingOriginalReaderThread_.store(0,std::memory_order_release);\n"
        "    return true;")
    if text.count("originalPresenterOnQueueReaderThread()")!=3:
        raise ValueError("S1 reader gate duplicated or disabled")
    return text

def main():
    staged=json.loads(PREV.read_text(encoding="utf-8"))
    key=HOST.relative_to(ROOT).as_posix()
    before=HOST.read_bytes()
    if digest(before)!=staged["source_sha"][key]["after"]:
        raise RuntimeError("S1 original Host must follow exact M CreateDevice staging")
    if staged["game_session_auto_enabled"] or staged["bridge_conf_default_enabled"]:
        raise RuntimeError("refuse optional Presenter probe on auto-armed M105")
    owner_before=OWNER.read_bytes().replace(b"\r\n",b"\n")
    tracked=(SRC/OWNER.name).read_bytes().replace(b"\r\n",b"\n")
    expected=staged["source_blobs"][OWNER.name]
    if not expected or gitblob(owner_before)!=expected or owner_before!=tracked:
        raise RuntimeError("S1 imported original Owner not identical to M pinned source")
    owner_after=patch_owner(owner_before.decode("utf-8")).encode("utf-8")
    items={}
    for name in HEADERS:
        data=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
        target=DEST/name
        if target.exists():
            raise RuntimeError("duplicate S1 original Host Presenter header")
        target.write_bytes(data)
        items[target.relative_to(ROOT).as_posix()]=digest(data)
    after=patch(before.decode("utf-8")).encode("utf-8")
    OWNER.write_bytes(owner_after)
    HOST.write_bytes(after)
    OUT.write_text(json.dumps({
       "schema":"ldb.s1.m105.p0.real-original-host-present-owner-optin.v1",
       "source_sha_before":digest(before), "source_sha_after":digest(after),
       "host_path":key, "headers":items, "runtime_default_enabled":False,
       "original_owner_source_git_blob":expected,
       "staged_owner_sha256_before":digest(owner_before),
       "staged_owner_sha256_after":digest(owner_after),
       "tracked_m_host_client_sources_modified":False,
       "requires_m105_original_queue_hook":True,
       "requires_explicit_compile_flag":FLAG,
       "backend_present_changed":False,
       "same_backend_dispatch_count":True,
       "d3d9_getters_only_inside_existing_backend":True,
       "new_ipc_or_gpu_readback":False,
       "real_game_pixels_proven":False,
       "actual_game_probe_compiled_or_executed":False,
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("S1_M105_P0_ORIGINAL_HOST_OWNER_PRESENT_SOURCE_STAGED_PASS "
          "optin_only=1 device=1 swapchain=1 original_owner_overlaid=1 m_source_unchanged=1 no_new_queue=1")

if __name__=="__main__":
    main()

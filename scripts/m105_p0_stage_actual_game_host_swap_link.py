#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Optional actual Host64 server/main.cpp gpD3DSwapChains Link/Present witness.

Run ONLY after the source-locked original C53 M CreateDevice AND S1 opt-in
Host Presenter stages. No production upstream/track file is rewritten.
The compiled original Host Link/Destroy/Reset/SWAPCHAIN Present cases are
instrumented read-only. Pre-0xfffd implicit swapchain creation is retained.
"""
import hashlib
import json
from pathlib import Path
import s1_m105_stage_original_host_present_owner as s1

ROOT=s1.ROOT
HOST=s1.HOST
DEST=s1.DEST
SRC=s1.SRC
PREV=s1.OUT
OUT=ROOT/"work/m105-p0-actual-host-swap-link-audit.json"
GUARD=s1.GUARD
HEADER="m105_p0_actual_host_swap_link_audit.h"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def once(source,before,after):
    count=source.count(before)
    if count!=1:
        raise ValueError(f"original Host source link-seam drift count={count}: {before[:115]}")
    return source.replace(before,after,1)

def case_insert(source,begin,end,before,after):
    if source.count(begin)!=1 or source.count(end)!=1:
        raise ValueError("real original Host reset case labels drift")
    start=source.index(begin)
    stop=source.index(end,start+len(begin))
    if stop<=start:
        raise ValueError("Host case order changed")
    section=once(source[start:stop],before,after)
    return source[:start]+section+source[stop:]

def patch(host):
    # This is the real prepared Host source, NOT the #119 synthetic host
    # fixture. S1 already wired the actual original Present backend closure.
    host=once(host,
        '#include "ipc_full/m105_p0_owner_present_attestation.h"',
        '#include "ipc_full/m105_p0_owner_present_attestation.h"\n'
        '#include "ipc_full/'+HEADER+'"\n'
        '#pragma message("M105_P0_ACTUAL_GAME_HOST_SWAPCHAIN_LINK_AUDIT_COMPILED")')
    link_begin="      case IDirect3DDevice9Ex_LinkSwapchain:\n"
    link_end="      case IDirect3DDevice9Ex_LinkBackBuffer:\n"
    link_old="          gpD3DSwapChains[pClientSwapchain] = pSwapChain;"
    link_new=(link_old+"\n"+GUARD+"\n"
        "          // Actual gpD3DSwapChains assignment just happened. The\n"
        "          // Client implicit SwapChain constructor can emit this Link\n"
        "          // BEFORE 0xfffd HostOwner is authenticated: retain it as\n"
        "          // an unauthenticated candidate until future PRESENT.\n"
        "          ldb_m105_p0_swap_link::originalReaderLinks().record(\n"
        "            uint32_t(pClientSwapchain),uint32_t(currentUID),\n"
        "            pD3DDevice,pSwapChain,\n"
        "            ldb_m105_create_device::originalGameOwner<DeviceBridge>().installed());\n"
        "#endif")
    host=case_insert(host,link_begin,link_end,link_old,link_new)
    # This is the original old Host Destroy BEFORE its COM release. The
    # watcher never owns a COM ref or dereferences a recorded pointer.
    destroy_begin="      case IDirect3DSwapChain9_Destroy:\n"
    destroy_end="      case IDirect3DSwapChain9_Present:\n"
    // LDB's ACTUAL production Host does not call safeDestroy directly:
    // it releases gSwapchainReferences children and conditionally releases
    // the chain. Invalidate BEFORE that real COM retirement, never depend
    // on upstream NVIDIA's now-replaced safeDestroy line.
    old="        const auto& pSwapChain = gpD3DSwapChains[pHandle];"
    new=(old+"\n"+GUARD+"\n"
        "        ldb_m105_p0_swap_link::originalReaderLinks().forgetHandle(\n"
        "            uint32_t(pHandle));\n"
        "#endif")
    host=case_insert(host,destroy_begin,destroy_end,old,new)
    # Reset may retire and later reuse actual COM pointer addresses. Forget
    # stale recorded links BEFORE calling either original real backend Reset.
    for label,following in (
       ("      case IDirect3DDevice9Ex_Reset:\n",
        "      case IDirect3DDevice9Ex_ResetEx:\n"),
       ("      case IDirect3DDevice9Ex_ResetEx:\n",
        "      case IDirect3DDevice9Ex_Present:\n"),
    ):
        head="        GET_RES(pD3DDevice, gpD3DDevices);"
        insertion=(head+"\n"+GUARD+"\n"
          "        ldb_m105_p0_swap_link::originalReaderLinks().forgetDevice(\n"
          "            pD3DDevice);\n"
          "#endif")
        host=case_insert(host,label,following,head,insertion)
    # The actual Host gpD3DSwapChains lookup was already completed by
    # the unmodified GET_RES macro. Reader borrows expected S3 Device9
    # from S1, so all comparisons are purely pointer identity on this
    # SAME original FIFO thread BEFORE its synchronous backend callback.
    present_begin="      case IDirect3DSwapChain9_Present:\n"
    present_end="      case IDirect3DSwapChain9_GetFrontBufferData:\n"
    read_before=("        const auto hresult = l4d2_api_wait::backend([&]() {\n"
         +GUARD+"\n"
         "          if(m105PresentSample)\n"
         "            m105P0OwnerPresent=ldb_m105_p0_owner_present::swapchainOnBackend(\n"
         "m105PresentClaim,pSwapChain,hwnd);\n")
    # S1's actual sample method is emitted on a SINGLE line. Match exact
    # original text rather than the human formatted alternative above.
    read_before=("        const auto hresult = l4d2_api_wait::backend([&]() {\n"
        +GUARD+"\n"
        "          if(m105PresentSample)\n"
        "            m105P0OwnerPresent=ldb_m105_p0_owner_present::swapchainOnBackend(m105PresentClaim,pSwapChain,hwnd);\n")
    reader=(GUARD+"\n"
        "        // Sample *actual* original Host map only. This is never\n"
        "        // the #119 test-local x86Handle -> COM dictionary.\n"
        "        const auto m105MappedLink=m105PresentSample ?\n"
        "          ldb_m105_p0_swap_link::originalReaderLinks().inspect(\n"
        "            uint32_t(rpcHeader.pHandle),pSwapChain,\n"
        "            m105PresentClaim.expected,gpD3DSwapChains) :\n"
        "          ldb_m105_p0_swap_link::PresentRoute{};\n"
        "        if(m105PresentSample)\n"
        "          Logger::info(\"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=\"+\n"
        "            std::to_string(m105PresentNum)+\n"
        "            \" link_seen=\"+std::to_string(uint32_t(m105MappedLink.linkObserved))+\n"
        "            \" preowner_link=\"+std::to_string(uint32_t(m105MappedLink.preOwnerLink))+\n"
        "            \" link_uid=\"+std::to_string(m105MappedLink.originalLinkUid)+\n"
        "            \" map_match=\"+std::to_string(uint32_t(m105MappedLink.activeMappingMatchesOriginalLink))+\n"
        "            \" chain_match=\"+std::to_string(uint32_t(m105MappedLink.originalChainMatchesLinkedChain))+\n"
        "            \" owner_match=\"+std::to_string(uint32_t(m105MappedLink.linkParentIsAuthenticatedOwner))+\n"
        "            \" authenticated=\"+std::to_string(uint32_t(m105MappedLink.authenticatedLinkAndPresent))+\n"
        "            \" phase=BEFORE_PRESENT_ON_ORIGINAL_READER\");\n"
        "#endif\n")
    host=case_insert(host,present_begin,present_end,
        read_before,reader+read_before)
    if (host.count("M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=")!=1 or
        host.count("M105_P0_ACTUAL_GAME_HOST_SWAPCHAIN_LINK_AUDIT_COMPILED")!=1 or
        host.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")!=1 or
        host.count("m105MappedLink.authenticatedLinkAndPresent")!=1 or
        host.count("ldb_m105_p0_swap_link::originalReaderLinks().forgetDevice(")!=2 or
        host.count("ldb_m105_p0_swap_link::originalReaderLinks().forgetHandle(")!=1 or
        host.count("ldb_m105_p0_swap_link::originalReaderLinks().record(")!=1 or
        host.count("ldb_m105_p0_owner_present::swapchainOnBackend(")!=1):
        raise ValueError("actual Host original map lifecycle link/present invariant drift")
    return host

def main():
    prior=json.loads(PREV.read_text("utf-8"))
    current=HOST.read_bytes()
    if (sha(current)!=prior["source_sha_after"] or
        prior["runtime_default_enabled"] or
        prior["tracked_m_host_client_sources_modified"] or
        prior["actual_game_probe_compiled_or_executed"]):
        raise RuntimeError("real production Host MUST be prepared by exact S1 opt-in stage")
    if prior["source_sha_before"] == prior["source_sha_after"]:
        raise RuntimeError("previous original Host Present instrumentation missing")
    data=(SRC/HEADER).read_bytes().replace(b"\r\n",b"\n")
    path=DEST/HEADER
    if path.exists():
        raise RuntimeError("pre-existing source duplicate Host Link witness")
    staged=patch(current.decode("utf-8")).encode("utf-8")
    path.write_bytes(data)
    HOST.write_bytes(staged)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.p0.actual-original-host-swap-link-provenance.v1",
      "read_only_preowner_link_preserved":True,
      "actual_production_gpD3DSwapChains_assignment":True,
      "actual_production_host_swapchain_present_reader":True,
      "original_host_link_uid_observed":True,
      "mapped_actual_host_swapchain_and_verified_owner_compared":True,
      "s1_original_present_owner_reader_required":True,
      "real_host_original_queue_still_owned":True,
      "reset_and_destroy_invalidate_stale_link":True,
      "no_new_com_getters_or_addref":True,
      "no_new_ipc_or_gpu_work":True,
      "fixed_capacity_no_allocation":True,
      "runtime_default_off":True,
      "main_menu_pixels_changed_proven":False,
      "actual_game_session_executed":False,
      "host_source_sha_before":sha(current),
      "host_source_sha_after":sha(staged),
      "host_link_header_sha256":sha(data),
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_REAL_ORIGINAL_HOST_SWAPCHAIN_MAP_STAGE_PASS"
      " actual_host_map=1 original_fifo=1 preowner_link_possible=1"
      " real_original_swapchain_present_hook=1 read_only=1"
      " reset_game=0 moving_pixels=0")

if __name__=="__main__":
    main()

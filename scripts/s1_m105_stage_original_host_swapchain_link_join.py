#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 P0 optional REAL original Host LinkSwapchain->map->Present association.

Run AFTER M's source-locked original game staging and S1's optional
original Host Presenter stage. Touches generated Host main.cpp ONLY;
no original tracked M Host/Client/Reset, no COM getter, IPC, Present or GPU
readback. Tags are non-authenticating, ephemeral comparison hints only.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL

HOST=UTIL.parent/"server/main.cpp"
PREV=ROOT/"work/s1-m105-p0-present-owner-optional-overlay.json"
OUT=ROOT/"work/s1-m105-p0-real-original-swapchain-link-map-overlay.json"
GUARD=("#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) "
       "&& LDB_M105_EXPERIMENTAL_QUEUE_HOOK && defined("
       "LDB_M105_P0_OWNER_PRESENT_AUDIT) && LDB_M105_P0_OWNER_PRESENT_AUDIT")
LINK_OLD="""        const auto hresult = pD3DDevice->GetSwapChain(0, &pSwapChain);
        if (SUCCEEDED(hresult)) {
          gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);
          gpD3DSwapChains[pClientSwapchain] = pSwapChain;
        }
"""
LINK_TRACE=r'''        // AFTER original production gpD3DSwapChains map insert. Reader-only.
        // Existing GetSwapChain, map ownership and COM reference stay EXACT.
''' + GUARD + r'''
        static uint32_t s1OriginalLinkSamples=0;
        if(s1OriginalLinkSamples++<128u) {
          const auto s1Mapped=gpD3DSwapChains.find(pClientSwapchain);
          const bool s1MappingOK=SUCCEEDED(hresult) && pSwapChain &&
             s1Mapped!=gpD3DSwapChains.end() && s1Mapped->second==pSwapChain;
          const auto s1OwnerAtLink=
             ldb_m105_p0_owner_present::captureOnOriginalReader<DeviceBridge>();
          const bool s1OwnerDeviceAtLink=s1OwnerAtLink &&
             s1OwnerAtLink.expected==pD3DDevice;
          const uint64_t s1Salt=ldb_m105_p0_owner_present::processComparisonSalt();
          Logger::info("S1_M105_GAME_HOST_SWAPCHAIN_LINK"
            " mapped="+std::to_string(uint32_t(s1MappingOK))
            +" owner_at_link="+std::to_string(uint32_t(s1OwnerDeviceAtLink))
            +" link_handle_tag="+std::to_string(
              ldb_m105_p0_surface::opaqueComparisonTag(
                 uint64_t(pClientSwapchain),s1Salt))
            +" mapped_chain_tag="+std::to_string(
              ldb_m105_p0_surface::opaqueComparisonTag(
                 s1MappingOK?
                   uint64_t(reinterpret_cast<uintptr_t>(pSwapChain)):uint64_t(0),
                 s1Salt))
            +" phase=AFTER_ORIGINAL_MAP_INSERT");
        }
#endif
'''
SWAP_TRACE=r'''          const auto s1OriginalMapIt=gpD3DSwapChains.find(pSwapChainHandle);
          const bool s1OriginalMapMatches=pSwapChain &&
            s1OriginalMapIt!=gpD3DSwapChains.end() &&
            s1OriginalMapIt->second==pSwapChain;
'''
SWAP_EXTRA=r'''+" link_handle_tag="+std::to_string(
            ldb_m105_p0_surface::opaqueComparisonTag(
              uint64_t(pSwapChainHandle),
              ldb_m105_p0_owner_present::processComparisonSalt()))
          +" mapped_chain_tag="+std::to_string(
            ldb_m105_p0_surface::opaqueComparisonTag(
              s1OriginalMapMatches?
                uint64_t(reinterpret_cast<uintptr_t>(pSwapChain)):uint64_t(0),
              ldb_m105_p0_owner_present::processComparisonSalt()))
          +" map_entry_matches="+std::to_string(uint32_t(s1OriginalMapMatches))
          '''
def sha(data):
    return hashlib.sha256(data).hexdigest()

def patch(source):
    if "S1_M105_GAME_HOST_SWAPCHAIN_LINK" in source or \
       "s1OriginalMapMatches" in source:
        raise ValueError("duplicate S1 original Link/Present mapping probe")
    if source.count(LINK_OLD)!=1:
        raise ValueError("original Host actual LinkSwapchain map insert source drift")
    if source.count("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN")!=1 or \
       source.count("S1_M105_GAME_HOST_PRESENT_OWNER path=DEVICE")!=1:
        raise ValueError("S1 owner sample path-count source drift")
    if source.count("captureOnOriginalReader<DeviceBridge>()")!=2:
        raise ValueError("original Host S1 reader identity source drift")
    source=source.replace(LINK_OLD,LINK_OLD+LINK_TRACE,1)
    old=('        if(m105PresentSample) {\n'
         '          Logger::info("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN')
    new=('        if(m105PresentSample) {\n'+SWAP_TRACE+
         '          Logger::info("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN')
    if source.count(old)!=1:
        raise ValueError("S1 original Host SwapChain owner log anchor drift")
    source=source.replace(old,new,1)
    a=source.index('Logger::info("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN')
    anchor='+" phase=BEFORE_PRESENT_ON_BACKEND"'
    z=source.find(anchor,a)
    if z<0:
        raise ValueError("original Host S1 SWAPCHAIN backend phase marker drift")
    z+=len(anchor)
    segment=source[a:z]
    if segment.count(anchor)!=1:
        raise ValueError("original Host S1 SWAPCHAIN backend phase marker duplicated")
    # The production original Host DEVICE branch comes BEFORE SWAPCHAIN.
    # Only modify this exact SWAPCHAIN Logger call through its own
    # phase terminator, never assume another independently ordered case.
    segment=segment.replace(anchor,SWAP_EXTRA+anchor,1)
    source=source[:a]+segment+source[z:]
    if source.count("S1_M105_GAME_HOST_SWAPCHAIN_LINK")!=1 or \
       source.count("map_entry_matches=")!=1 or \
       source.count("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN")!=1 or \
       source.count("S1_M105_GAME_HOST_PRESENT_OWNER path=DEVICE")!=1:
        raise ValueError("Link-to-real-present route stage not exact")
    return source

def main():
    prev=json.loads(PREV.read_text(encoding="utf-8"))
    if prev.get("schema")!="ldb.s1.m105.p0.real-original-host-present-owner-optin.v1" or \
       prev.get("runtime_default_enabled") is not False or \
       prev.get("actual_game_probe_compiled_or_executed") is not False or \
       prev.get("real_game_pixels_proven") is not False or \
       prev.get("backend_present_changed") is not False:
        raise RuntimeError("S1 original Host Owner source not opt-in/unchanged")
    before=HOST.read_bytes().replace(b"\r\n",b"\n")
    if sha(before)!=prev.get("source_sha_after"):
        raise RuntimeError("Host source changed after authenticated S1 Owner stage")
    after=patch(before.decode("utf-8")).encode("utf-8")
    HOST.write_bytes(after)
    OUT.write_text(json.dumps({
        "schema":"ldb.s1.m105.p0.original-host-linkswapchain-mapped-present.v1",
        "host_path":HOST.relative_to(ROOT).as_posix(),
        "original_s1_owner_source_sha256":sha(before),
        "original_host_swapchain_map_overlay_sha256":sha(after),
        "original_host_map_assignment_unchanged":True,
        "original_host_present_device9_unchanged":True,
        "original_host_present_swapchain9_unchanged":True,
        "new_backend_d3d9_getters":0,
        "extra_present_calls":0,
        "extra_com_refs":0,
        "raw_x86_handle_or_com_pointer_logged":False,
        "original_game_runtime_enabled_by_default":False,
        "real_game_moving_pixels_proven":False,
        "game_positive_reset_enabled":False,
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("S1_M105_REAL_ORIGINAL_HOST_LINK_MAP_SWAPCHAIN_PRESENT_ROUTE_STAGED_PASS"
          " true_original_link_map=1 true_present_site=1"
          " extra_present=0 new_com_getters=0 original_m_source_unchanged=1"
          " game_pixels=0")

if __name__=="__main__":
    main()

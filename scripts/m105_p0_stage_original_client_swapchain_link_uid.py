#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in original C53 Client32 implicit swapchain constructor Link UID witness.

Strictly after the S1 Host + M real production map stage. Do not alter
actual Link UID, x86 object handle, command serialization, original queues,
COM lifetime, Present or early CreateDevice/HostOwner ordering.
"""
import hashlib
import json
from pathlib import Path
import m105_p0_stage_actual_game_host_swap_link as host_stage

ROOT=host_stage.ROOT
CLIENT=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_swapchain.h"
HOST_MANIFEST=host_stage.OUT
OUT=ROOT/"work/m105-p0-original-client-swapchain-link-uid.json"
GUARD=("#if defined(REMIX_BRIDGE_CLIENT) && "
       "defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
       "LDB_M105_EXPERIMENTAL_QUEUE_HOOK && "
       "defined(LDB_M105_P0_OWNER_PRESENT_AUDIT) && "
       "LDB_M105_P0_OWNER_PRESENT_AUDIT")

def sha(raw):return hashlib.sha256(raw).hexdigest()
def once(source,old,new):
    count=source.count(old)
    if count!=1:
        raise ValueError(f"original Client implicit SwapChain Link changed count={count}: {old[:75]}")
    return source.replace(old,new,1)

def patch(original):
    source=original
    # Constructor runs BEFORE the actual 0xfffd HostOwner can be installed.
    # Client UID here belongs to the ORIGINAL generic DeviceBridge::Command;
    # the Host UID is independently owned by the original C53 FIFO reader.
    old='''    m_children.resize(m_presParam.BackBufferCount);
    {
      ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain, pDevice->getId());
      c.send_data(getId());
    }
    for (size_t childIdx = 0; childIdx < m_children.size(); ++childIdx) {'''
    new=('''    m_children.resize(m_presParam.BackBufferCount);
'''+GUARD+'''
    uint32_t m105OriginalLinkUid=UINT32_MAX;
#endif
    {
      ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain, pDevice->getId());
'''+GUARD+'''
      m105OriginalLinkUid=uint32_t(c.get_uid());
#endif
      c.send_data(getId());
    }
'''+GUARD+'''
    // This only attests SOURCE command scope completion, not Host delivery.
    // No flush, extra original UID, raw x86 swapchain handle or HWND log.
    bridge_util::Logger::info(
      "M105_GAME_CLIENT_SWAP_LINK_SOURCE uid="+
      std::to_string(m105OriginalLinkUid)+
      " source_scope_closed=1 host_delivered=0");
#endif
    for (size_t childIdx = 0; childIdx < m_children.size(); ++childIdx) {''')
    source=once(source,old,new)
    source=once(source,
        '#include "util_monitor.h"',
        '#include "util_monitor.h"\n'+GUARD+'\n'
        '#pragma message("M105_P0_ORIGINAL_CLIENT_SWAPCHAIN_LINK_UID_AUDIT_COMPILED")\n'
        '#endif')
    if (source.count("ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain, pDevice->getId());")!=1 or
        source.count("c.send_data(getId());")<1 or
        source.count("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=")!=1 or
        source.count("m105OriginalLinkUid=uint32_t(c.get_uid());")!=1 or
        source.count("std::to_string(m105OriginalLinkUid)")!=1 or
        source.count(GUARD)!=4):
        raise ValueError("cannot claim exact Client original source UID")
    return source

def main():
    host=json.loads(HOST_MANIFEST.read_text("utf-8"))
    if (host.get("schema")!="ldb.m105.p0.actual-original-host-swap-link-provenance.v1" or
        not host["actual_production_gpD3DSwapChains_assignment"] or
        not host["actual_production_host_swapchain_present_reader"] or
        not host["runtime_default_off"] or host["actual_game_session_executed"]):
        raise RuntimeError("Client Source Link must pair with exact prepared real Host map stage")
    original=CLIENT.read_bytes()
    if b"M105_GAME_CLIENT_SWAP_LINK_SOURCE" in original:
        raise RuntimeError("Client Link UID instrumentation applied twice")
    result=patch(original.decode("utf-8")).encode("utf-8")
    CLIENT.write_bytes(result)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":"ldb.m105.p0.original-client-implicit-link-uid-joined-v1",
      "actual_original_client_swapchain_constructor":True,
      "actual_original_generic_LinkSwapchain_UID_only":True,
      "link_before_getbackbuffer_required":True,
      "link_may_precede_0xfffd_owner":True,
      "original_link_command_body_unchanged":True,
      "original_queues_and_uid_unchanged":True,
      "link_source_scope_closed_does_not_claim_host_delivery":True,
      "real_host_gpD3DSwapChains_provenance_source_sha":host["host_source_sha_after"],
      "original_client_sha_before":sha(original),
      "original_client_sha_after":sha(result),
      "compile_flag_required":"LDB_M105_P0_OWNER_PRESENT_AUDIT",
      "runtime_default_off":True,
      "real_game_process_executed":False,
      "physical_game_pixels_proven":False,
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_P0_REAL_ORIGINAL_CLIENT32_IMPLICIT_SWAPCHAIN_LINK_UID_STAGED_PASS"
          " actual_constructor=1 original_fifo_uid=1 before_backbuffer=1"
          " no_extra_uid=1 game_pixels=0")

if __name__=="__main__":
    main()

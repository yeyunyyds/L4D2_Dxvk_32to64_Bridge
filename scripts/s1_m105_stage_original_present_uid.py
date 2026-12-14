#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 P0 opt-in, source-locked ORIGINAL Client32 Present UID -> Host64 UID.

Run ONLY after M #121's production Host map stage and M #123's genuine
Client32 implicit Link UID stage. All mutations are to disposable prepared
source under .deps; no wire format, queue, COM, Present or Reset modification.
"""
import hashlib
import json
from pathlib import Path
import m105_p0_stage_original_client_swapchain_link_uid as parent

ROOT=parent.ROOT
HOST=parent.host_stage.HOST
CLIENT=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_swapchain.cpp"
HOST_RECEIPT=parent.HOST_MANIFEST
CLIENT_RECEIPT=parent.OUT
OUT=ROOT/"work/s1-m105-p0-original-present-uid-overlay.json"
CLIENT_GUARD=parent.GUARD
HOST_GUARD=parent.host_stage.GUARD
SAMPLE="(s1PresentSourceCount==1 || s1PresentSourceCount==2 || s1PresentSourceCount==3 || s1PresentSourceCount==16 || s1PresentSourceCount==60 || s1PresentSourceCount==120 || s1PresentSourceCount==600)"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def once(src,old,new):
    if src.count(old)!=1:
        raise ValueError("original C53 Present source seam changed (count=%d): %s" %
                         (src.count(old),old[:100]))
    return src.replace(old,new,1)

def patch_client(src):
    if "S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE" in src:
        raise ValueError("duplicate S1 original Present UID stage")
    src=once(src,'#include "swapchain_map.h"',
                 '#include "swapchain_map.h"\n'+CLIENT_GUARD+
                 '\n#pragma message("S1_M105_P0_REAL_CLIENT32_PRESENT_UID_AUDIT_COMPILED")\n#endif')
    original='''  // Send present first
  {
    ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());
    c.send_data(sizeof(RECT), (void*) pSourceRect);
    c.send_data(sizeof(RECT), (void*) pDestRect);
    c.send_data((uint32_t) hDestWindowOverride);
    c.send_data(sizeof(RGNDATA), (void*) pDirtyRegion);
    c.send_data(dwFlags);
  }

  extern HRESULT syncOnPresent();'''
    replacement=('''  // Preserve the genuine original Present serializer and scope.
'''+CLIENT_GUARD+'''
  uint32_t s1OriginalPresentUid=0;
#endif
  {
    ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());
'''+CLIENT_GUARD+'''
    s1OriginalPresentUid=uint32_t(c.get_uid());
#endif
    c.send_data(sizeof(RECT), (void*) pSourceRect);
    c.send_data(sizeof(RECT), (void*) pDestRect);
    c.send_data((uint32_t) hDestWindowOverride);
    c.send_data(sizeof(RGNDATA), (void*) pDirtyRegion);
    c.send_data(dwFlags);
  }
'''+CLIENT_GUARD+'''
  // Scope closed: source command queued; never claim Host consumed it.
  static uint64_t s1PresentSourceCount=0;
  ++s1PresentSourceCount;
  if'''+SAMPLE+''' {
    Logger::info("S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count="+
      std::to_string(s1PresentSourceCount)+
      " original_uid="+std::to_string(s1OriginalPresentUid)+
      " source_scope_closed=1 host_delivered=0");
  }
#endif

  extern HRESULT syncOnPresent();''')
    src=once(src,original,replacement)
    if src.count("ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());")!=1 or src.count("c.send_data(dwFlags);")!=1:
        raise ValueError("modified original Client Present command count")
    if src.index("S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE")>=src.index("extern HRESULT syncOnPresent();"):
        raise ValueError("Client source UID log must precede original synchronous Present")
    return src

def patch_host(src):
    if "S1_M105_GAME_HOST_PRESENT_UID_" in src:
        raise ValueError("duplicate S1 Host Present UID stage")
    enter='Logger::info("M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count="+std::to_string(m105PresentNum));'
    ret='Logger::info("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" hr="+std::to_string(uint32_t(hresult)));'
    src=once(src,enter,'Logger::info("M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" original_uid="+std::to_string(uint32_t(currentUID)));')
    src=once(src,ret,'Logger::info("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" hr="+std::to_string(uint32_t(hresult))+" original_uid="+std::to_string(uint32_t(currentUID)));')
    # Both original Host log lines retain path+count and exact original UID.
    if src.count('M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=')!=1 or src.count('M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=')!=1 or src.count("original_uid=")!=2:
        raise ValueError("Host original SwapChain Present UID audit absent/duplicated")
    return src

def main():
    host_receipt=json.loads(HOST_RECEIPT.read_text("utf-8"))
    client_receipt=json.loads(CLIENT_RECEIPT.read_text("utf-8"))
    if (host_receipt.get("schema")!="ldb.m105.p0.actual-original-host-swap-link-provenance.v1" or
        client_receipt.get("schema")!="ldb.m105.p0.original-client-implicit-link-uid-joined-v1" or
        not host_receipt.get("runtime_default_off") or
        not client_receipt.get("runtime_default_off") or
        host_receipt.get("actual_game_session_executed") or
        client_receipt.get("real_game_process_executed") or
        not host_receipt.get("mapped_actual_host_swapchain_and_verified_owner_compared")):
        raise RuntimeError("require M #121 actual Host map and M #123 Client Link source receipts")
    original_host=HOST.read_bytes()
    original_client=CLIENT.read_bytes()
    if sha(original_host)!=host_receipt.get("host_source_sha_after"):
        raise RuntimeError("Host source changed since M real map receipt")
    linked_header=ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_swapchain.h"
    if sha(linked_header.read_bytes())!=client_receipt.get("original_client_sha_after"):
        raise RuntimeError("Client Link source changed since M receipt")
    after_client=patch_client(original_client.decode("utf-8")).encode("utf-8")
    after_host=patch_host(original_host.decode("utf-8")).encode("utf-8")
    # Fail completely BEFORE writing either side.
    CLIENT.write_bytes(after_client)
    HOST.write_bytes(after_host)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":"ldb.s1.m105.p0.original-client-host-present-uid-v1",
      "host_before_sha256":sha(original_host),
      "host_after_sha256":sha(after_host),
      "client_before_sha256":sha(original_client),
      "client_after_sha256":sha(after_client),
      "true_original_client_message_uid":True,
      "true_original_host_fifo_uid":True,
      "source_command_scope_closed_not_host_delivery":True,
      "host_original_production_swapchain_present":True,
      "same_path_count_uid_host_enter_and_return":True,
      "extra_ipc_commands":0,
      "extra_present_calls":0,
      "extra_com_operations":0,
      "runtime_default_off":True,
      "real_game_process_executed":False,
      "moving_display_pixels_proven":False,
      "game_reset_positive_enabled":False
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("S1_M105_ORIGINAL_CLIENT32_HOST64_PRESENT_UID_SOURCE_STAGED_PASS game=0 compositor=0 extra_commands=0")

if __name__=="__main__":
    main()

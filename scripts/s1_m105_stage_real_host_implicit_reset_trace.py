#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 optional source-locked REAL original Host64 implicit-reference Reset TRACE.

Stage only AFTER real M #121/#123 + S1 #126 original Present UID stage.
Patch disposable prepared C53 Host server/main.cpp and util ipc_full only.
This patch observes actual production Link/Destroy/Unlink and original 0xfffc
head, but NEVER authorizes a Reset, adds COM calls or changes FIFO.
"""
import hashlib
import json
from pathlib import Path
import s1_m105_stage_original_present_uid as original

ROOT=original.ROOT
HOST=original.HOST
PREV=original.OUT
SRC=ROOT/"experiments/ipc-3.0/direct-span"
DEST=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"
HEADER="s1_m105_real_host_implicit_reset_trace.h"
LEDGER="s1_m105_original_implicit_reset_lifetime.h"
OUT=ROOT/"work/s1-m105-p0-original-host-implicit-reset-events.json"
SCHEMA="ldb.s1.m105.p0.real-host-implicit-refs-reset-events.source-v1"
GUARD=("#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
       "LDB_M105_EXPERIMENTAL_QUEUE_HOOK && "
       "defined(LDB_S1_M105_P0_IMPLICIT_REF_TRACE) && "
       "LDB_S1_M105_P0_IMPLICIT_REF_TRACE")
ORIGINAL_RESET="        const bool m105ResetPositiveGateEnabled=false; // still fail closed"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def one(text,before,after):
    n=text.count(before)
    if n!=1:
        raise ValueError("REAL original Host lifecycle source anchor drift count=%d: %s" %
                         (n,before[:105]))
    return text.replace(before,after,1)

def edit_case(text,start,end,old,new):
    if text.count(start)!=1 or text.count(end)!=1:
        raise ValueError("REAL original Host case boundary missing or duplicate")
    a=text.index(start)
    b=text.index(end,a+len(start))
    if b<=a:raise ValueError("REAL original Host case order drift")
    return text[:a]+one(text[a:b],old,new)+text[b:]

def guarded(code):
    return GUARD+"\n"+code+"\n#endif"

def patch(src):
    if "S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES" in src or \
       "S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED" in src:
        raise ValueError("duplicate original Host implicit lifecycle instrumentation")
    src=one(src,
      '#pragma message("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")',
      '#pragma message("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")\n'
      +guarded('#include "ipc_full/'+HEADER+'"\n'
               '#pragma message("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")'))
    # These are genuine NVIDIA original production D3D9 Device9 Links.
    # The existing LDB gSwapchainReferences adopts a REAL returned COM ref
    # before the source mapping assignment. We DO NOT AddRef/Release.
    links=(
      ("      case IDirect3DDevice9Ex_LinkSwapchain:\n",
       "      case IDirect3DDevice9Ex_LinkBackBuffer:\n",
       "          gpD3DSwapChains[pClientSwapchain] = pSwapChain;",
       "onOriginalChainLinked", "pClientSwapchain"),
      ("      case IDirect3DDevice9Ex_LinkBackBuffer:\n",
       "      case IDirect3DDevice9Ex_LinkAutoDepthStencil:\n",
       "          gpD3DResources[pSurfaceHandle] = pBackbuffer;",
       "onOriginalBackbufferLinked", "pSurfaceHandle"),
      ("      case IDirect3DDevice9Ex_LinkAutoDepthStencil:\n",
       "      case IDirect3DDevice9Ex_QueryInterface:\n",
       "          gpD3DResources[pSurfaceHandle] = pDepthStencil;",
       "onOriginalDepthLinked", "pSurfaceHandle"),
    )
    for start,end,old,method,handle in links:
        label=({"onOriginalChainLinked":"chain",
                "onOriginalBackbufferLinked":"backbuffer",
                "onOriginalDepthLinked":"depth"})[method]
        read_only=("          (void)s1_m105_actual_implicit::originalReaderTrace()."
                   +method+"(uint32_t(pD3DDeviceHandle),uint32_t("+handle+"));\n"
                   "          if(s1_m105_actual_implicit::originalReaderTrace()."
                   "backendResetSuccessObservedOnly())Logger::info(\n"
                   '            "S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind='+
                   label+
                   ' backend_s_ok_seen=1 client_ack_proven=0 new_epoch_verified=0'+
                   ' reset_authorized=0 accepted_candidate="+\n'
                   "            std::to_string(uint32_t(s1_m105_actual_implicit::"
                   "originalReaderTrace().postBackendCandidateUnverified()))+\n"
                   '            " shadow_poison="+std::to_string(uint32_t('
                   's1_m105_actual_implicit::originalReaderTrace().'
                   'shadowCandidatePoisoned())));')
        src=edit_case(src,start,end,old,old+"\n"+guarded(read_only))
    # Actual LDB-host original Reset and ResetEx return *separate mandatory*
    # backend HRESULTs. A real D3D_OK is observable; it is NOT proof the
    # x86 Client validated/consumed the prior 72-byte original Reset ACK.
    # Record ONLY read-only shadow transition; never advance the ledger.
    for label,following,reset_mode in (
       ("      case IDirect3DDevice9Ex_Reset:\n",
        "      case IDirect3DDevice9Ex_ResetEx:\n",0),
       ("      case IDirect3DDevice9Ex_ResetEx:\n",
        "      case IDirect3DDevice9Ex_Present:\n",1),
    ):
        call=("        l4d2_color::observe(pD3DDeviceHandle, "
              "l4d2_color::State::Reset, "+str(reset_mode)+
              ", currentUID, hresult);")
        observation=call+"\n"+guarded(
          "        s1_m105_actual_implicit::originalReaderTrace()."
          "noteRealBackendResetResult(uint32_t(pD3DDeviceHandle),"
          "hresult==D3D_OK);\n"
          "        if(hresult==D3D_OK)Logger::info(\n"
          '          "S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api='+
          ("Reset" if reset_mode==0 else "ResetEx")+
          ' backend_s_ok=1 client_ack_proven=0 new_epoch_verified=0'
          ' reset_authorized=0");')
        src=edit_case(src,label,following,call,observation)

    # Real old Host S1 trace was previously sampled ONLY while the M105
    # HostOwner Endpoint was attached. A successful original game Reset
    # DETACHES that Endpoint; this read-only source hook still witnesses the
    # next two actual Host backend SwapChain Present calls from a genuine
    # new implicit Link in the same original FIFO. Client UID72 ACK and
    # compositor-pixel change remain UNPROVEN by this Host-only event.
    present_sample=(
       '        if(m105PresentSample)Logger::info('
       '"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="+'
       'std::to_string(m105PresentNum)+" hr="+'
       'std::to_string(uint32_t(hresult))+" original_uid="+'
       'std::to_string(uint32_t(currentUID)));'
       '\n#endif')
    post_present=guarded(
       '        auto& s1PostTrace=s1_m105_actual_implicit::originalReaderTrace();\n'
       '        // One original FIFO reader; BOTH matching receipts and total\n'
       '        // sampled attempts are bounded. Failed map identity cannot\n'
       '        // cause unbounded gpD3DSwapChains lookups.\n'
       '        if(s1PostTrace.beginPostBackendSwapchainPresentProbe()) {\n'
       '          const uint32_t s1PostChainHandle=uint32_t(rpcHeader.pHandle);\n'
       '          const auto s1PostActualMap=gpD3DSwapChains.find(s1PostChainHandle);\n'
       '          const bool s1PostMapMatch=s1PostActualMap!=gpD3DSwapChains.end() &&\n'
       '            s1PostActualMap->second==pSwapChain;\n'
       '          const uint32_t s1PostPresentSample=\n'
       '            s1PostTrace.noteRealPostBackendSwapchainPresent(\n'
       '              s1PostChainHandle,s1PostMapMatch);\n'
       '          if(s1PostPresentSample)Logger::info(\n'
       '            "S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count="+\n'
       '            std::to_string(s1PostPresentSample)+\n'
       '            " original_uid="+std::to_string(uint32_t(currentUID))+\n'
       '            " original_map_match=1 backend_s_ok="+\n'
       '            std::to_string(uint32_t(hresult==D3D_OK))+\n'
       '            " hr="+std::to_string(uint32_t(hresult))+\n'
       '            " client_ack_proven=0 new_epoch_verified=0 game_pixels=0");\n'
       '          if(s1PostTrace.postBackendSwapchainPresentProbeExhausted())\n'
       '            Logger::info(\n'
       '              "S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED"+\n'
       '              std::string(" attempts=")+\n'
       '              std::to_string(s1PostTrace.postBackendSwapchainPresentAttempts())+\n'
       '              " matched_samples="+\n'
       '              std::to_string(s1PostTrace.postBackendSwapchainPresentSamples())+\n'
       '              " client_ack_proven=0 new_epoch_verified=0 game_pixels=0");\n'
       '        }')
    src=edit_case(src,
      "      case IDirect3DSwapChain9_Present:\n",
      "      case IDirect3DSwapChain9_GetFrontBufferData:\n",
      present_sample,present_sample+"\n"+post_present)

    # In the REAL swapchain Destroy, the legacy patch releases owner-tagged
    # children then the single adopted COM chain ref, and erases map.
    # Record only an ACTUAL owned Release AND actual map erase.
    src=edit_case(src,
       "      case IDirect3DSwapChain9_Destroy:\n",
       "      case IDirect3DSwapChain9_Present:\n",
       "        gpD3DSwapChains.erase(pHandle);",
       "        gpD3DSwapChains.erase(pHandle);\n"+
       guarded("        s1_m105_actual_implicit::originalReaderTrace()."
               "onRealChainReleased(uint32_t(pHandle),ownedReference,"
               "gpD3DSwapChains.find(pHandle)==gpD3DSwapChains.end());"))
    # Preserve the native Release exactly once. Under source-only optional
    # tracing, capture its return and the map erase, then pass the result.
    surface_old=("        if (!gSwapchainReferences.release(pHandle)) { safeDestroy(pSurface, pHandle); }\n"
                 "        gpD3DResources.erase(pHandle);")
    surface_new=(GUARD+"\n"
       "        const bool s1OwnedSurfaceRefReleased=gSwapchainReferences.release(pHandle);\n"
       "        if (!s1OwnedSurfaceRefReleased) { safeDestroy(pSurface, pHandle); }\n"
       "#else\n"
       "        if (!gSwapchainReferences.release(pHandle)) { safeDestroy(pSurface, pHandle); }\n"
       "#endif\n"
       "        gpD3DResources.erase(pHandle);\n"
       +guarded("        s1_m105_actual_implicit::originalReaderTrace()."
         "onRealSurfaceReleased(uint32_t(pHandle),s1OwnedSurfaceRefReleased,"
         "gpD3DResources.find(pHandle)==gpD3DResources.end());"))
    src=edit_case(src,
      "      case IDirect3DSurface9_Destroy:\n",
      "      case IDirect3DSurface9_GetDevice:\n",surface_old,surface_new)
    unlink_old=("        gSwapchainReferences.release(pHandle);\n"
                "        gpD3DResources.erase(pHandle);")
    unlink_new=(GUARD+"\n"
       "        const bool s1OwnedSurfaceRefReleased=gSwapchainReferences.release(pHandle);\n"
       "#else\n"
       "        gSwapchainReferences.release(pHandle);\n"
       "#endif\n"
       "        gpD3DResources.erase(pHandle);\n"
       +guarded("        s1_m105_actual_implicit::originalReaderTrace()."
         "onRealSurfaceReleased(uint32_t(pHandle),s1OwnedSurfaceRefReleased,"
         "gpD3DResources.find(pHandle)==gpD3DResources.end());"))
    src=edit_case(src,
      "      case Bridge_UnlinkResource:\n",
      "      case Bridge_UnlinkVolumeResource:\n",unlink_old,unlink_new)
    # An observed physical 0xfffc head can be logged as a *read-only*
    # classification; not a new authorizing condition in M one-way canary.
    reset_log=(GUARD+"\n"
      "        const auto s1OldImplicitRefs=\n"
      "          s1_m105_actual_implicit::originalReaderTrace().inspect(m105ResetSource);\n"
      "        if(m105ResetFrame)Logger::info(\n"
      "          \"S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=\"+\n"
      "          std::to_string(uint32_t(s1OldImplicitRefs.state))+\n"
      "          \" links=\"+std::to_string(s1_m105_actual_implicit::originalReaderTrace().originalLinks())+\n"
      "          \" releases=\"+std::to_string(s1_m105_actual_implicit::originalReaderTrace().actualOwnedReleases())+\n"
      "          \" live_chain=\"+std::to_string(s1OldImplicitRefs.liveChain)+\n"
      "          \" live_backbuffer=\"+std::to_string(s1OldImplicitRefs.liveBackbuffer)+\n"
      "          \" live_depth=\"+std::to_string(s1OldImplicitRefs.liveDepth)+\n"
      "          \" original_link_seen=\"+std::to_string(uint32_t(s1OldImplicitRefs.sawOriginalLink))+\n"
      "          \" reset_authorized=0 game_pixels=0\");\n"
      "#endif\n")
    src=edit_case(src,
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n",
      "      case IDirect3D9Ex_CreateDeviceEx:\n",
      ORIGINAL_RESET,reset_log+ORIGINAL_RESET)
    markers=[
      'S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=',
      'S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED',
      'onOriginalChainLinked(uint32_t(pD3DDeviceHandle)',
      'S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api=Reset backend_s_ok=1',
      'S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api=ResetEx backend_s_ok=1',
      'onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle)',
      'onOriginalDepthLinked(uint32_t(pD3DDeviceHandle)',
      'onRealSurfaceReleased(uint32_t(pHandle)',
      'onRealChainReleased(uint32_t(pHandle)',
    ]
    for m in markers:
        if m.startswith("onRealSurfaceReleased"):
            if src.count(m)!=2:raise ValueError("original Host real surface Destroy AND Unlink hooks missing")
        elif src.count(m)!=1:
            raise ValueError("original Host ref event missing/duplicate "+m)
    if (src.count("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=")!=3 or
        src.count("client_ack_proven=0 new_epoch_verified=0")!=6):
        raise ValueError("new-epoch implicit shadow candidates missing or incorrectly certified")
    if (src.count("noteRealBackendResetResult(uint32_t(pD3DDeviceHandle),")!=2 or
        src.count("S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api=")!=2):
        raise ValueError("real original Reset/ResetEx backend-only telemetry missing")
    if (src.count("S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED")!=1 or
        src.count("beginPostBackendSwapchainPresentProbe()")!=1 or
        src.count("postBackendSwapchainPresentProbeExhausted()")!=1 or
        src.count("gpD3DSwapChains.find(s1PostChainHandle)")!=1):
        raise ValueError("bounded real Host Present probe limit/order drift")
    if (src.count("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=")!=1 or
        src.count("S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count=")!=1 or
        src.count("noteRealPostBackendSwapchainPresent(")!=1 or
        src.count("s1PostChainHandle,s1PostMapMatch)")!=1 or
        src.count("s1PostTrace.postBackendSwapchainPresentSamples()<2u")!=1 or
        src.count("gpD3DSwapChains.find(s1PostChainHandle)")!=1):
        raise ValueError("real original Host postReset Present receipt/map/COM source drift")
    if src.count(ORIGINAL_RESET)!=1:
        raise ValueError("M owned original Reset positive safety gate was modified")
    return src

def main():
    proof=json.loads(PREV.read_text("utf-8"))
    actual=HOST.read_bytes()
    if proof.get("schema")!="ldb.s1.m105.p0.original-client-host-present-uid-v1" or \
       sha(actual)!=proof.get("host_after_sha256") or \
       not proof.get("runtime_default_off") or \
       proof.get("real_game_process_executed") or \
       proof.get("game_reset_positive_enabled",False):
        raise RuntimeError("S1 trace requires EXACT genuine M+S1 prepared original Host source")
    for filename in (HEADER,LEDGER):
        if (DEST/filename).exists():
            raise RuntimeError("duplicate S1 implicit reference header")
    staged=patch(actual.decode("utf-8")).encode("utf-8")
    headers={}
    for filename in (LEDGER,HEADER):
        raw=(SRC/filename).read_bytes().replace(b"\r\n",b"\n")
        headers[filename]=raw
    # Fail closed BEFORE modifying real C53 prepared source.
    for filename,raw in headers.items():
        (DEST/filename).write_bytes(raw)
    HOST.write_bytes(staged)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "source_before_sha256":sha(actual),
      "source_after_sha256":sha(staged),
      "source_original_present_uid_receipt_sha256":sha(PREV.read_bytes()),
      "headers_sha256":{name:sha(raw) for name,raw in headers.items()},
      "original_real_host_link_sites":3,
      "original_real_host_owned_release_sites":3,
      "true_original_fifo_reset_read_only_sample":True,
      "no_new_com_getters_or_release":True,
      "no_new_ipc_or_present":True,
      "production_default_off":True,
      "actual_game_reset_positive_enabled":False,
      "actual_game_execution_performed":False,
      "physical_game_pixels_proven":False,
    },sort_keys=True,indent=2)+"\n")
    print("S1_M105_REAL_ORIGINAL_HOST_IMPLICIT_REF_RESET_SOURCE_STAGED_PASS "
      "source_locked=1 actual_host_link=3 actual_host_release=3 "
      "physical_reset_readonly=1 new_COM_calls=0 positive_Reset=0 game=0")

if __name__=="__main__":
    main()

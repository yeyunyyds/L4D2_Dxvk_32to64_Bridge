#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage actual Client32 game source Create/Destroy hooks, default OFF.
After prepared original M105 Host resource hooks. No game install or live
negotiation, no original M101/M100 wire modification and no second IPC queue.
"""
import hashlib
import json
import re
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT,UTIL,once
SRC=ROOT/"experiments/ipc-3.0/direct-span"
DEST=UTIL/"ipc_full"
HEADER=UTIL/"util_bridgecommand.h"
CPP=UTIL/"util_bridgecommand.cpp"
CLIENT=UTIL.parent/"client/d3d9_device.cpp"
PREV=ROOT/"work/m105-original-resource-callsites-overlay.json"
HOST_PREV=ROOT/"work/m105-host-original-head-v2-overlay.json"
OUT=ROOT/"work/m105-original-client-create-destroy-overlay.json"
LOCK={
 "m105_original_client_resource_callsites.h":"6386a76a4ae6780f6ff07a3503fb967600c39ac6",
 "m105_original_client_receipt_bridge_methods.inl":"8ae72309c7793e711d506b0d9d8496d6eb501d73",
 "m105_original_reset_source_barrier.h":"1668c60a21a09d925d2a482a80c51d08860447a1",
}
GUARD='#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK'
def sha(x):return hashlib.sha256(x).hexdigest()
def blob(x):return hashlib.sha1(b"blob "+str(len(x)).encode()+b"\0"+x).hexdigest()
def main():
 prev=json.loads(PREV.read_text("utf-8"))
 host=json.loads(HOST_PREV.read_text("utf-8"))
 if prev["real_game_endpoint_installed"] or not prev["runtime_default_off"] or \
    prev["real_original_host_vb_ib_tex_create_hook_count"]!=3:
  raise RuntimeError("M105 client stage requires authentic default-off Host code")
 anchor=HEADER.relative_to(ROOT).as_posix()
 old=HEADER.read_bytes()
 if sha(old)!=host["source_sha"][anchor]["after"]:
  raise RuntimeError("M105 original Client DeviceBridge source drift")
 code={}
 for k,pin in LOCK.items():
  data=(SRC/k).read_bytes().replace(b"\r\n",b"\n")
  if blob(data)!=pin:raise RuntimeError("Client source blob SHA drift "+k)
  code[k]=data.decode("utf-8")
 resetSource=DEST/"m105_original_reset_source_barrier.h"
 if resetSource.exists():raise RuntimeError("Reset writer barrier double import")
 resetSource.write_text(code[resetSource.name],encoding="utf-8",newline="\n")
 target=DEST/"m105_original_client_resource_callsites.h"
 if target.exists():raise RuntimeError("Client receipt header double import")
 target.write_text(code[target.name],encoding="utf-8",newline="\n")
 bridge=old.decode("utf-8")
 bridge=once(bridge,'#include "ipc_full/m101_d3d9_typed_mapper.h"',
    '#include "ipc_full/m101_d3d9_typed_mapper.h"\n'
    '#include "ipc_full/m105_original_lifecycle_reply_wire.h"\n'
    '#include "ipc_full/m105_original_reset_source_barrier.h"')
 bridge=once(bridge,"  static Result m105SubmitOriginalDirect(",
   code["m105_original_client_receipt_bridge_methods.inl"]+
   "\n  static Result m105SubmitOriginalDirect(")
 # The older source-only M105 Direct publisher also owns its own
 # original UID/UploadPool lease without using a normal Command ctor.
 # Intercept it AFTER the same original mutex acquisition and BEFORE any
 # pbCmdInProgress/UID/lease reservation. The authenticated typed mapper
 # already has its own corresponding source barrier check.
 directOriginal='''    if(!healthy() || !q || s_commandOwned ||
       s_pWriterChannel->pbCmdInProgress->exchange(true,std::memory_order_relaxed))
      return Result::Failure;'''
 directGuard='''    if(!healthy() || !q || s_commandOwned)return Result::Failure;
    if(!m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock())
      return Result::Failure;
    if(s_pWriterChannel->pbCmdInProgress->exchange(true,std::memory_order_relaxed))
      return Result::Failure;'''
 bridge=once(bridge,directOriginal,directGuard)
 HEADER.write_text(bridge,encoding="utf-8",newline="\n")
 # Enforce the same reset barrier at the ACTUAL ordinary DeviceBridge
 # Command constructor, after acquiring its real writer mutex but before
 # beginning the DataQueue batch or publishing a UID. On an illegal later
 # command, fail the entire Bridge closed; do not silently queue/drop work.
 oldCPP=CPP.read_bytes()
 origCPP=oldCPP.decode("utf-8")
 # C53's REAL Bridge::Command ctor differs from upstream: a timed
 # original m_mutex.lock(), m_locked/s_commandOwned and a pending FIFO flush
 # already occur before healthy()/begin(). Anchor to that actual post-lock
 # boundary, not upstream's removed #ifdef ... m_mutex.lock ... #endif.
 ctorStart=origCPP.index("DECL_COMMAND_FUNC(, Command,")
 ctorEnd=origCPP.index("DECL_COMMAND_FUNC(Result, finish)",ctorStart)
 ctor=origCPP[ctorStart:ctorEnd]
 if ("s_pWriterChannel->m_mutex.lock();" not in ctor or
     "m_locked = true;" not in ctor or
     "s_commandOwned = true;" not in ctor):
  raise RuntimeError("M105 Reset gate requires C53 original mutex-owned constructor")
 beforeBegin="  if (!healthy() || s_pWriterChannel->pbCmdInProgress->exchange(true, std::memory_order_relaxed)) {"
 guardedBegin=(GUARD+"\n"
   "  if(!m105AdmitOriginalCommandUnderWriterLock(command)) {\n"
   "    Logger::info(\"M105_GAME_CLIENT_RESET_WRITER_POST_SEAL_COMMAND_DENIED\");\n"
   "    abort(); // C53 marks failed; dtor aborts, releases original lock\n"
   "    return;  // neither begin(), original UID nor UploadPool reserved\n"
   "  }\n"
   "#endif\n"+beforeBegin)
 ctor=once(ctor,beforeBegin,guardedBegin)
 origCPP=origCPP[:ctorStart]+ctor+origCPP[ctorEnd:]
 # The original StateMessage class is a SECOND low-level FIFO writer:
 # it owns the exact same old DeviceBridge mutex yet never passes the
 # Command constructor or the Typed/Direct PSCS gates. The pending
 # original StatePacket must be closed BEFORE source-seal, and any
 # StateMessage created AFTER seal must be refused before its first
 # openStatePacketLocked()/DataQueue push.
 begin=re.search(r"DECL_STATE_MESSAGE_FUNC\(\s*,\s*StateMessage\s*,",
                 origCPP)
 end=(re.search(r"DECL_STATE_MESSAGE_FUNC\(\s*,\s*~StateMessage",
                origCPP[begin.start():]) if begin else None)
 if not begin or not end:
  raise RuntimeError("M105 source stop cannot locate original StateMessage ctor")
 stateStart=begin.start();stateEnd=stateStart+end.start()
 stateCtor=origCPP[stateStart:stateEnd]
 stateLock="  s_pWriterChannel->m_mutex.lock();"
 if stateCtor.count(stateLock)!=1:
  raise RuntimeError("M105 actual original StateMessage lock boundary drift")
 # Use only the real old mutex, not an independent atomic bool/lock.
 # Guard before StateMessage's openStatePacket/data->push (and the old
 # state batch header), otherwise a successful post-seal Set* could
 # silently send old-epoch bytes even though Command/Typed are blocked.
 stateGate=(stateLock+"\n"+GUARD+"\n"
   "  if constexpr (kIsDeviceBridge<BridgeId>) {\n"
   "    if(!m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock()) {\n"
   "      Logger::info(\"M105_GAME_CLIENT_RESET_STATE_POST_SEAL_DENIED\");\n"
   "      gbBridgeRunning=false; // stop all old Bridge publication\n"
   "      return; // no StatePacket/DataQueue written; dtor unlocks mutex\n"
   "    }\n"
   "  }\n"
   "#endif")
 if ("openStatePacketLocked(" not in stateCtor or
     stateCtor.find(stateLock)>=stateCtor.find("openStatePacketLocked(")):
  raise RuntimeError("M105 StateMessage already wrote a state packet before its mutex")
 stateCtor=once(stateCtor,stateLock,stateGate)
 origCPP=origCPP[:stateStart]+stateCtor+origCPP[stateEnd:]
 CPP.write_text(origCPP,encoding="utf-8",newline="\n")
 updates={anchor:{"before":sha(old),"after":sha(HEADER.read_bytes())},
  CPP.relative_to(ROOT).as_posix():{
    "before":sha(oldCPP),"after":sha(CPP.read_bytes())},
  resetSource.relative_to(ROOT).as_posix():{
    "before":None,"after":sha(resetSource.read_bytes())},
  target.relative_to(ROOT).as_posix():{"before":None,"after":sha(target.read_bytes())}}
 oldClient=CLIENT.read_bytes()
 s=oldClient.decode("utf-8")
 s=once(s,'#include "client_options.h"',
     '#include "client_options.h"\n'+GUARD+'\n'
     '#include "ipc_full/m105_original_client_resource_callsites.h"\n#endif')
 specs=(
 ("CreateTexture","pLssTexture","ppTexture","Texture2D"),
 ("CreateVertexBuffer","pLssVertexBuffer","ppVertexBuffer","VertexBuffer"),
 ("CreateIndexBuffer","pLssIndexBuffer","ppIndexBuffer","IndexBuffer"),
 )
 for function,obj,out,kind in specs:
  anchor=f"HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{function}("
  start=s.index(anchor)
  end=s.index("template<bool EnableSync>",start+len(anchor))
  section=s[start:end]
  # A poisoned/Reset MUP1 device must not mint an ordinary Native Create
  # without the 32-byte original lifecycle witness. This is scoped to
  # the actual owning device, not a global no-legacy switch.
  m105Begin=section.index(") {\n")+len(") {\n")
  section=(section[:m105Begin]+GUARD+"\n"
      "  if(ldb_m105_client_lifecycle::mustStopOriginalDevice(uint64_t(getId())))\n"
      "    return D3DERR_DEVICELOST; // no cross-epoch legacy Create\n"
      "#endif\n"+section[m105Begin:])
  section=once(section,"  UID currentUID = 0;",
    "  UID currentUID = 0;\n"+GUARD+
    "\n  uint32_t m105OriginalSourceId=0;\n"
    "  uint64_t m105OriginalOrdinal=0;\n#endif")
  section=once(section,f"    (*{out}) = "+(f"(IDirect3DIndexBuffer9*) {obj};" if kind=="IndexBuffer" else f"{obj};"),
    f"    (*{out}) = "+(f"(IDirect3DIndexBuffer9*) {obj};" if kind=="IndexBuffer" else f"{obj};")+
    "\n"+GUARD+f"\n    m105OriginalSourceId=uint32_t({obj}->getId());\n#endif")
  section=once(section,"      currentUID = c.get_uid();",
     "      currentUID = c.get_uid();\n"+GUARD+
     "\n      m105OriginalOrdinal=uint64_t(c.get_counter());\n#endif")
  # Only the armed M105 stream serializes 32 bytes of ORIGINAL
  # Command UID/ordinal evidence after the existing CREATE arguments.
  # The regular unarmed LDB Create remains byte-for-byte identical.
  if function=="CreateTexture":
   send='      request.send2D(c);'
  elif function=="CreateVertexBuffer":
   send='      c.send_many(Length, Usage, FVF, Pool, (uint32_t) pLssVertexBuffer->getId());'
  else:
   send='      c.send_many(Length, Usage, Format, Pool, (uint32_t) pLssIndexBuffer->getId());'
  hint=(GUARD+'\n'
     '      if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId()))) {\n'
     '        ldb_m105_control::Hint m105Hint{};\n'
     '        (void)ldb_m105_client_lifecycle::makeOriginalControlHint(\n'
     f'            m105OriginalSourceId,ldb_m100::Kind::{kind},\n'
     '            ldb_m105_control::Event::Create,\n'
     '            currentUID,m105OriginalOrdinal,&m105Hint);\n'
     '        c.send_data(uint32_t(sizeof(m105Hint)),&m105Hint);\n'
     '      }\n'
     '#endif\n')
  section=once(section,send,send+'\n'+hint)
  # LDB's pinned upstream patch intentionally replaces CreateTexture's
  # generic optional response with a specialized cleanup/logging lambda.
  # Preserve that function's serverResponded + completeCreation path.
  if function=="CreateTexture":
   anchor='    if (!DeviceBridge::healthy()) { return D3DERR_DEVICELOST; }'
   # Do not return from the outer CreateTexture function: LDB's real
   # texture lifecycle must still pass through l4d2_texture::completeCreation
   # for failed HRESULT, host timeout, wrapper Release and cancel.
   # Inject inside the ORIGINAL hresult lambda, ahead of the old optional
   # response condition. This preserves that existing cleanup/telemetry.
   section=once(section,anchor,
     GUARD+'\n'
     '    if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId())))\n'
     '      return ldb_m105_client_lifecycle::originalCreateResponse<DeviceBridge>(\n'
     '          m105OriginalSourceId,ldb_m100::Kind::Texture2D,\n'
     '          currentUID,m105OriginalOrdinal,&serverResponded);\n'
     '#endif\n'+anchor)
   if section.index('originalCreateResponse<DeviceBridge>')>section.index('l4d2_texture::completeCreation('):
    raise RuntimeError('M105 CreateTexture response bypassed original wrapper cleanup')
  else:
   optional=(f'    WAIT_FOR_OPTIONAL_CREATE_FUNCTION_SERVER_RESPONSE("{function}()",'
             ' D3DERR_INVALIDCALL, currentUID);')
   section=once(section,optional,
      GUARD+'\n'
      '    if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId())))\n'
      '      return ldb_m105_client_lifecycle::originalCreateResponse<DeviceBridge>(\n'
      f'          m105OriginalSourceId,ldb_m100::Kind::{kind},currentUID,m105OriginalOrdinal);\n'
      '#endif\n'+optional)
  s=s[:start]+section+s[end:]
 # Positive-path smoke: real original DrawIndexedPrimitive D3D9 callsite
 # tries one known-count MUP1 typed record ONLY after authenticated source
 # lifecycle runtime was armed by M's verified device/session handshake.
 # A failed M100 submission can fallback to original Native ONLY if
 # original DeviceBridge is still healthy (no postpublication replay).
 draw="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::DrawIndexedPrimitive("
 start=s.index(draw);end=s.index("template<bool EnableSync>",start+len(draw))
 section=s[start:end]
 original="  UID currentUID = 0;"
 fast=(original+"\n"+GUARD+"\n"
   "  const auto m105Draw=ldb_m105_client_lifecycle::originalIndexedDraw<DeviceBridge>(\n"
   "      uint64_t(getId()),uint32_t(Type),int32_t(BaseVertexIndex),\n"
   "      uint32_t(MinVertexIndex),uint32_t(NumVertices),\n"
   "      uint32_t(startIndex),uint32_t(primCount),\n"
   "      GlobalOptions::getSendAllServerResponses());\n"
   "  if(ldb_m105_client_lifecycle::armedForDevice(uint64_t(getId()))) {\n"
   "    static std::atomic<uint32_t> m105RouteBits{0};\n"
   "    const uint32_t m105RouteBit=m105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::LegacyBeforePublish?1u:\n"
   "        m105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::OriginalTypedPublished?2u:4u;\n"
   "    if(!(m105RouteBits.fetch_or(m105RouteBit,std::memory_order_relaxed)&m105RouteBit))\n"
   "      Logger::info(\"M105_GAME_CLIENT_DRAW_ROUTE=\"+\n"
   "          std::to_string(uint32_t(m105Draw))+\" mode=\"+\n"
   "          std::to_string(ldb_m105_client_lifecycle::runtime().drawMode.load(std::memory_order_acquire))+\n"
   "          \" replies=\"+std::to_string(uint32_t(GlobalOptions::getSendAllServerResponses())));\n"
   "  }\n"
   "  if(m105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::OriginalTypedPublished)\n"
   "    return D3D_OK;\n"
   "  if(m105Draw==ldb_m105_client_lifecycle::IndexedDrawRoute::StopNoReplay)\n"
   "    return D3DERR_DEVICELOST;\n"
   "#endif")
 section=once(section,original,fast)
 s=s[:start]+section+s[end:]
 # Game Client Present instrumentation: one log on entry and completion
 # at each milestone, sampled per template/device. No per-frame strings.
 # Distinguishes a truly frozen Present from an active Client loop whose
 # Host may stop presenting an updated backbuffer.
 presentAnchor="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::Present("
 presentStart=s.index(presentAnchor)
 presentEnd=s.index("template<bool EnableSync>",presentStart+len(presentAnchor))
 presentSection=s[presentStart:presentEnd]
 presentCall="  return m_pSwapchain->Present(pSourceRect, pDestRect, hDestWindowOverride, pDirtyRegion, 0);"
 presentPatch=(GUARD+"\n"
   "  static uint64_t m105ClientPresentCount=0;\n"
   "  const bool m105GameActive=ldb_m105_client_lifecycle::wasOriginalGameDevice(uint64_t(getId()));\n"
   "  const uint64_t m105PresentIndex=m105GameActive?++m105ClientPresentCount:0;\n"
   "  const bool m105Sample=m105PresentIndex==1 || m105PresentIndex==120 || m105PresentIndex==600;\n"
   "  if(m105Sample)Logger::info(\"M105_GAME_CLIENT_PRESENT_ENTER count=\"+std::to_string(m105PresentIndex));\n"
   "  const auto m105PresentResult=m_pSwapchain->Present(pSourceRect, pDestRect, hDestWindowOverride, pDirtyRegion, 0);\n"
   "  if(m105Sample)Logger::info(\"M105_GAME_CLIENT_PRESENT_RETURN count=\"+std::to_string(m105PresentIndex)+\" hr=\"+std::to_string(uint32_t(m105PresentResult)));\n"
   "  return m105PresentResult;\n"
   "#else\n"+presentCall+"\n#endif")
 presentSection=once(presentSection,presentCall,presentPatch)
 s=s[:presentStart]+presentSection+s[presentEnd:]
 # Instrument the actual original SwapChain Present, including direct
 # swapchain calls that never traverse the D3D9 Device::Present wrapper.
 # This is after the same original FIFO c.finish(), and before syncOnPresent;
 # it does NOT force Present, change the writer, or add IPC.
 swapPath=UTIL.parent/"client/d3d9_swapchain.cpp"
 oldSwap=swapPath.read_bytes()
 swap=oldSwap.decode("utf-8")
 swap=once(swap,'#include "pch.h"',
    '#include "pch.h"\n'+GUARD+'\n'
    '#include "ipc_full/m105_original_client_resource_callsites.h"\n'
    '#endif')
 swapEntry=GUARD+'''
  // One shared counter for genuine original SwapChain Present calls only.
  // Log the first three calls and sparse early/late milestones. Direct
  // SwapChain users are covered without depending on Device9::Present.
  static std::atomic<uint64_t> m105OriginalSwapPresentCount{0};
  const bool m105OriginalSwapActive=m_pDevice &&
      ldb_m105_client_lifecycle::wasOriginalGameDevice(uint64_t(m_pDevice->getId()));
  const uint64_t m105OriginalSwapPresentIndex=m105OriginalSwapActive?
      1+m105OriginalSwapPresentCount.fetch_add(1,std::memory_order_relaxed):0;
  const bool m105OriginalSwapSample=m105OriginalSwapPresentIndex==1 ||
      m105OriginalSwapPresentIndex==2 || m105OriginalSwapPresentIndex==3 ||
      m105OriginalSwapPresentIndex==16 || m105OriginalSwapPresentIndex==60 ||
      m105OriginalSwapPresentIndex==120 || m105OriginalSwapPresentIndex==600;
  if(m105OriginalSwapSample)
    Logger::info("M105_GAME_CLIENT_SWAP_PRESENT_ENTER count="+
                 std::to_string(m105OriginalSwapPresentIndex));
#endif
'''
 swap=once(swap,'  // Send present first',swapEntry+'  // Send present first')
 swapSent=GUARD+'''
  // The ordinary original ClientMessage has been completed and enqueued.
  // This does not assert it was processed by the x64 Host.
  if(m105OriginalSwapSample)
    Logger::info("M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count="+
                 std::to_string(m105OriginalSwapPresentIndex));
#endif
'''
 swap=once(swap,'  extern HRESULT syncOnPresent();',
           swapSent+'  extern HRESULT syncOnPresent();')
 oldSync='''  if (syncResult == ERROR_SEM_TIMEOUT) {
    return ERROR_SEM_TIMEOUT;
  }'''
 newSync='''  if (syncResult == ERROR_SEM_TIMEOUT) {
'''+GUARD+'''
    if(m105OriginalSwapSample)
      Logger::info("M105_GAME_CLIENT_SWAP_PRESENT_SYNC_TIMEOUT count="+
                   std::to_string(m105OriginalSwapPresentIndex));
#endif
    return ERROR_SEM_TIMEOUT;
  }'''
 swap=once(swap,oldSync,newSync)
 oldReturn='  return DeviceBridge::healthy() ? D3D_OK : D3DERR_DEVICELOST;'
 newReturn=GUARD+'''
  const HRESULT m105OriginalSwapResult=
      DeviceBridge::healthy()?D3D_OK:D3DERR_DEVICELOST;
  if(m105OriginalSwapSample)
    Logger::info("M105_GAME_CLIENT_SWAP_PRESENT_RETURN count="+
                 std::to_string(m105OriginalSwapPresentIndex)+
                 " hr="+std::to_string(uint32_t(m105OriginalSwapResult)));
  return m105OriginalSwapResult;
#else
'''+oldReturn+'''
#endif'''
 swap=once(swap,oldReturn,newReturn)
 swapPath.write_text(swap,encoding="utf-8",newline="\n")
 updates[swapPath.relative_to(ROOT).as_posix()]={
   "before":sha(oldSwap),"after":sha(swapPath.read_bytes())}
 for function in ("Reset","ResetEx"):
  anchor=f"HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{function}("
  start=s.index(anchor);br=s.index("{\n",start)+2
  s=s[:br]+(GUARD+
    '\n  if(ldb_m105_client_lifecycle::originalResetMustStop(uint64_t(getId()))) {\n'
    f'    Logger::info("M105_GAME_CLIENT_RESET_BLOCKED method={function} draw_mode="+\n'
    '                 std::to_string(ldb_m105_client_lifecycle::runtime().drawMode.load(\n'
    '                     std::memory_order_acquire)));\n'
    '    return D3DERR_DEVICELOST; // M105 epoch migration not yet bound\n'
    '  }\n#endif\n')+s[br:]
 CLIENT.write_text(s,encoding="utf-8",newline="\n")
 updates[CLIENT.relative_to(ROOT).as_posix()]={
    "before":sha(oldClient),"after":sha(CLIENT.read_bytes())}
 for filename,klass,kind in (
   ("d3d9_vertexbuffer.cpp","IDirect3DVertexBuffer9","VertexBuffer"),
   ("d3d9_indexbuffer.cpp","IDirect3DIndexBuffer9","IndexBuffer"),
   ("d3d9_texture.cpp","IDirect3DTexture9","Texture2D"),
 ):
  path=UTIL.parent/"client"/filename
  old=path.read_bytes()
  s=old.decode("utf-8")
  s=once(s,'#include "pch.h"',
     '#include "pch.h"\n'+GUARD+'\n'
     '#include "ipc_full/m105_original_client_resource_callsites.h"\n#endif')
  command=f"Commands::{klass}_Destroy"
  oldCall=f"  ClientMessage {{ {command}, getId() }};"
  replacement=(GUARD+'\n'
    '  ldb_m100::ResourceToken m105Token{};\n'
    '  const int m105Fence=ldb_m105_client_lifecycle::originalBeginRetire<DeviceBridge>(\n'
    f'      uint32_t(getId()),ldb_m100::Kind::{kind},&m105Token,\n'
    '      uint64_t(m_pDevice->getId()));\n'
    '  if(m105Fence<0)return; // failed, never publish an unsafe Destroy\n'
    '  UID m105Uid=0;\n'
    '  uint64_t m105Ordinal=0;\n'
    '  {\n'
    f'    ClientMessage c{{ {command}, getId() }};\n'
    '    m105Uid=c.get_uid();m105Ordinal=uint64_t(c.get_counter());\n'
    '    if(m105Fence>0) {\n'
    '      ldb_m105_control::Hint m105Hint{};\n'
    '      (void)ldb_m105_client_lifecycle::makeOriginalControlHint(\n'
    f'          uint32_t(getId()),ldb_m100::Kind::{kind},\n'
    '          ldb_m105_control::Event::Retire,m105Uid,m105Ordinal,&m105Hint);\n'
    '      c.send_data(uint32_t(sizeof(m105Hint)),&m105Hint);\n'
    '    }\n'
    '  }\n'
    '  if(m105Fence>0 && !ldb_m105_client_lifecycle::originalRetireResponse<DeviceBridge>(\n'
    '        uint32_t(getId()),m105Uid,m105Ordinal,m105Token))return;\n'
    '#else\n'+oldCall+'\n#endif')
  s=once(s,oldCall,replacement)
  path.write_text(s,encoding="utf-8",newline="\n")
  updates[path.relative_to(ROOT).as_posix()]={
     "before":sha(old),"after":sha(path.read_bytes())}
 OUT.write_text(json.dumps({
   "schema":"ldb.ipc3.m105.actual-original-client-lifecycle-defaultoff.v1",
   "original_client_source_create_hooks":3,
   "original_client_create_scoped_to_exact_device":True,
   "original_client_destroy_hint_only_for_receipted_resources":True,
   "original_client_reset_does_not_block_other_devices":True,
   "original_texture_failure_cleanup_preserved":True,
   "original_client_source_retire_hooks":3,
   "original_client_reset_epoch_barriers":2,
   "original_draw_indexed_mup1_smoke_callsite":1,
   "original_draw_indexed_mup1_runtime_autostart":False,
   "original_create_ordinal_hint_senders":3,
   "original_retire_ordinal_hint_senders":3,
   "same_original_Command_sizeprefixed_hint":True,
   "original_uid_ordinal_captured_from_original_Command":True,
   "reply_client_waits_on_original_Bridge_Response":True,
   "reply_client_reads_original_HRESULT_plus_wire64":True,
   "same_original_writer_lock_for_source_cache":True,
   "original_full_game_handshake_installed":False,
   "original_host_reply_delivery_installed":False,
   "runtime_default_off":True,
   "source_sha":updates,
   "client_code_blobs":LOCK,
 },indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print("M105_ACTUAL_CLIENT_VBIB_TEX_CREATE_RETIRE_RESET_SOURCE_STAGED_PASS"
       " create=3 retire=3 reset=2 real_uid=1 default_off=1")
if __name__=="__main__":main()

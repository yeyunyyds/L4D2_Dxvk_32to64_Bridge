#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage EXACT real original Client/Host CreateDevice offer on one old FIFO.
Only caller-supplied opt-in permits client to send command 0xfffd.
Without an explicitly validated M policy, default source is legacy forever.
No second queue, no automatic positive game activation or M100 ABI change.
Run AFTER all M105 Client/Host lifecycle and true S3 Registry staging.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL, once
SRC=ROOT/"experiments/ipc-3.0/direct-span"
DEST=UTIL/"ipc_full"
CLIENT=UTIL.parent/"client/d3d9_device_base.cpp"
CLIENT_DEVICE=UTIL.parent/"client/d3d9_device.cpp"
HOST=UTIL.parent/"server/main.cpp"
S3=ROOT/"work/m105-original-s3-verified-host-overlay.json"
PREV=ROOT/"work/m105-original-client-create-destroy-overlay.json"
OUT=ROOT/"work/m105-original-create-device-activation-overlay.json"
GUARD_CLIENT="#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK"
GUARD_HOST="#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK"
LOCK={
  "m105_original_create_device_protocol.h":"a649a587759885d59c723a3339c7b7eb07630896",
  "m105_original_create_device_client.h":"51c08569c4288dc832bfcf830c61ff179c773a75",
  "m105_original_create_device_host.h":"66ebc030f48f375610c2d2e33a403c40b9174b40",
  "m102_m105_original_host_loan_fence.h":"176374f3d28c1cbffde36ea4b5d091d632b43cf0",
  "m105_original_reset_drain_protocol.h":"c9e3a1cccd7e9bd19caff94a7bca770f28de6a8c",
}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def main():
  a=json.loads(PREV.read_text("utf-8"))
  b=json.loads(S3.read_text("utf-8"))
  hostKey=HOST.relative_to(ROOT).as_posix()
  clientKey=CLIENT.relative_to(ROOT).as_posix()
  hostBefore=HOST.read_bytes();clientBefore=CLIENT.read_bytes()
  if sha(hostBefore)!=b["source_sha"][hostKey]["after"]:
    raise RuntimeError("real original Host CreateDevice source drift after S3")
  if b["original_game_session_autoactivated"] or not b["runtime_default_off"]:
    raise RuntimeError("refuse Hello wire on an automatically armed game Host")
  if a["original_full_game_handshake_installed"] or not a["runtime_default_off"]:
    raise RuntimeError("refuse Hello wire on an already armed source Client")
  updates={}
  for name,expected in LOCK.items():
    data=(SRC/name).read_bytes().replace(b"\r\n",b"\n")
    if blob(data)!=expected:raise RuntimeError("original CreateDevice protocol source lock "+name)
    target=DEST/name
    if target.exists():raise RuntimeError("duplicate original CreateDevice source header")
    target.write_bytes(data)
    updates[target.relative_to(ROOT).as_posix()]={"before":None,"after":sha(data)}
  host=hostBefore.decode("utf-8")
  # The earlier original Host V2 dispatcher is the only genuine owned
  # 0xfffe FIFO read path. Replace its unguarded Endpoint lookup with
  # the SAME persistent CreateDevice/S3 Owner's LoanFence Ticket wrapper.
  # No second queue/read, no imagined GPU completion or forged Pool credit.
  host=once(host,
      "if(!ldb_m105_host_runtime::consumeOriginalHead<DeviceBridge>())",
      "if(!ldb_m105_create_device::originalGameOwner<DeviceBridge>()"
      ".consumeOriginalHeadWithLoanFence())")
  host=once(host,'#include "ipc_full/m105_original_s3_device_binding.h"',
      '#include "ipc_full/m105_original_s3_device_binding.h"\n'
      +GUARD_HOST+'\n'
      '#include "ipc_full/m105_original_create_device_host.h"\n'
      '#endif')
  # 0xfffd is intentionally an experimental ORIGINAL DeviceBridge command
  # immediately preceding existing original CreateDevice switch cases.
  # It can never be emitted without explicit source opt-in; an old non-M105
  # Host will reject it with a source-fatal timeout, not silently fastpath.
  anchor="      case IDirect3D9Ex_CreateDeviceEx:\n"
  # Stage the genuine existing FIFO 0xfffc Reset command with a strict
  # REFUSE-ONLY proof gate. Do NOT pass invented source-stop/loan-drain
  # booleans: S2 must first wire genuine original Writer and Host credits.
  # This proves the Host parser shares the SAME Owner as 0xfffd Create, but
  # does not claim game Reset works. Fail closed as S_FALSE.
  drainCase=(
    "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    "      {\n"
    "        const uint32_t m105ResetSource=rpcHeader.pHandle;\n"
    "        void* m105ResetBytes=nullptr;\n"
    "        const auto m105ResetSize=DeviceBridge::get_data(&m105ResetBytes);\n"
    "        ldb_m105_reset::OriginalDrainOffer m105ResetOffer{};\n"
    "        const bool m105ResetFrame=m105ResetBytes && m105ResetSize==sizeof(m105ResetOffer);\n"
    "        if(m105ResetFrame)std::memcpy(&m105ResetOffer,m105ResetBytes,sizeof(m105ResetOffer));\n"
    "        auto& m105Owner=ldb_m105_create_device::originalGameOwner<DeviceBridge>();\n"
    "        ldb_m105_reset::OriginalDrainAccept m105ResetAck{};\n"
    "        // Original Host owns the real FIFO Reset head; inspect its real\n"
    "        // shared UploadPool states. This is a snapshot, NOT source stop.\n"
    "        const auto& m105ActualReader=DeviceBridge::getReaderChannel();\n"
    "        // Same real original reader: check Producer STOP before and\n"
    "        // after scanning its actual PSCS pool, pins and FIFO frontier.\n"
    "        // Neither read alone is permission for S3 epoch mutation.\n"
    "        const bool m105StopObserved=m105ResetFrame &&\n"
    "          m105ActualReader.commands &&\n"
    "          m105ActualReader.commands->m105HostSeesOriginalResetStop(\n"
    "            uint32_t(currentUID),m105ResetSource,\n"
    "            m105ResetOffer.originalCommandOrdinal,\n"
    "            m105ResetOffer.oldSessionNonce,m105ResetOffer.oldEpoch,\n"
    "            m105ResetOffer.sourceChallenge);\n"
    "        const bool m105LoansReturned=m105StopObserved &&\n"
    "          m105ActualReader.commands &&\n"
    "          m105ActualReader.commands->m105OriginalResetStopAndLoansStable(\n"
    "            uint32_t(currentUID),m105ResetSource,\n"
    "            m105ResetOffer.originalCommandOrdinal,\n"
    "            m105ResetOffer.oldSessionNonce,m105ResetOffer.oldEpoch,\n"
    "            m105ResetOffer.sourceChallenge);\n"
    "        // READ-ONLY physical FIFO + Host loan + actual S3 preflight.\\n"
    "        // Not a Reset ACK, not physical display motion.\\n"
    "        const auto m105Preflight=m105Owner.inspectOriginalResetDrain(\\n"
    "          m105ResetOffer,uint32_t(currentUID),m105ResetSource,\\n"
    "          m105StopObserved,m105StopObserved,m105LoansReturned);\\n"
    "        using M105ResetGate=ldb_m105_create_device::OriginalHostCreateDeviceOwner<DeviceBridge>::ResetDrainPreflight;\\n"
    "        const bool m105ResetPositiveGateEnabled=false; // still fail closed\\n"
    "        const bool m105ResetAccepted=m105ResetFrame &&\\n"
    "          m105ResetPositiveGateEnabled &&\\n"
    "          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer &&\\n"
    "          m105Owner.receiveOriginalResetDrain(m105ResetOffer,\n"
    "              uint32_t(currentUID),m105ResetSource,m105StopObserved,\n"
    "              m105ResetPositiveGateEnabled && m105StopObserved,\n"
    "              m105LoansReturned,m105ResetAck);\n"
    "        {\n"
    "          ServerMessage reply(Commands::Bridge_Response,currentUID);\n"
    "          reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE));\n"
    "          if(m105ResetAccepted)reply.send_data(uint32_t(sizeof(m105ResetAck)),&m105ResetAck);\n"
    "        }\n"
    "        if(!m105ResetAccepted)Logger::info(\"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN loans_returned=\"+std::to_string(uint32_t(m105LoansReturned))+\" stop_observed=\"+std::to_string(uint32_t(m105StopObserved))+\" preflight=\"+std::to_string(uint32_t(m105Preflight)));\n"
    "        break;\n"
    "      }\n"
  )
  injected=(GUARD_HOST+"\n"
    "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    "      {\n"
    "        const uint32_t m105OldX86Device=rpcHeader.pHandle;\n"
    "        void* m105Raw=nullptr;\n"
    "        const auto m105Size=DeviceBridge::get_data(&m105Raw);\n"
    "        ldb_m105_create_device::OriginalOffer m105Offer{};\n"
    "        const bool m105Frame=m105Raw && m105Size==sizeof(m105Offer);\n"
    "        if(m105Frame)std::memcpy(&m105Offer,m105Raw,sizeof(m105Offer));\n"
    "        auto& m105Owner=ldb_m105_create_device::originalGameOwner<DeviceBridge>();\n"
    "        auto m105Dev=gpD3DDevices.find(m105OldX86Device);\n"
    "        ldb_m105_create_device::OriginalAccept m105Accept{};\n"
    "        const bool m105Accepted=m105Frame &&\n"
    "          m105Dev!=gpD3DDevices.end() && m105Dev->second &&\n"
    "          m105Owner.receiveOriginalOffer(\n"
    "             m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
    "             m105Dev->second,m105Accept);\n"
    "        {\n"
    "          ServerMessage response(Commands::Bridge_Response,currentUID);\n"
    "          response.send_data(HRESULT(m105Accepted?S_OK:S_FALSE));\n"
    "          if(m105Accepted)response.send_data(uint32_t(sizeof(m105Accept)),&m105Accept);\n"
    "        }\n"
    "        if(m105Accepted)Logger::info(\"M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\");\n"
    "        else Logger::info(\"M105_GAME_HOST_ORIGINAL_SESSION_DECLINED\");\n"
    "        break;\n"
    "      }\n"
    +drainCase+
    "#endif\n"+anchor)
  host=once(host,anchor,injected)
  # Host Present early milestones 1/2/3/16/60 and later 120/600,
  # independent per original DEVICE/SWAPCHAIN path, not per-frame logging.
  # This is needed because accepting a MUP1 block does NOT prove a Present.
  for presentMethod,presentPath in (
       ("pSwapChain->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion, dwFlags)", "SWAPCHAIN"),
       ("pD3DDevice->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion)", "DEVICE")):
    # Original LDB wraps real backend Present in l4d2_api_wait::backend.
    # Preserve that wrapper and its scheduling/fail-closed behavior exactly.
    presentLine="        const auto hresult = l4d2_api_wait::backend([&]() { return "+presentMethod+"; });"
    prefix=(GUARD_HOST+"\n"
       "        static uint64_t m105PresentCount=0;\n"
       "        const bool m105PresentEnabled=ldb_m105_host_runtime::active().load(std::memory_order_acquire)!=nullptr;\n"
       "        const uint64_t m105PresentNum=m105PresentEnabled?++m105PresentCount:0;\n"
       "        const bool m105PresentSample=m105PresentNum==1 || m105PresentNum==2 || m105PresentNum==3 || m105PresentNum==16 || m105PresentNum==60 || m105PresentNum==120 || m105PresentNum==600;\n"
       "        if(m105PresentSample)Logger::info(\"M105_GAME_HOST_PRESENT_ENTER path="+presentPath+" count=\"+std::to_string(m105PresentNum));\n"
       "#endif\n")
    suffix=(GUARD_HOST+"\n"
       "        if(m105PresentSample)Logger::info(\"M105_GAME_HOST_PRESENT_RETURN path="+presentPath+" count=\"+std::to_string(m105PresentNum)+\" hr=\"+std::to_string(uint32_t(hresult)));\n"
       "#endif")
    host=once(host,presentLine,prefix+presentLine+"\n"+suffix)
  HOST.write_text(host,encoding="utf-8",newline="\n")
  updates[hostKey]={"before":sha(hostBefore),"after":sha(HOST.read_bytes())}
  client=clientBefore.decode("utf-8")
  client=once(client,'#include "util_modulecommand.h"',
       '#include "util_modulecommand.h"\n'+GUARD_CLIENT+'\n'
       '#include "ipc_full/m105_original_create_device_client.h"\n'
       '#include "config/config.h"\n#endif')
  # LDB source-lock rewrites original eager debug calls to lazy lambdas.
  anchor='  Logger::debugLazy([&]() { return "...Device successfully created!"; });'
  injection=(GUARD_CLIENT+"\n"
    "  // Original CreateDevice HRESULT has already been verified on the\n"
    "  // same old UID-correlated queue. No opt-in means ZERO new commands.\n"
    "  // Only an explicit per-game bridge.conf opt-in may send the original\n"
    "  // 0xfffd Offer. Default OFF, one attempt per x86 process; never\n"
    "  // implicitly retry or arm a second legacy device.\n"
    "  if(bridge_util::Config::getOption<bool>(\n"
    "         \"client.m105OriginalGameSession\",false) &&\n"
    "     !ldb_m105_client_lifecycle::runtime().enabled &&\n"
    "     !ldb_m105_client_lifecycle::runtime().faulted &&\n"
    "     !ldb_m105_create_device::originalGameCreateAttempted().exchange(\n"
    "         true,std::memory_order_acq_rel))\n"
    "    ldb_m105_create_device::authorizeOneOriginalCreate(uint32_t(getId()),1u);\n"
    "  const auto m105Open=ldb_m105_create_device::requestOnOriginalQueue<DeviceBridge>(\n"
    "      uint32_t(getId()));\n"
    "  if(m105Open==ldb_m105_create_device::SourceOpen::Armed) {\n"
    "    const int m105Mode=bridge_util::Config::getOption<int>(\n"
    "        \"client.m105OriginalDrawMode\",0);\n"
    "    if(!ldb_m105_client_lifecycle::configureOriginalDrawMode(m105Mode)) {\n"
    "      hresultOut=D3DERR_DEVICELOST;WndProc::unset();return;\n"
    "    }\n"
    "    Logger::info(\"M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\");\n"
    "    Logger::info(\"M105_GAME_CLIENT_DIRECT_DRAW_MODE=\"+std::to_string(m105Mode));\n"
    "  }\n"
    "  else if(m105Open==ldb_m105_create_device::SourceOpen::LegacyHostDeclined)\n"
    "    Logger::info(\"M105_GAME_CLIENT_ORIGINAL_SESSION_DECLINED_LEGACY\");\n"
    "  if(m105Open==ldb_m105_create_device::SourceOpen::StopUncertain) {\n"
    "    // If Host installed and ACK went missing, legacy continuation would\n"
    "    // silently send unextended resource commands and corrupt the stream.\n"
    "    hresultOut=D3DERR_DEVICELOST;WndProc::unset();return;\n"
    "  }\n"
    "#endif\n"+anchor)
  client=once(client,anchor,injection)
  CLIENT.write_text(client,encoding="utf-8",newline="\n")
  updates[clientKey]={"before":sha(clientBefore),"after":sha(CLIENT.read_bytes())}
  # Connect source-sealed 0xfffc Reset to actual x86 Client32 D3D9
  # Reset/ResetEx callsites.  The Host still refuses without independently
  # authenticated source stop plus all original UploadPool loan returns.
  deviceKey=CLIENT_DEVICE.relative_to(ROOT).as_posix()
  deviceBefore=CLIENT_DEVICE.read_bytes()
  if sha(deviceBefore)!=a["source_sha"][deviceKey]["after"]:
    raise RuntimeError("real original Client Reset callsite source drift")
  device=deviceBefore.decode("utf-8")
  device=once(device,'#include "ipc_full/m105_original_client_resource_callsites.h"',
    '#include "ipc_full/m105_original_client_resource_callsites.h"\n'
    '#include "ipc_full/m105_original_create_device_client.h"')
  for method in ("Reset","ResetEx"):
    function=f"HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{method}("
    begin=device.index(function)
    end=device.index("template<bool EnableSync>",begin+len(function))
    section=device[begin:end]
    blocked=(
      '  if(ldb_m105_client_lifecycle::originalResetMustStop(uint64_t(getId()))) {\n'
      f'    Logger::info("M105_GAME_CLIENT_RESET_BLOCKED method={method} draw_mode="+\n'
      '                 std::to_string(ldb_m105_client_lifecycle::runtime().drawMode.load(\n'
      '                     std::memory_order_acquire)));\n'
      '    return D3DERR_DEVICELOST; // M105 epoch migration not yet bound\n'
      '  }')
    section=once(section,blocked,"")
    release="  releaseInternalObjects();" if method=="Reset" else "  releaseInternalObjects(false);"
    marker="  uint32_t currentUID = 0;"
    if release not in section or marker not in section or section.index(release)>section.index(marker):
      raise RuntimeError("M105 actual Reset release/UID order drift")
    wired=(GUARD_CLIENT+'\n'
      '  bool m105ResetBackendExpected=false;\n'
      '  if(ldb_m105_client_lifecycle::wasOriginalGameDevice(uint64_t(getId()))) {\n'
      '    const auto m105Drain=\n'
      '      ldb_m105_create_device::requestResetDrainOnOriginalQueue<DeviceBridge>(\n'
      '          uint32_t(getId()));\n'
      '    if(m105Drain!=ldb_m105_create_device::OriginalResetOpen::OldEpochDrained) {\n'
      f'      Logger::info("M105_GAME_CLIENT_RESET_BLOCKED method={method} draw_mode="+\n'
      '          std::to_string(ldb_m105_client_lifecycle::runtime().drawMode.load(\n'
      '              std::memory_order_acquire))+" reason=unverified-drain");\n'
      '      return D3DERR_DEVICELOST;\n'
      '    }\n'
      '    m105ResetBackendExpected=true;\n'
      f'    Logger::info("M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED method={method}");\n'
      '  }\n'
      '#endif\n')
    section=once(section,marker,wired+marker)
    response=f'  const HRESULT result = receiveResetResponse("{method}", currentUID);'
    after=(response+'\n'+GUARD_CLIENT+'\n'
      '  if(m105ResetBackendExpected &&\n'
      '     !DeviceBridge::m105CompleteOriginalBackendResetAfterReply(\n'
      '         uint64_t(getId()),uint32_t(currentUID),result==D3D_OK,\n'
      '         [](){return ldb_m105_client_lifecycle::\n'
      '             originalBackendResetFinishSource();})) {\n'
      '    ldb_m105_client_lifecycle::poison();\n'
      '    return D3DERR_DEVICELOST;\n'
      '  }\n'
      '#endif')
    section=once(section,response,after)
    device=device[:begin]+section+device[end:]
  if device.count('requestResetDrainOnOriginalQueue<DeviceBridge>')!=2 or \
     device.count('m105CompleteOriginalBackendResetAfterReply(')!=2 or \
     device.count('M105_GAME_CLIENT_RESET_BLOCKED method=')!=2 or \
     device.count('M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED method=')!=2:
    raise RuntimeError("M105 did not wire exactly two original Reset callsites")
  CLIENT_DEVICE.write_text(device,encoding="utf-8",newline="\n")
  updates[deviceKey]={"before":sha(deviceBefore),
                      "after":sha(CLIENT_DEVICE.read_bytes())}
  result={
    "schema":"ldb.ipc3.m105.original-create-device-same-fifo-hello-v1",
    "original_client_create_device_success_hook_count":1,
    "original_host_create_device_offer_case_count":1,
    "original_host_reject_has_explicit_uid_correlated_S_FALSE":True,
    "original_host_accept_requires_real_dxvk261_v2_export_and_s3_verified_com":True,
    "original_source_accept_requires_matching_original_uid_and_challenge":True,
    "source_ambiguous_reply_forces_device_lost_without_legacy_fallback":True,
    "no_new_queue":True,
    "no_m100_abi_change":True,
    "game_session_auto_enabled":False,
    "explicit_one_shot_opt_in_required":True,
    "bridge_conf_option":"client.m105OriginalGameSession",
    "bridge_conf_default_enabled":False,
    "one_device_one_attempt":True,
    "original_reset_drain_host_switch_staged_refuse_only":True,
    "original_reset_requires_real_source_stop_and_pool_loan_proof":True,
    "original_reset_host_upload_pool_snapshot_real":True,
    "original_host_persistent_s3_ticket_before_global_endpoint":True,
    "original_host_s3_ticket_close_before_epoch_retire":True,
    "real_client_reset_drain_callsites":2,
    "real_client_live_receipt_freeze_under_original_writer_lock":True,
    "real_client_frozen_backend_reset_finalizer_callsites":2,
    "host_reset_source_stop_authenticated":False,
    "real_original_producer_stop_witness_readonly":True,
    "host_real_original_reset_double_frontier_scan":True,
    "host_stop_witness_positive_gate_enabled":False,
    "backend_reset_ack_window_sealed":True,
    "reset_hooks_after_original_implicit_release":True,
    "reset_protocol_runtime_gameplay_enabled":False,
    "default_legacy":True,
    "source_sha":updates,
    "source_blobs":LOCK,
  }
  OUT.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8")
  print("M105_REAL_ORIGINAL_CREATEDEVICE_HELLO_SOURCE_STAGED_PASS"
        " client=1 host=1 original_reply=1 no_autostart=1")
if __name__=="__main__":main()

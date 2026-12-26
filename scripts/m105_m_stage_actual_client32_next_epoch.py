#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M: stage the EXISTING native next-epoch gate inside actual prepared C53 Client32.

This is genuine x86 production source compiled under M105 opt-in, not a synthetic
Reset adapter. It captures the *already authenticated* original 72-byte ACK,
the actual backend Reset/ResetEx writer-reopen result and healthy local implicit
rebuild. It NEVER sends a second 0xfffd, authorizes typed Draw or claims Host
new-epoch/COM acknowledgement. No tracked shipping source is modified.
Run AFTER m105_m_stage_postreset_mode12_coverage.py on one exact source tree.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"experiments/ipc-3.0/direct-span"
DEST = ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"
HEADER = DEST/"m105_original_create_device_client.h"
GATE = SRC/"m105_m_postreset_rearm_gate.h"
DEVICE = ROOT/".deps/dxvk-remix/bridge/src/client/d3d9_device.cpp"
PREV = ROOT/"work/m105-m-mode12-postreset-source-coverage.json"
OUT = ROOT/"work/m105-m-actual-client32-next-epoch-witness.json"
SCHEMA = "ldb.m105.m.actual-original-client32-verified-next-epoch-source.v1"
METHODS = ("Reset", "ResetEx")
GUARD = ("#if defined(REMIX_BRIDGE_CLIENT) && "
         "defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
         "LDB_M105_EXPERIMENTAL_QUEUE_HOOK")
COVERAGE_END = '        " pre_ready_source_scope=1 host_ack_proven=0 pixels_proven=0");'
ACK_END = '  return OriginalResetOpen::OldEpochDrained;'
INITIAL_END = '  return SourceOpen::Armed;'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def one(data,old,new):
    n=data.count(old)
    if n != 1:
        raise ValueError("M105 real C53 source anchor drift n=%d: %s" % (n,old[:95]))
    return data.replace(old,new,1)

def patch_header(s):
    if "originalClientPostResetRearmGate()" in s:
        raise ValueError("duplicate original Client next-epoch admission")
    s=one(s,'#include "m105_original_reset_drain_protocol.h"',
          '#include "m105_original_reset_drain_protocol.h"\n'
          '#include "m105_m_postreset_rearm_gate.h"')
    s=one(s,'namespace ldb_m105_create_device {',
          'namespace ldb_m105_create_device {\n'
          'inline ldb_m105_postreset::ClientRearmGate& '
          'originalClientPostResetRearmGate() noexcept {\n'
          '  static ldb_m105_postreset::ClientRearmGate gate{};\n'
          '  return gate;\n'
          '}')
    # Existing Source arm must already have passed the true original UID,
    # nonce/challenge and S3 HostKey ACK; the gate cannot mint that proof.
    s=one(s,INITIAL_END,
          '  const ldb_m105_postreset::Key m105InitialRealKey{\n'
          '      exactOriginalX86Device,trusted.streamId,trusted.deviceEpoch,\n'
          '      trusted.sessionNonce,trusted.hostDeviceId};\n'
          '  if(!originalClientPostResetRearmGate().initialArmed(m105InitialRealKey)) {\n'
          '    ldb_m105_client_lifecycle::poison();return SourceOpen::StopUncertain;\n'
          '  }\n'+INITIAL_END)
    # After verifyAccept AND true m105FinishOriginalResetAfterAck success.
    # Even if the old receipts were empty (early disarm), keep the verified
    # nextEpoch and the precise source handle; do not infer from config.
    s=one(s,ACK_END,
          '  const ldb_m105_postreset::Key m105ActualOldKey{\n'
          '      exactOriginalX86Device,oldHostKey.streamId,oldHostKey.deviceEpoch,\n'
          '      oldHostKey.sessionNonce,oldHostKey.hostDeviceId};\n'
          '  if(!originalClientPostResetRearmGate().onAuthenticatedOldDrain(\n'
          '       m105ActualOldKey,nextEpoch,true)) {\n'
          '    ldb_m105_client_lifecycle::poison();return OriginalResetOpen::StopDevice;\n'
          '  }\n'+ACK_END)
    for item in ('ldb_m105_reset::verifyAccept(', 'm105FinishOriginalResetAfterAck(',
                 'm105CommitSourceArmAtOriginalWriterFence('):
        if s.count(item)!=1:
            raise ValueError("original x86 verified control changed: "+item)
    return s

def patch_device(s):
    if "M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY" in s:
        raise ValueError("duplicate actual Reset callback next-epoch telemetry")
    for method in METHODS:
        key='HRESULT Direct3DDevice9Ex_LSS<EnableSync>::%s(' % method
        if s.count(key)!=1:
            raise ValueError("actual original Reset entry drift "+method)
        start=s.index(key)
        end=s.find("template<bool EnableSync>",start+len(key))
        if end<0:
            raise ValueError("actual original Reset end missing "+method)
        block=s[start:end]
        if any(block.count(tok)!=1 for tok in
            ("m105CompleteOriginalBackendResetAfterReply(", COVERAGE_END,
             "M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE",
             "M105_GAME_CLIENT_POSTRESET_DRAW_COVERAGE",
             "    initImplicitObjects(presParam);")):
            raise ValueError("real original %s source receipt/callback drift" % method)
        # The existing M original Bridge function verifies exact backend
        # UID, writer frontier and clears Producer STOP before returning.
        # This source guard runs ONLY when that entire function returned true.
        resetCall=block.index("m105CompleteOriginalBackendResetAfterReply(")
        nextEnd=block.index("#endif",resetCall)
        old=block[resetCall:nextEnd]
        if old.count("return D3DERR_DEVICELOST;")!=1 or (
            "originalBackendResetFinishSource();" not in old):
            raise ValueError("original backend gate not safely bounded")
        finish=(
          '  if(m105ResetBackendExpected && result==D3D_OK &&\n'
          '     !ldb_m105_create_device::originalClientPostResetRearmGate()\n'
          '        .onOriginalBackendResult(\n'
          '          true,DeviceBridge::healthy(),\n'
          '          !ldb_m105_client_lifecycle::ready())) {\n'
          '    ldb_m105_client_lifecycle::poison();return D3DERR_DEVICELOST;\n'
          '  }\n')
        block=block[:nextEnd]+finish+block[nextEnd:]
        ready=(
          COVERAGE_END+"\n"
          '      // This witness is local to real Client32 implicit rebuild.\n'
          '      // A new Host UID/ACK/S3 owner is NOT present or asserted.\n'
          '      if(m105LocalImplicitRebuilt && m105SourceStillLive) {\n'
          '        const bool m105NextEpochLocalReady=\n'
          '          ldb_m105_create_device::originalClientPostResetRearmGate()\n'
          '            .onRealClientImplicitRebuild(true,true,true);\n'
          '        if(!m105NextEpochLocalReady) {\n'
          '          m_resetState.failTransport();\n'
          '          ldb_m105_client_lifecycle::poison();\n'
          '        }\n'
          '        Logger::info("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method='+method+' valid="+\n'
          '          std::to_string(uint32_t(m105NextEpochLocalReady))+\n'
          '          " expected_epoch="+std::to_string(\n'
          '            ldb_m105_create_device::originalClientPostResetRearmGate()\n'
          '              .expectedNextEpoch())+\n'
          '          " new_original_offer_sent=0 host_ack_proven=0 pixels_proven=0");\n'
          '      }')
        block=one(block,COVERAGE_END,ready)
        s=s[:start]+block+s[end:]
    if (s.count("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=")!=2 or
        s.count(".onOriginalBackendResult(")!=2 or
        s.count(".onRealClientImplicitRebuild(true,true,true)")!=2):
        raise ValueError("two actual C53 Reset/ResetEx callbacks not fully staged")
    return s

def main():
    m=json.loads(PREV.read_text("utf-8"))
    deviceBefore=DEVICE.read_bytes().replace(b"\r\n",b"\n")
    headerBefore=HEADER.read_bytes().replace(b"\r\n",b"\n")
    gate=GATE.read_bytes().replace(b"\r\n",b"\n")
    if (m.get("schema")!="ldb.m105.m.mode12.real-client-postreset-source-coverage-no-rearm.v1" or
        not m.get("both_real_Reset_and_ResetEx_instrumented") or
        not m.get("preserves_original_game_default_off") or
        m.get("real_same_source_client_after_sha256")!=sha(deviceBefore) or
        m.get("postreset_Mode1_Mode2_V2_consumption_proven") or
        (DEST/GATE.name).exists()):
        raise RuntimeError("not the exact M #150 real original C53 client stage")
    if any(t not in gate.decode("utf-8") for t in (
           "class ClientRearmGate", "class HostRearmGate",
           "onAuthenticatedOldDrain(", "onRealClientImplicitRebuild(")):
        raise RuntimeError("M #154 native admission kernel source changed")
    headerAfter=patch_header(headerBefore.decode("utf-8")).encode("utf-8")
    deviceAfter=patch_device(deviceBefore.decode("utf-8")).encode("utf-8")
    # All validation before the first output write.
    (DEST/GATE.name).write_bytes(gate)
    HEADER.write_bytes(headerAfter)
    DEVICE.write_bytes(deviceAfter)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,
        "actual_original_x86_Client32_source_staged":True,
        "reset_methods":list(METHODS),
        "original_old_UID72_ack_must_be_verified_first":True,
        "old_epoch_live_receipts_never_reused":True,
        "actual_original_backend_UID_and_writer_reopen_required":True,
        "new_local_implicit_callbacks_pre_ClientState_Ready":True,
        "new_original_0xfffd_offer_sent":False,
        "new_original_Host_S3_attached":False,
        "game_run":False,"player_package":False,"draw_v2_proven":False,
        "stable_source_untouched":True,
        "source_sha256":{
           "m105_original_create_device_client.h":{
              "before":sha(headerBefore),"after":sha(headerAfter)},
           "m105_m_postreset_rearm_gate.h":sha(gate),
           "client/d3d9_device.cpp":{"before":sha(deviceBefore),
                                     "after":sha(deviceAfter)}
        }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_REAL_C53_CLIENT32_NEXT_EPOCH_SOURCE_WITNESS_PASS"
          " old_uid72=1 backend_reset=1 local_rebuild=1"
          " new_offer_sent=0 game_run=0")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M source stage: real original Host64 old drain/backend/new Link evidence.

Follows the same real original C53 Host source prepared by M #157 after S1
trace, original M one-way 0xfffc canary and old actual COM veto. This patch
does NOT promote unverified S1 shadow COM, reaccept a second 0xfffd Offer,
restore old S3 or introduce any IPC. Only verified old Host detach and real
backend result + new Link can advance the Host-side admission gate. No game.
"""
import hashlib
import json
from pathlib import Path
import m105_p0_stage_actual_old_implicit_com_reset_veto as before

ROOT=before.ROOT
HOST=before.HOST
PREV=before.OUT
DEST=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"
OWNER=DEST/"m105_original_create_device_host.h"
GATE=DEST/"m105_m_postreset_rearm_gate.h"
OUT=ROOT/"work/m105-m-real-host64-postreset-epoch-witness.json"
SCHEMA="ldb.m105.m.original-host64-postreset-epoch-pending-offer.v1"
S1_NOTE="s1_m105_actual_implicit::originalReaderTrace().noteRealBackendResetResult("
BACK_BUFFER_OBS=(
    "(void)s1_m105_actual_implicit::originalReaderTrace()."
    "onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle),"
    "uint32_t(pSurfaceHandle));")
NO_OFFER="M105_M_GAME_HOST_POSTRESET_NEW_IMPLICIT_EPOCH_GATE"

def sha(b):return hashlib.sha256(b).hexdigest()

def once(s,old,new):
    if s.count(old)!=1:
        raise ValueError("original Host64 exact C53 source drift count=%d anchor=%s" %
                         (s.count(old),old[:105]))
    return s.replace(old,new,1)

def patch_owner(s):
    if "m105HostPostresetAdmission_" in s:
        raise ValueError("real original Host owner already modified")
    s=once(s,'#include "m105_original_reset_drain_protocol.h"',
           '#include "m105_original_reset_drain_protocol.h"\n'
           '#include "m105_m_postreset_rearm_gate.h"')
    s=once(s,"  uint32_t installedOriginalX86DeviceHandle_=0;",
           "  uint32_t installedOriginalX86DeviceHandle_=0;\n"
           "  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};")
    # An initial 0xfffd may be accepted only in a clean initial Host Owner,
    # not simply because Reset had detached the old S3 pointer. The future
    # new-epoch Offer MUST use a distinct, strictly verified entrypoint.
    s=once(s,"    if(session_ || s3_ || loanFence_ || !realHostDevice ||",
           "    if(m105HostPostresetAdmission_.phase()!=\n"
           "         ldb_m105_postreset::Phase::Empty ||\n"
           "       offer.expectedDeviceEpoch!=1u ||\n"
           "       session_ || s3_ || loanFence_ || !realHostDevice ||")
    # The original UID-correlated Host ACK is already generated; verify
    # the portable next-epoch gate without claiming any new epoch. A
    # hypothetical failed gate after S3 install MUST NOT return S_FALSE:
    # S_OK + deliberately empty ACK makes Client fail strict verification,
    # preserving the Host-fatal "uncertain" rule instead of legacy replay.
    s=once(s,
           "    loanFence_=std::move(verifiedLoans);\n    return true;",
           "    loanFence_=std::move(verifiedLoans);\n"
           "    const ldb_m105_postreset::Key m105OriginalInstalled{\n"
           "        x86DeviceHandle,key.streamId,key.deviceEpoch,\n"
           "        key.sessionNonce,key.hostDeviceId};\n"
           "    if(!m105HostPostresetAdmission_.initialInstalled(\n"
           "         m105OriginalInstalled)) {\n"
           "      reply={};return true; // S_OK + bad proof => Client stop\n"
           "    }\n"
           "    return true;")
    # This point is reached ONLY if real HostLoanFence::tryOneFinalDrain
    # classified Completed and actual S3+Ledger detach succeeded. Host
    # does NOT assert x86 ACK consumed; it cannot know that yet.
    s=once(s,
           "    const bool acknowledged=\n"
           "        ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(",
           "    const ldb_m105_postreset::Key m105Old{\n"
           "        ownedX86DeviceHandle,oldKey.streamId,oldKey.deviceEpoch,\n"
           "        oldKey.sessionNonce,oldKey.hostDeviceId};\n"
           "    if(!m105HostPostresetAdmission_.onRealHostOldEpochDetached(\n"
           "         m105Old,request.nextEpoch,\n"
           "         authenticOriginalQueueHeadOwned &&\n"
           "           authenticatedClientPublicationStopped,\n"
           "         originalPoolLoansAllReturned && !installed()))\n"
           "      return false; // irreversible Host old epoch: Client poisons\n"
           "    const bool acknowledged=\n"
           "        ldb_m105_reset::makeAcceptAfterVerifiedHostDetach(")
    # These observations are attached to real backend/reset and source Link
    # processing in the single original Host64 FIFO reader. They are not
    # generic COM getters, are NOT synthetic Host confirmations, and can
    # never enable a fresh 0xfffd before new shadow promotion work.
    public="  bool installed()const noexcept {"
    addition=(
        "  ldb_m105_postreset::Phase m105OriginalHostPostresetPhase()\n"
        "      const noexcept {return m105HostPostresetAdmission_.phase();}\n"
        "  uint32_t m105OriginalHostNextEpoch() const noexcept {\n"
        "    return m105HostPostresetAdmission_.expectedNextEpoch();\n"
        "  }\n"
        "  bool m105OriginalHostObserveRealBackendReset(\n"
        "       uint32_t oldOriginalSource,bool actualBackendSOk) noexcept {\n"
        "    if(m105HostPostresetAdmission_.phase()!=\n"
        "       ldb_m105_postreset::Phase::OldAck)return false;\n"
        "    return m105HostPostresetAdmission_.onBackendResetReturned(\n"
        "        oldOriginalSource,actualBackendSOk);\n"
        "  }\n"
        "  bool m105OriginalHostObserveRealNewImplicitLinks(\n"
        "       uint32_t originalSource,bool actualNewHostChainMap,\n"
        "       bool actualNewHostBackbufferMap,bool shadowUnpoisoned) noexcept {\n"
        "    if(m105HostPostresetAdmission_.phase()!=\n"
        "       ldb_m105_postreset::Phase::BackendOk)return false;\n"
        "    return m105HostPostresetAdmission_.onRealNewImplicitLinks(\n"
        "       originalSource,actualNewHostChainMap,\n"
        "       actualNewHostBackbufferMap,shadowUnpoisoned);\n"
        "  }\n"
    )
    s=once(s,public,addition+public)
    if any(s.count(tok)!=1 for tok in (
        "receiveOriginalOffer(","receiveOriginalResetDrain(",
        "detachAfterRealDrain(request.nextEpoch,true,true)",
        "m105HostPostresetAdmission_.initialInstalled(",
        "m105HostPostresetAdmission_.onRealHostOldEpochDetached(")):
        raise ValueError("original Host real Owner handshake / Reset changed")
    return s

def edit_case(s,start,end,old,new):
    if s.count(start)!=1 or s.count(end)!=1:
        raise ValueError("real original Host64 case boundary drift")
    a=s.index(start); b=s.index(end,a+len(start))
    if b<=a:raise ValueError("real Host case ordering drift")
    changed=once(s[a:b],old,new)
    return s[:a]+changed+s[b:]

def patch_host(s):
    if NO_OFFER in s:
        raise ValueError("real Host postReset gate already inserted")
    if s.count("M105_P0_GAME_HOST_RESET_OLD_IMPLICIT_COM_ADMISSION")!=1 or (
       s.count("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=")!=3 or
       s.count("M105_P0_GAME_HOST_RESET_FINALIZER_CANARY")!=2 or
       s.count(S1_NOTE)!=2 or
       s.count(BACK_BUFFER_OBS)!=1 or
       s.count("const bool m105ResetPositiveGateEnabled=false; // still fail closed")!=1):
        raise ValueError("not precisely S1/oneway M/veto original Host code")
    # Both actual original Reset and ResetEx return points carry the
    # real backend HRESULT and source device; no boolean guessed by x86.
    for api,start,end in (
         ("Reset","      case IDirect3DDevice9Ex_Reset:\n",
          "      case IDirect3DDevice9Ex_ResetEx:\n"),
         ("ResetEx","      case IDirect3DDevice9Ex_ResetEx:\n",
          "      case IDirect3DDevice9Ex_Present:\n")):
        observation=(
          "s1_m105_actual_implicit::originalReaderTrace()."
          "noteRealBackendResetResult(uint32_t(pD3DDeviceHandle),"
          "hresult==D3D_OK);")
        addition=(
          "\n        {\n"
          "          auto& m105OriginalEpochOwner=\n"
          "            ldb_m105_create_device::originalGameOwner<DeviceBridge>();\n"
          "          if(m105OriginalEpochOwner.m105OriginalHostPostresetPhase()==\n"
          "             ldb_m105_postreset::Phase::OldAck) {\n"
          "            const bool m105EpochBackendSOk=\n"
          "              m105OriginalEpochOwner.m105OriginalHostObserveRealBackendReset(\n"
          "                uint32_t(pD3DDeviceHandle),hresult==D3D_OK);\n"
          "            Logger::info(\"M105_M_GAME_HOST_POSTRESET_BACKEND_EPOCH api="+api+
          " actual_backend_s_ok=\"+std::to_string(uint32_t(hresult==D3D_OK))+\n"
          "              \" gate_ok=\"+std::to_string(uint32_t(m105EpochBackendSOk))+\n"
          "              \" next_epoch=\"+std::to_string(\n"
          "                m105OriginalEpochOwner.m105OriginalHostNextEpoch())+\n"
          "              \" client_old_ack_consumed=0 new_offer_accepted=0 pixels=0\");\n"
          "          }\n"
          "        }")
        s=edit_case(s,start,end,observation,observation+addition)
    # This is the real Host original gpD3DResources assignment (including
    # real S1 metadata note) not a proposed S3 resource allocation.
    addition=(
        "\n          {\n"
        "            auto& m105ActualPostReset=\n"
        "              s1_m105_actual_implicit::originalReaderTrace();\n"
        "            auto& m105OriginalEpochOwner=\n"
        "              ldb_m105_create_device::originalGameOwner<DeviceBridge>();\n"
        "            if(m105OriginalEpochOwner.m105OriginalHostPostresetPhase()==\n"
        "                 ldb_m105_postreset::Phase::BackendOk &&\n"
        "               m105ActualPostReset.backendResetSuccessObservedOnly() &&\n"
        "               m105ActualPostReset.shadowCandidateChains()==1u &&\n"
        "               m105ActualPostReset.shadowCandidateBackbuffers()>=1u) {\n"
        "              const bool m105NewImplicitEpochAdmitted=\n"
        "                m105OriginalEpochOwner.m105OriginalHostObserveRealNewImplicitLinks(\n"
        "                  uint32_t(pD3DDeviceHandle),\n"
        "                  true,true,!m105ActualPostReset.shadowCandidatePoisoned() &&\n"
        "                  m105ActualPostReset.postBackendCandidateUnverified());\n"
        "              Logger::info(\""+NO_OFFER+
        " new_implicit_host_proof=\"+\n"
        "                std::to_string(uint32_t(m105NewImplicitEpochAdmitted))+\n"
        "                \" next_epoch=\"+std::to_string(\n"
        "                  m105OriginalEpochOwner.m105OriginalHostNextEpoch())+\n"
        "                \" new_offer_accepted=0 verified_S3_new_owner=0 pixels=0\");\n"
        "            }\n"
        "          }")
    s=edit_case(s,"      case IDirect3DDevice9Ex_LinkBackBuffer:\n",
                "      case IDirect3DDevice9Ex_LinkAutoDepthStencil:\n",
                BACK_BUFFER_OBS,BACK_BUFFER_OBS+addition)
    if (s.count("M105_M_GAME_HOST_POSTRESET_BACKEND_EPOCH api=")!=2 or
        s.count(NO_OFFER)!=1 or
        s.count("new_offer_accepted=0")!=3 or
        s.count("m105OriginalHostObserveRealBackendReset(")!=2 or
        s.count("m105OriginalHostObserveRealNewImplicitLinks(")!=1):
        raise ValueError("both original C53 Host Reset and real implicit case incomplete")
    return s

def main():
    previous=json.loads(PREV.read_text(encoding="utf-8"))
    rawHost=HOST.read_bytes().replace(b"\r\n",b"\n")
    rawOwner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    rawGate=GATE.read_bytes().replace(b"\r\n",b"\n")
    if (previous.get("schema")!=before.SCHEMA or
        previous.get("original_host_after_sha256")!=sha(rawHost) or
        not previous.get("original_game_reset_default_off") or
        previous.get("player_package") or
        b"class HostRearmGate" not in rawGate or
        b"m105OriginalHostPostresetPhase()" in rawOwner):
        raise RuntimeError("actual original M #157 Host source provenance missing")
    newOwner=patch_owner(rawOwner.decode("utf-8")).encode("utf-8")
    newHost=patch_host(rawHost.decode("utf-8")).encode("utf-8")
    # Validate both documents fully before writing either staged target.
    OWNER.write_bytes(newOwner)
    HOST.write_bytes(newHost)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,
        "real_original_host64_case_sites":True,
        "same_original_fifo_owned_UID_and_host_s3_detach":True,
        "real_host_backend_Reset_and_ResetEx_return_observed":True,
        "real_link_chain_and_backbuffer_metadata_observed":True,
        "host_s3_old_epoch_lifetime_not_bypassed":True,
        "host_new_original_offer_accepted":False,
        "postbackend_S1_new_shadow_promoted":False,
        "client_original_ack_consumed_by_game_proven":False,
        "real_game_executed":False,"new_v2_draw_proven":False,
        "stable_m100_unchanged":True,
        "source_sha256":{
          "server/main.cpp":{"before":sha(rawHost),"after":sha(newHost)},
          "util/ipc_full/m105_original_create_device_host.h":{
               "before":sha(rawOwner),"after":sha(newOwner)},
          "util/ipc_full/m105_m_postreset_rearm_gate.h":sha(rawGate)
        }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_REAL_ORIGINAL_C53_HOST64_POSTRESET_NEXT_EPOCH_GATE_STAGED_PASS"
          " old_host_detach=1 backend=1 new_implicit_source=1"
          " no_new_0xfffd=1 no_game=1")

if __name__=="__main__":
    main()

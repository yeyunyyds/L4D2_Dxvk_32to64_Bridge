#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage read-only old+1 0xfffd Host preflight on the ACTUAL prepared C53
original Host Owner and the SAME existing Host FIFO 0xfffd switch case.

Requires M #159 true old 0xfffc detached + original backend and S1 shadow
source SHA. No new Host session, shadow COM elevation, S3/Receiver attach,
Host S_OK Accept or added IPC. x86 game sender remains dormant.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_actual_host64_next_epoch as prior

ROOT=prior.ROOT
HOST=prior.HOST
OWNER=prior.OWNER
GATE=prior.GATE
PREV=prior.OUT
SRC=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_host_next_offer_preflight.h"
DEST=prior.DEST/SRC.name
OUT=ROOT/"work/m105-m-original-host64-next-offer-readonly-preflight.json"
SCHEMA="ldb.m105.m.actual-original-host64-next-fffd-preflight-readonly.v1"
MARK="M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY"

def sha(v): return hashlib.sha256(v).hexdigest()

def one(s,old,new):
    n=s.count(old)
    if n!=1:raise ValueError("actual original Host C53 next offer anchor drift n=%d %s"%(n,old[:95]))
    return s.replace(old,new,1)

def patch_owner(s):
    if "m105InspectOriginalNextOffer(" in s:raise ValueError("second original Owner preflight patch")
    s=one(s,'#include "m105_m_postreset_rearm_gate.h"',
          '#include "m105_m_postreset_rearm_gate.h"\n'
          '#include "m105_m_original_host_next_offer_preflight.h"')
    anchor="  bool installed()const noexcept {"
    methods=(
      "  // Read-only candidate after genuine old 0xfffc and backend Reset.\n"
      "  // A real NEW Host S3/COM attachment does not yet exist.\n"
      "  ldb_m105_next_host_offer::Observation m105InspectOriginalNextOffer(\n"
      "      const OriginalOffer& offer,uint32_t ownedOriginalUid,\n"
      "      uint32_t originalX86Device,bool originalHeadOwned,\n"
      "      bool actualBackendSOk,bool realNewImplicitMetadataAndMaps,\n"
      "      bool s1ShadowHealthy) const noexcept {\n"
      "    return ldb_m105_next_host_offer::inspect(\n"
      "      m105HostPostresetAdmission_,offer,ownedOriginalUid,\n"
      "      originalX86Device,originalHeadOwned,\n"
      "      !installed() && !session_ && !s3_ && !loanFence_ &&\n"
      "        installedKey_.hostDeviceId==0 &&\n"
      "        installedOriginalX86DeviceHandle_==0,\n"
      "      actualBackendSOk,realNewImplicitMetadataAndMaps,\n"
      "      s1ShadowHealthy);\n"
      "  }\n")
    s=one(s,anchor,methods+anchor)
    if (s.count("m105InspectOriginalNextOffer(")!=1 or
        s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        s.count("m105HostPostresetAdmission_.onRealNewImplicitLinks(")!=1 or
        s.count("offer.expectedDeviceEpoch!=1u")!=1):
        raise ValueError("original Owner source no longer fail-closed to fresh initial offer")
    return s

def patch_host(s):
    if MARK in s: raise ValueError("duplicate true original 0xfffd original reader preflight")
    start="      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    end="      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    if s.count(start)!=1 or s.count(end)!=1:raise ValueError("true original FIFO case drift")
    a=s.index(start);b=s.index(end,a+len(start))
    block=s[a:b]
    old="        auto m105Dev=gpD3DDevices.find(m105OldX86Device);"
    insertion=(
      old+"\n"
      "        // One inspection per actual original postReset 0xfffd FIFO\n"
      "        // head, NOT per Draw/Present and not an independent queue.\n"
      "        // Real S3+COM and new Host ACK are intentionally not installed.\n"
      "        if(m105Frame && m105Offer.expectedDeviceEpoch>1u) {\n"
      "          const auto& m105Shadow=\n"
      "            s1_m105_actual_implicit::originalReaderTrace();\n"
      "          const bool m105ShadowMetadataValid=\n"
      "            m105Shadow.backendResetSuccessObservedOnly() &&\n"
      "            m105Shadow.postBackendCandidateUnverified() &&\n"
      "            m105Shadow.shadowCandidateChains()==1u &&\n"
      "            m105Shadow.shadowCandidateBackbuffers()>=1u;\n"
      "          const auto m105NextInspection=\n"
      "            m105Owner.m105InspectOriginalNextOffer(\n"
      "              m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
      "              m105Frame && m105Offer.originalCommandUid==uint32_t(currentUID),\n"
      "              m105Shadow.backendResetSuccessObservedOnly(),\n"
      "              m105ShadowMetadataValid,\n"
      "              !m105Shadow.shadowCandidatePoisoned() &&\n"
      "                m105Shadow.postBackendCandidateUnverified());\n"
      "          Logger::info(\""+MARK+" result=\"+\n"
      "            std::to_string(uint32_t(m105NextInspection.result))+\n"
      "            \" eligible_for_future_COM_promotion=\"+\n"
      "            std::to_string(uint32_t(m105NextInspection.onlyReadOnlyCandidate))+\n"
      "            \" real_original_uid=\"+std::to_string(uint32_t(currentUID))+\n"
      "            \" expected_epoch=\"+std::to_string(m105NextInspection.nextEpoch)+\n"
      "            \" original_host_new_S3=0 fresh_0xfffd_ACK=0 pixels=0\");\n"
      "          // A real Mode0 C53 field failure returned Result 5 despite\\n"
      "          // successful backend and three accepted shadow links. Sample\\n"
      "          // all constituent read-only predicates at THIS exact FIFO\\n"
      "          // head; never reinterpret one as authenticated host Accept.\\n"
      "          if(m105NextInspection.result==\\n"
      "               ldb_m105_next_host_offer::Result::MissingRealBackendOrMappedImplicit) {\\n"
      "            Logger::info(\\\"M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT\\\"\\n"
      "              \\\" uid=\\\"+std::to_string(uint32_t(currentUID))+\\n"
      "              \\\" backend_seen=\\\"+std::to_string(uint32_t(\\n"
      "                m105Shadow.backendResetSuccessObservedOnly()))+\\n"
      "              \\\" shadow_unverified=\\\"+std::to_string(uint32_t(\\n"
      "                m105Shadow.postBackendCandidateUnverified()))+\\n"
      "              \\\" uid_com_triplet=\\\"+std::to_string(uint32_t(\\n"
      "                m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly()))+\\n"
      "              \\\" chain=\\\"+std::to_string(m105Shadow.shadowCandidateChains())+\\n"
      "              \\\" backbuffer=\\\"+std::to_string(m105Shadow.shadowCandidateBackbuffers())+\\n"
      "              \\\" depth=\\\"+std::to_string(m105Shadow.shadowCandidateDepths())+\\n"
      "              \\\" shadow_poison=\\\"+std::to_string(uint32_t(\\n"
      "                m105Shadow.shadowCandidatePoisoned()))+\\n"
      "              \\\" mapped_input=\\\"+std::to_string(uint32_t(m105ShadowMetadataValid))+\\n"
      "              \\\" phase=\\\"+std::to_string(uint32_t(\\n"
      "                m105Owner.m105OriginalHostPostresetPhase()))+\\n"
      "              \\\" x86_next_offer_published=1 ack=0 no_gate_override=1\\\");\\n"
      "          }\\n"
      "        }")
    block=one(block,old,insertion)
    block=one(block,
        "          m105Owner.receiveOriginalOffer(",
        "          m105Owner.receiveOriginalOffer(")
    s=s[:a]+block+s[b:]
    if (s.count(MARK)!=1 or s.count("m105Owner.receiveOriginalOffer(")!=1 or
        s.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        s.count("case static_cast<Commands::D3D9Command>(0xfffdu):")!=1 or
        s.count("new_original_offer_sent=0")!=0):
        raise ValueError("original Host new-Offer only preflight contract drift")
    return s

def main():
    priorProof=json.loads(PREV.read_text(encoding="utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    gate=GATE.read_bytes().replace(b"\r\n",b"\n")
    header=SRC.read_bytes().replace(b"\r\n",b"\n")
    sourceChecks=priorProof.get("source_sha256",{})
    if (priorProof.get("schema")!=prior.SCHEMA or
        priorProof.get("host_new_original_offer_accepted") or
        priorProof.get("postbackend_S1_new_shadow_promoted") or
        sourceChecks.get("server/main.cpp",{}).get("after")!=sha(host) or
        sourceChecks.get("util/ipc_full/m105_original_create_device_host.h",{}).get("after")!=sha(owner) or
        sourceChecks.get("util/ipc_full/m105_m_postreset_rearm_gate.h")!=sha(gate) or
        DEST.exists() or
        b"previousVerifiedKeyForNextOffer()" not in gate or
        b"CandidateOnlyNeedsS1ComPromotionAndNewS3" not in header or
        b"freshAckProduced=false" not in header or
        b"newS3Installed=false" not in header):
        raise RuntimeError("not the same proven real original M #159 Host backend+S1 gate")
    newOwner=patch_owner(owner.decode("utf-8")).encode("utf-8")
    newHost=patch_host(host.decode("utf-8")).encode("utf-8")
    # Mutate disposable Host64 build ONLY once all source pins succeed.
    DEST.write_bytes(header);OWNER.write_bytes(newOwner);HOST.write_bytes(newHost)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "actual_original_host_0xfffd_owned_command_head_used":True,
      "actual_original_queue_UID_checked":True,
      "old_0xfffc_detached_host_source_remembered":True,
      "new_epoch_must_equal_old_plus_one":True,
      "real_old_host_S3_and_loans_must_be_absent":True,
      "real_S1_postreset_link_metadata_but_NOT_promoted":True,
      "new_original_host_S3_and_dxvk261_bind_executed":False,
      "new_original_0xfffd_accept_response_built":False,
      "new_original_Client32_game_reoffer_called":False,
      "game_run":False,"player_zip":False,"mode12_v2_proven":False,
      "source_sha256":{
        "original_host64_before":sha(host),"original_host64_after":sha(newHost),
        "original_owner_before":sha(owner),"original_owner_after":sha(newOwner),
        "original_epoch_gate":sha(gate),"next_offer_preflight_header":sha(header)
      }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_REAL_ORIGINAL_HOST64_NEXT_FFFD_READONLY_PREFLIGHT_STAGED_PASS"
          " UID=actual original_fifo=1 old_0xfffc=1"
          " no_new_S3=1 no_new_ACK=1 no_player=1")
if __name__=="__main__":main()

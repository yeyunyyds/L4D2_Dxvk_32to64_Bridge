#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compose M #175 actual original Host64 S3 RAII PREPARE with S1 #173 exact
same-FIFO Offer/old-drain/three borrowed current COM root metadata proof.

A real original next 0xfffd only attempts temporary fresh Host S3 object
construction AFTER the S1 same-offer proof has returned Ready; no
promotion, verified DXVK261 new Endpoint installation or new Host 80B ACK.
All source-gated post original C53 preparation, default off. No second IPC.
"""
from pathlib import Path
import hashlib
import json
import m105_m_stage_original_host_next_prepared_raii as prev

ROOT=prev.ROOT
HOST=prev.HOST
OWNER=prev.OWNER
PREV=prev.OUT
SRC=ROOT/"experiments/ipc-3.0/direct-span/s1_m105_same_offer_shadow_commit.h"
INL=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_s1_same_offer_before_fresh_s3.inl"
DST=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"/SRC.name
OUT=ROOT/"work/m105-m-original-host-s1-same-offer-before-fresh-s3.json"
SCHEMA="ldb.m105.m.real-original-host64-s1-same-offer-before-fresh-s3-raii-v1"
MARK="M105_M_ORIGINAL_HOST_S1_SAME_OFFER_BEFORE_S3_PREPARE"
def sha(v):return hashlib.sha256(v).hexdigest()
def one(s,a,b):
    n=s.count(a)
    if n!=1:raise ValueError("real original Host S1/S3 same-Offer source drift "+a[:90]+" n="+str(n))
    return s.replace(a,b,1)

def patch_owner(s,inl):
    if("m105S1SameOfferCommit_" in s or "m105PrepareS1SameOriginalOffer(" in s):
        raise ValueError("duplicate actual original S1 same-offer stage")
    if (s.count("m105OriginalAuthenticatedOldAckUidForNextOffer()")!=1 or
        s.count("onGenuineOldHostResetAckBuilt(")!=1 or
        s.count("m105PrepareOriginalNextEpochNoAttach(")!=2 or
        s.count("m105ProbeOriginalNextEpochNoAttach(")!=1 or
        s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        s.count("loanFence_.reset();")!=1 or
        s.count("if(acknowledged) {")!=1 or
        s.count("m105S3ReallyAlreadyLost")!=3):
        raise ValueError("not exact original M #175 actual old ACK/new S3 PREPARE owner")
    if (inl.count("m105PrepareS1SameOriginalOffer(")!=1 or
        inl.count("m105PromoteS1SameOriginalOffer(")!=1 or
        "onActualNewS3AndDxvkInstalled(" in inl or
        "makeAccept(" in inl or
        "installRealS3OriginalSession(" in inl):
        raise ValueError("S1 prepared-only method cannot commit new S3/ACK")
    s=one(s,'#include "m105_m_original_host_next_offer_preflight.h"',
          '#include "m105_m_original_host_next_offer_preflight.h"\n'
          '#include "s1_m105_same_offer_shadow_commit.h"')
    s=one(s,"  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};",
          "  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};\n"
          "  s1_m105_same_offer::Commit m105S1SameOfferCommit_{};")
    s=one(s,"      loanFence_.reset();",
          "      // S1 receives ONLY this exact original 0xfffc Host 72B ACK UID\n"
          "      // after old S3/LoanFence detach and Host gate own receipt.\n"
          "      if(!m105S1SameOfferCommit_.recordCompletedDrain(\n"
          "           m105Old,ownedOriginalUid)) {\n"
          "        response={};return false; // terminal old-epoch uncertainty\n"
          "      }\n"
          "      loanFence_.reset();")
    s=one(s,"  bool installed()const noexcept {",inl+"\n  bool installed()const noexcept {")
    return s

def patch_host(s):
    if MARK in s:raise ValueError("duplicate original Host S1/S3 same-offer stage")
    a=s.index("      case static_cast<Commands::D3D9Command>(0xfffdu):\n")
    b=s.index("      case static_cast<Commands::D3D9Command>(0xfffcu):\n",a)
    block=s[a:b]
    if (block.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        block.count("m105Owner.m105ProbeOriginalNextEpochNoAttach(")!=1 or
        block.count("m105CurrentThreeOwnedRoots;")!=1 or
        block.count("m105OldGenuineAckUid")<3 or
        block.count("m105Owner.receiveOriginalOffer(")!=1 or
        block.count(prev.MARK)!=1):
        raise ValueError("not exact original new-Offer C53 precommit with M old Ack and three roots")
    insert=(
       "          // "+MARK+"\n"
       "          // Exact original 0xfffc Host old UID+Key, current real\n"
       "          // three COM roots, same actual 0xfffd UID and challenge.\n"
       "          s1_m105_same_offer::Result m105S1SameOfferStatus=\n"
       "            s1_m105_same_offer::Result::MissingDrain;\n"
       "          if(m105NextInspection.onlyReadOnlyCandidate &&\n"
       "             m105ShadowMetadataValid && m105CurrentThreeOwnedRoots) {\n"
       "            m105S1SameOfferStatus=m105Owner.m105PrepareS1SameOriginalOffer(\n"
       "              m105Shadow,m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
       "              m105NextInspection,gpD3DSwapChains,gpD3DResources,\n"
       "              gSwapchainReferences);\n"
       "            Logger::info(\"M105_M_ORIGINAL_S1_SAME_OFFER_PREPARED result=\"+\n"
       "              std::to_string(uint32_t(m105S1SameOfferStatus))+\n"
       "              \" promoted=0 new_S3=0 next_ACK=0\");\n"
       "          }\n"
       "          const bool m105S1SameOfferReady=\n"
       "            m105S1SameOfferStatus==s1_m105_same_offer::Result::Ready;\n")
    block=one(block,"          // "+prev.MARK,insert+"          // "+prev.MARK)
    block=one(block,"              m105ShadowMetadataValid && m105CurrentThreeOwnedRoots);",
      "              m105ShadowMetadataValid && m105CurrentThreeOwnedRoots &&\n"
      "              m105S1SameOfferReady);")
    s=s[:a]+block+s[b:]
    if (s.count(MARK)!=1 or
        s.count("m105Owner.m105PrepareS1SameOriginalOffer(")!=1 or
        s.count("m105Owner.m105ProbeOriginalNextEpochNoAttach(")!=1 or
        s.count("m105Owner.receiveOriginalOffer(")!=1 or
        "m105Owner.m105PromoteS1SameOriginalOffer(" in s):
        raise ValueError("original Host FIFO S1 prepare must occur before S3 RAII but no S1 COMMIT")
    return s

def main():
    m=json.loads(PREV.read_text("utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    raw=SRC.read_bytes().replace(b"\r\n",b"\n")
    inl=INL.read_text("utf-8").replace("\r\n","\n")
    p=m.get("source_sha256",{})
    if (m.get("schema")!=prev.SCHEMA or
        not m.get("true_same_original_fifo_head_and_next_offer_UID") or
        not m.get("old_genuine_Host_0xfffc_72B_ACK_UID_and_S3_detach") or
        not m.get("fresh_S3_DeviceKey_challenge_and_COM_module_prepared") or
        m.get("fresh_80B_Host_ACK_built") or
        m.get("new_Host_S3_DXVK261_V2_globally_attached") or
        p.get("original_host_server_after")!=sha(host) or
        p.get("original_host_owner_after")!=sha(owner) or
        DST.exists() or
        b"m105S1SameOfferCommit_" in owner or
        b"m105Owner.m105PrepareS1SameOriginalOffer(" in host):
        raise RuntimeError("not exact pinned original #175 Host64 C53 S3 PREPARE source")
    newOwner=patch_owner(owner.decode("utf-8"),inl).encode("utf-8")
    newHost=patch_host(host.decode("utf-8")).encode("utf-8")
    DST.write_bytes(raw); OWNER.write_bytes(newOwner);HOST.write_bytes(newHost)
    OUT.write_text(json.dumps({
       "schema":SCHEMA,
       "true_old_0xfffc_UID_and_old_key_captured_only_after_ack":True,
       "real_original_three_Link_Uids_and_current_owned_COM_roots_reverified":True,
       "exact_same_original_new_0xfffd_UID_challenge_s1_prepared":True,
       "fresh_Host_S3_raii_preparation_requires_s1_ready":True,
       "s1_shadow_promote_entrypoint_only_not_called":True,
       "new_S3_DXVK261_global_attach":False,
       "new_0xfffd_80B_Host_ACK":False,
       "real_game":False,"player_zip":False,"fps_proven":False,
       "source_sha256":{
          "original_host_main_before":sha(host),"original_host_main_after":sha(newHost),
          "original_owner_before":sha(owner),"original_owner_after":sha(newOwner),
          "S1_same_Offer_header":sha(raw),"S1_original_owner_methods":sha(inl.encode("utf-8"))
       }
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_M_ACTUAL_ORIGINAL_HOST_S1_SAME_OFFER_THEN_S3_PREPARE_PASS"
          " old_ACK=1 same_0xfffd=1 owner_COM=3 new_S3=0 new_ACK=0 game=0")
if __name__=="__main__":main()

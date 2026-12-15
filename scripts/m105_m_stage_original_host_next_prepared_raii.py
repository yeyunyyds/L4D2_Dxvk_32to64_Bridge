#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M next original Host64 0xfffd: real fresh S3 PREPARE, no install.

Runs AFTER true old Host 0xfffc successful 72B UID, original Link COM
identity & owner root, and #174 full C53 source receipt. Allocates fresh
HostSession, true verified S3 D3D9 owner, and LoanFence transiently only
after original UID/epoch/same actual Host COM module checks. No global
S3 attach/DXVK261 verified receiver, S1 shadow promotion, fresh 80B ACK,
Client32 rearm call, or player ZIP; original new Offer remains S_FALSE.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_real_host_old_ack_uid_next_offer_chronology as prev

ROOT=prev.ROOT
HOST=prev.HOST
OWNER=prev.OWNER
PREV=prev.OUT
SOURCE=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_next_host_prepared_unattached.inl"
OUT=ROOT/"work/m105-m-original-host64-next-s3-prepared-RAII-no-attach.json"
SCHEMA="ldb.m105.m.original-host64-next-s3-prepared-raii-not-installed-v1"
MARK="M105_M_NEXT_ORIGINAL_HOST_S3_PREPARED_ONLY_NO_ACTUAL_ATTACH"

def sha(v):return hashlib.sha256(v).hexdigest()
def one(s,a,b):
    n=s.count(a)
    if n!=1:
        raise ValueError("real C53 Host next-prepared source anchor drift "+a[:100]+" n="+str(n))
    return s.replace(a,b,1)

def patch_owner(s,inl):
    if ("m105PrepareOriginalNextEpochNoAttach(" in s or
        "m105ProbeOriginalNextEpochNoAttach(" in s):
        raise ValueError("original Host PREPARE already applied")
    if (s.count("m105OriginalAuthenticatedOldAckUidForNextOffer()")!=1 or
        s.count("onGenuineOldHostResetAckBuilt(")!=1 or
        s.count("m105InspectOriginalNextOffer(")!=1 or
        s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        s.count("if(acknowledged) {")!=1 or
        s.count("loanFence_.reset();")!=1 or
        s.count("offer.expectedDeviceEpoch!=1u")!=1 or
        "m105OriginalAuthenticatedOldAckUidForNextOffer()" not in s):
        raise ValueError("actual old ACK Host original Owner prior S1/S3 gate incomplete")
    if(inl.count("m105PrepareOriginalNextEpochNoAttach(")!=2 or
       inl.count("m105ProbeOriginalNextEpochNoAttach(")!=1 or
       inl.count("OriginalD3D9S3Device(")!=1 or
       "installRealS3OriginalSession(" in inl or
       "makeAccept(" in inl or
       "onActualNewS3AndDxvkInstalled(" in inl or
       "promoteAttestedShadow(" in inl):
        raise ValueError("next Host precommit must not attach S3/ACK/COM ledger")
    s=one(s,"#include <new>","#include <new>\n#include <utility>")
    s=one(s,"  bool installed()const noexcept {",inl+"\n  bool installed()const noexcept {")
    return s

def patch_host(s):
    if MARK in s:raise ValueError("duplicate original next 0xfffd Host PREPARE stage")
    start="      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    end="      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    if s.count(start)!=1 or s.count(end)!=1:raise ValueError("real original C53 next 0xfffd absent")
    a=s.index(start);b=s.index(end,a+len(start));seg=s[a:b]
    originalDevice="        auto m105Dev=gpD3DDevices.find(m105OldX86Device);"
    originalOwner="        auto& m105Owner=ldb_m105_create_device::originalGameOwner<DeviceBridge>();"
    if (seg.count(originalDevice)!=1 or seg.count(originalOwner)!=1 or
        seg.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        seg.count("m105Owner.receiveOriginalOffer(")!=1 or
        seg.count("m105CurrentThreeOwnedRoots;")!=1 or
        seg.count("m105OldGenuineAckUid")<3):
        raise ValueError("not genuine same original Host64 C53 next 0xfffd COM/ACK chronology")
    seg=one(seg,originalOwner,originalOwner+"\n"+originalDevice)
    seg=one(seg,originalDevice+"\n        ldb_m105_create_device::OriginalAccept m105Accept{};",
        "        ldb_m105_create_device::OriginalAccept m105Accept{};")
    injection=(
      "          // "+MARK+"\n"
      "          // This exact Host currentUID already passed old 0xfffc\n"
      "          // ACK UID < three Link UIDs < new 0xfffd UID, with live\n"
      "          // adopted original root COM maps independently re-checked.\n"
      "          // NEW verified S3 and Host session are only prepared by\n"
      "          // transient RAII: the actual new 0xfffd is still REFUSED.\n"
      "          const bool m105NextS3PrecommitOnly=\n"
      "            m105Dev!=gpD3DDevices.end() && m105Dev->second &&\n"
      "            m105Owner.m105ProbeOriginalNextEpochNoAttach(\n"
      "              m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
      "              m105Dev->second,m105NextInspection,\n"
      "              m105ShadowMetadataValid && m105CurrentThreeOwnedRoots);\n"
      "          if(m105NextS3PrecommitOnly)Logger::info(\n"
      '            "M105_M_NEW_ORIGINAL_HOST_S3_PREPARE_ONLY new_S3=0"\n'
      '            " official_dxvk261_v2=0 S1_promoted=0 new_ACK=0 pixels=0");\n'
    )
    startlog='          Logger::info("M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY result="+'
    seg=one(seg,startlog,injection+startlog)
    s=s[:a]+seg+s[b:]
    if(s.count(MARK)!=1 or
       s.count("m105Owner.m105ProbeOriginalNextEpochNoAttach(")!=1 or
       s.count("m105Owner.receiveOriginalOffer(")!=1 or
       s.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
       s.count("case static_cast<Commands::D3D9Command>(0xfffdu):")!=1 or
       s.count("onActualNewS3AndDxvkInstalled(")!=0):
        raise ValueError("actual original Host new 0xfffd only PREPARE contract drift")
    return s

def main():
    earlier=json.loads(PREV.read_text(encoding="utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    inl=SOURCE.read_text("utf-8").replace("\r\n","\n")
    p=earlier.get("source_sha256",{})
    if (earlier.get("schema")!=prev.SCHEMA or
        not earlier.get("actual_old_0xfffc_Host_72B_Accept_UID_saved_after_real_detach") or
        not earlier.get("actual_new_three_original_Link_UIDs_greater_than_old_Accept_UID") or
        not earlier.get("actual_same_Host64_three_owned_current_COM_roots_required") or
        earlier.get("Host_new_0xfffd_accept_sent") or
        earlier.get("Host_new_S3_dxvk261_installed") or
        p.get("server_main_after")!=sha(host) or
        p.get("original_HostOwner_after")!=sha(owner) or
        b"m105PrepareOriginalNextEpochNoAttach(" in owner or
        b"m105ProbeOriginalNextEpochNoAttach(" in host):
        raise RuntimeError("not exact original C53 #174 Host 0xfffc ACK/COM proof source")
    nextOwner=patch_owner(owner.decode("utf-8"),inl).encode("utf-8")
    nextHost=patch_host(host.decode("utf-8")).encode("utf-8")
    # Everything source-pinned before mutating two disposable Host64 files.
    OWNER.write_bytes(nextOwner);HOST.write_bytes(nextHost)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "true_same_original_fifo_head_and_next_offer_UID":True,
      "old_genuine_Host_0xfffc_72B_ACK_UID_and_S3_detach":True,
      "all_three_new_original_Link_UIDs_and_current_root_COM":True,
      "fresh_S3_DeviceKey_challenge_and_COM_module_prepared":True,
      "fresh_HostSession_and_VerifiedRegistry_and_HostLoanFence_RAII":True,
      "prepared_device_COM_addref_released_without_attach":True,
      "fresh_80B_Host_ACK_built":False,
      "new_Host_S3_DXVK261_V2_globally_attached":False,
      "new_S1_implicit_shadow_ledger_promoted":False,
      "real_game_executed":False,"game_package":False,"fps_proven":False,
      "source_sha256":{
        "original_host_server_before":sha(host),"original_host_server_after":sha(nextHost),
        "original_host_owner_before":sha(owner),"original_host_owner_after":sha(nextOwner),
        "original_prepared_fragment":sha(inl.encode("utf-8"))
      }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_REAL_ORIGINAL_HOST64_FRESH_S3_PREPARED_NO_GLOBAL_ATTACH_PASS"
          " no_new_0xfffd_ACK=1 no_S1_promotion=1 original_Client32_unchanged=1")
if __name__=="__main__":main()

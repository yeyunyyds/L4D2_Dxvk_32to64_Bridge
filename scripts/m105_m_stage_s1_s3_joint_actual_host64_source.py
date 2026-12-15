#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 original C53 S1+S3 *joint* Host64 source stage, default OFF.

Run immediately AFTER M #166 actual Host64 three-Link pointer/UID witness.
Join S3 #167 verified DeviceLost Host Ledger into THAT SAME disposable
original source without moving a canonical source SHA or changing Client32.
No game hooks, no new 0xfffd Host S3/ACK, no implicit COM promotion.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_actual_host64_link_com_uid_witness as s1
import m105_m_stage_actual_s3_lost_ledger_host64_postsource as s3

ROOT=s1.ROOT
SOURCE=s1.HOST
OWNER=s3.OWNER
PREV=s1.OUT
DEST=s3.DEST
VAR=s3.VAR
BASE=s3.BASE
OUT=ROOT/"work/m105-m-actual-original-host64-s1-s3-joint-source.json"
SCHEMA="ldb.m105.m.original-host64-s1-actual-link-uid-and-s3-lost-com-joint-source-v1"

def sha(raw):return hashlib.sha256(raw).hexdigest()

def patch_owner(owner):
    return s3.patch_owner(owner)

def main():
    a=json.loads(PREV.read_text("utf-8"))
    oldHost=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    oldOwner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    tracePath=s1.TRACE
    trace=tracePath.read_bytes().replace(b"\r\n",b"\n")
    originalTrace=s1.SOURCE.read_bytes().replace(b"\r\n",b"\n")
    proof=a.get("source_sha256",{})
    if (a.get("schema")!=s1.SCHEMA or
        a.get("actual_original_C53_host64_Link_cases")!=3 or
        not a.get("actual_original_reader_currentUID_not_frame_counter") or
        not a.get("actual_gpD3DSwapChains_and_gpD3DResources_pointer_equality") or
        a.get("actual_new_original_Host_ACK_sent") or
        a.get("actual_new_original_Host_S3_accepted") or
        proof.get("server_main_after")!=sha(oldHost) or
        proof.get("s1_original_implicit_header")!=sha(trace) or
        trace!=originalTrace or
        oldHost.count(b"m105Trace.onOriginalAttestedShadowLink(")!=3 or
        oldHost.count(b"m105Owner.m105InspectOriginalNextOffer(")!=1 or
        b"postBackendAllThreeLinkComAndUidObservedOnly()" not in oldHost):
        raise RuntimeError("S1 authentic original C53 Link borrowed COM/UID proof missing")
    if (oldOwner.count(b"m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        oldOwner.count(b"tryOneFinalDrainClassified(")!=1 or
        oldOwner.count(b"offer.expectedDeviceEpoch!=1u")!=1 or
        b"m105S3ReallyAlreadyLost" in oldOwner):
        raise RuntimeError("not exact existing original Host old one-way Reset owner")
    replacements={}
    for name,expected in s3.LOCK.items():
        canonical=(BASE/name).read_bytes().replace(b"\r\n",b"\n")
        live=(DEST/name).read_bytes().replace(b"\r\n",b"\n")
        variant=(VAR/name).read_bytes().replace(b"\r\n",b"\n")
        if (live!=canonical or not canonical or variant==canonical or
            s3.blob(variant)!=expected):
            raise RuntimeError("S3 verified DeviceLost changed original C53 Git blob "+name)
        replacements[name]=(live,variant)
    newOwner=patch_owner(oldOwner.decode("utf-8")).encode("utf-8")
    if (newOwner.count(b"s3_->canReconcileOriginalHostLostLedger()")!=1 or
        newOwner.count(b"session_->reconcileAlreadyLostOriginalHostRegistrations(")!=1 or
        newOwner.count(b"session_->revokeOriginalHostRegistrations(true,true)")!=1 or
        newOwner.count(b"m105InspectOriginalNextOffer(")!=1):
        raise RuntimeError("old exact S3 lost COM reconciliation not in original Host Owner")
    # All witnesses validated before ANY prepared-source mutation.
    for name,(_,new) in replacements.items():
        (DEST/name).write_bytes(new)
    OWNER.write_bytes(newOwner)
    out={
      "schema":SCHEMA,
      "real_original_c53_host64_and_client32_same_source":True,
      "S1_real_original_three_Link_COM_pointers_and_FIFO_UID":True,
      "S1_new_implicit_shadow_remains_unverified":True,
      "S3_own_verified_deviceLost_ledger_native_recovery":True,
      "S3_original_Host_endpoint_identity_retained_through_detach":True,
      "C53_original_canonical_Git_blobs_unmodified":True,
      "real_original_0xfffc_UID_source_stop_loans_still_required":True,
      "new_0xfffd_Host_S3_installed":False,
      "new_0xfffd_Host_ACK_sent":False,
      "new_0xfffd_client_game_caller":False,
      "game_run":False,"new_mode12_draw_proven":False,"fps_proven":False,
      "source_sha256":{
        "real_original_host64_main_with_s1_com_uid":sha(oldHost),
        "real_original_s1_shadow_header":sha(trace),
        "real_original_host64_owner_before":sha(oldOwner),
        "real_original_host64_owner_after":sha(newOwner),
        "real_s3_overlays":{
          name:{"canonical":sha(original),"actual_poststage":sha(variant)}
          for name,(original,variant) in replacements.items()
        }
      }
    }
    OUT.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_M_ACTUAL_C53_S1_S3_JOINT_HOST64_SOURCE_PASS"
          " three_real_Link_COM_UID=1 S3_DeviceLost_ledger=1"
          " pinned_C53=1 new_0xfffd_ACK=0 new_S3=0 game=0")
if __name__=="__main__":main()

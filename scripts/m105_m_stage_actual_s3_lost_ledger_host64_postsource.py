#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M + S3 #163: source-locked ACTUAL original Host64 DeviceLost Ledger
reconciliation staged strictly AFTER all pinned original preparers and M #164.

The canonical files stay byte-for-byte unchanged so original NVIDIA C53
source import Git blobs and M100/Client32 remain pinned. Only the disposable
prepared Host64's registry, S3 and actual original Reset one-way finalizer
gain S3's independently native-tested already-lost COM reconciliation.
No simulated 'D3DERR_DEVICELOST' or guessed x86 wire proof can authorize it.
"""
from pathlib import Path
import hashlib
import json
import m105_m_stage_real_host64_next_offer_readonly_preflight as before

ROOT=before.ROOT
HOST=before.HOST
OWNER=before.OWNER
PREV=before.OUT
DEST=before.DEST.parent
BASE=ROOT/"experiments/ipc-3.0/direct-span"
VAR=BASE/"m105_s3_lost_overlay"
OUT=ROOT/"work/m105-m-original-host64-s3-lost-ledger-poststage-witness.json"
SCHEMA="ldb.m105.m.actual-original-host64-s3-lost-ledger-verified-poststage-v1"
LOCK={
  "m102_registry.cpp":"d47e080a8168cee34ed57d2bd0fa44f96e2c2fe5",
  "m102_registry.h":"3e60aa01b23cb6d9ee6029de49b237d949151f24",
  "m102_verified_device.h":"3df92407f1d2652edc9b4be3fd55e96142445746",
  "m105_host_source_lifecycle_receipts.h":"2a9f951b5724d3bb32e5fb38c2f4a4b3a2386f0b",
  "m105_original_host_session_bundle.h":"8f4dd5ae1a594c7dae248dfdcfd2abf39866983f",
  "m105_original_s3_device_binding.h":"08490fa860661da4718f7ac183121c3cb018fde0",
}
OLD=("         const auto revoke=session_->revokeOriginalHostRegistrations(\n"
     "             true,true);")
NEW=(
  "         // Exact installed S3 real deviceLost, NOT an x86 HRESULT.\n"
  "         // Preserve the single owned original 0xfffc + STOP/Pool gate.\n"
  "         const bool m105S3ReallyAlreadyLost=\n"
  "             s3_->canReconcileOriginalHostLostLedger();\n"
  "         const auto revoke=m105S3ReallyAlreadyLost ?\n"
  "             session_->reconcileAlreadyLostOriginalHostRegistrations(\n"
  "                 true,true,m105S3ReallyAlreadyLost) :\n"
  "             session_->revokeOriginalHostRegistrations(true,true);")

def sha(raw):return hashlib.sha256(raw).hexdigest()
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\\0"+raw).hexdigest()
def once(s,old,new):
    n=s.count(old)
    if n!=1:raise ValueError("actual poststage Host S3 old COM finalizer anchor drift n=%d"%(n,))
    return s.replace(old,new,1)

def patch_owner(s):
    if "m105S3ReallyAlreadyLost" in s:raise ValueError("duplicate actual S3 Host finalizer import")
    if (s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        s.count("m105Owner.m105InspectOriginalNextOffer(")!=0 or
        s.count("m105InspectOriginalNextOffer(")!=1 or
        s.count("tryOneFinalDrainClassified(")!=1 or
        s.count("detachAfterRealDrain(request.nextEpoch,true,true)")!=1 or
        s.count("if(revoke==Revoke::Indeterminate)")!=1):
        raise ValueError("actual original Host64 postReset/0xfffc finalizer provenance changed")
    out=once(s,OLD,NEW)
    if(out.count("m105S3ReallyAlreadyLost")!=3 or
       out.count("reconcileAlreadyLostOriginalHostRegistrations(")!=1):
        raise ValueError("Host original exact DeviceLost reconciliation patch incomplete")
    return out

def main():
    witness=json.loads(PREV.read_text("utf-8"))
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    if(witness.get("schema")!=before.SCHEMA or
       witness.get("new_original_0xfffd_accept_response_built") or
       witness.get("new_original_host_S3_and_dxvk261_bind_executed") or
       witness.get("source_sha256",{}).get("original_owner_after")!=sha(owner) or
       witness.get("source_sha256",{}).get("original_host64_after")!=sha(host)):
        raise RuntimeError("not exact original #164 Host64 prepared source after old Reset")
    replacements={}
    for name,expected in LOCK.items():
        changed=(VAR/name).read_bytes().replace(b"\r\n",b"\n")
        canonical=(BASE/name).read_bytes().replace(b"\r\n",b"\n")
        installed=(DEST/name).read_bytes().replace(b"\r\n",b"\n")
        if(blob(changed)!=expected or installed!=canonical or
           changed==canonical):
            raise RuntimeError("original pinned S3 provenance changed before poststage "+name)
        replacements[name]=(installed,changed)
    changedOwner=patch_owner(owner.decode("utf-8")).encode("utf-8")
    # Every file/owner check must complete before changing one prepared tree.
    for name,(_,new) in replacements.items():
        (DEST/name).write_bytes(new)
    OWNER.write_bytes(changedOwner)
    OUT.write_text(json.dumps({
       "schema":SCHEMA,
       "actual_original_host64_oneway_old_S3_lost_reconciliation":True,
       "same_original_old_0xfffc_UID_and_source_stop_required":True,
       "true_verified_registry_deviceLost_and_pins_release_required":True,
       "original_host_endpoint_identity_preserved_for_detach":True,
       "original_C53_canonical_pinned_headers_unchanged":True,
       "new_postreset_0xfffd_host_accept_enabled":False,
       "new_S1_shadow_COM_promoted":False,
       "real_game_executed":False,"player_package":False,"fps_proven":False,
       "actual_source_sha256":{
          "original_host_cpp_unchanged":sha(host),
          "actual_owner_before":sha(owner),"actual_owner_after":sha(changedOwner),
          "s3_poststage":{
             name:{"original":sha(old),"already_lost":sha(new)}
             for name,(old,new) in replacements.items()
          }
       }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_ACTUAL_C53_HOST64_S3_VERIFIED_DEVICELOST_POSTSTAGE_PASS"
          " old_0xfffc_owned=1 verify_native_lost=1"
          " raw_canonical_pins_unchanged=1 no_new_ack=1 game=0")
if __name__=="__main__":main()

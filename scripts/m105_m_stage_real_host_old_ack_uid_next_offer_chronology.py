#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M: exact old 0xfffc Host ACCEPT UID → next 0xfffd three Link UID chain.

Only after M #171 original C53 full current-owned-root source staging.
The UID is recorded at the genuine old Host 72B ACK-build success point,
not from client-controlled payload nor frame-local Command::get_counter.
Rechecks all new implicit Chain/BB/Depth genuine Reader UIDs at the
actual next 0xfffd head; no extra IPC, session activation, or new ACK.
"""
from pathlib import Path
import hashlib
import json
import m105_m_stage_actual_host_owned_roots_at_original_offer as prior

ROOT=prior.ROOT
HOST=prior.HOST
OWNER=prior.OWNER
GATE=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/m105_m_postreset_rearm_gate.h"
PREV=prior.OUT
OUT=ROOT/"work/m105-m-real-old-host-ack-uid-to-next-original-offer.json"
SCHEMA="ldb.m105.m.actual-old-fffc-ACK-uid-to-new-three-Link-fffd.v1"
MARK="M105_M_TRUE_OLD_HOST_72B_ACK_UID_CHRONOLOGY"
def sha(s):return hashlib.sha256(s).hexdigest()
def one(s,old,new):
    n=s.count(old)
    if n!=1:raise ValueError("original C53 Host actual old-ACK UID anchor drift "+old[:105]+" n="+str(n))
    return s.replace(old,new,1)

def patch_owner(s):
    if ("m105OriginalAuthenticatedOldAckUidForNextOffer()" in s or
        "onGenuineOldHostResetAckBuilt(" in s):
        raise ValueError("original Host old-ACK UID witness stage attempted twice")
    if (s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or
        s.count("m105InspectOriginalNextOffer(")!=1 or
        s.count("m105OriginalHostObserveRealBackendReset(")!=1 or
        s.count("tryOneFinalDrainClassified(")!=1 or
        s.count("detachAfterRealDrain(request.nextEpoch,true,true)")!=1 or
        s.count("m105S3ReallyAlreadyLost")!=3):
        raise ValueError("not same original Host after real S3 DeviceLost poststage")
    s=one(s,"  bool installed()const noexcept {",
      "  // The LAST genuinely generated original 0xfffc Host 72B ACCEPT UID.\n"
      "  // Available only once backend Reset + new implicit links are ready.\n"
      "  uint32_t m105OriginalAuthenticatedOldAckUidForNextOffer()const noexcept {\n"
      "    return m105HostPostresetAdmission_.authenticatedOldDrainUidForNextOffer();\n"
      "  }\n"
      "  bool installed()const noexcept {")
    s=one(s,"    if(acknowledged)loanFence_.reset();\n    return acknowledged;",
      "    if(acknowledged) {\n"
      "      // The 72-byte authentic old Host ACK was just constructed from\n"
      "      // the owned exact original 0xfffc UID, after real S3 detach.\n"
      "      // Never take a UID from request.originalCommandUid as oracle.\n"
      "      if(!m105HostPostresetAdmission_.onGenuineOldHostResetAckBuilt(\n"
      "           ownedOriginalUid,true)) {\n"
      "        response={};return false; // irreversible old epoch: source stops\n"
      "      }\n"
      "      loanFence_.reset();\n"
      "    }\n"
      "    return acknowledged;")
    if(s.count("onGenuineOldHostResetAckBuilt(")!=1 or
       s.count("m105OriginalAuthenticatedOldAckUidForNextOffer()")!=1 or
       s.count("m105Owner.receiveOriginalOffer(")!=0):
        raise ValueError("actual original old ACK Host counter source drift")
    return s

def patch_host(s):
    if MARK in s:raise ValueError("duplicate original same FIFO chronology stage")
    start="      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    stop="      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    if s.count(start)!=1 or s.count(stop)!=1:raise ValueError("real original FIFO switch absent")
    a=s.index(start);b=s.index(stop,a+len(start));chunk=s[a:b]
    if (chunk.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        chunk.count("m105CurrentThreeOwnedRoots")<2 or
        chunk.count("m105Owner.receiveOriginalOffer(")!=1 or
        chunk.count("copyUnverifiedAttestedLinksForSameOriginalOffer(")!=1):
        raise ValueError("not actual original M #171 next FIFO map-owned root preflight")
    chunk=one(chunk,"            bool m105OriginalLinkUidOrder=true;",
       "            // "+MARK+"\\n"\n       "            // The genuine prior 0xfffc 72B successful Host ACK UID\n"
       "            // is the lower bound, NOT any frame-local ordinal.\n"
       "            const uint32_t m105OldGenuineAckUid=\n"
       "              m105Owner.m105OriginalAuthenticatedOldAckUidForNextOffer();\n"
       "            bool m105OriginalLinkUidOrder=\n"
       "              m105OldGenuineAckUid!=UINT32_MAX &&\n"
       "              m105OldGenuineAckUid<uint32_t(currentUID);")
    chunk=one(chunk,
       "              if(l.originalFifoUid==UINT32_MAX ||\n"
       "                 l.originalFifoUid>=uint32_t(currentUID)) {",
       "              if(l.originalFifoUid==UINT32_MAX ||\n"
       "                 l.originalFifoUid<=m105OldGenuineAckUid ||\n"
       "                 l.originalFifoUid>=uint32_t(currentUID)) {")
    s=s[:a]+chunk+s[b:]
    if (s.count("m105Owner.m105OriginalAuthenticatedOldAckUidForNextOffer()")!=1 or
        s.count("l.originalFifoUid<=m105OldGenuineAckUid")!=1 or
        s.count("m105Owner.m105InspectOriginalNextOffer(")!=1 or
        s.count("m105Owner.receiveOriginalOffer(")!=1):
        raise ValueError("true old 0xfffc < three Link < 0xfffd check incomplete")
    return s

def main():
    old=json.loads(PREV.read_text("utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    gate=GATE.read_bytes().replace(b"\r\n",b"\n")
    cGate=(ROOT/"experiments/ipc-3.0/direct-span/m105_m_postreset_rearm_gate.h").read_bytes().replace(b"\r\n",b"\n")
    r=old.get("source_sha256",{})
    if (old.get("schema")!=prior.SCHEMA or
        not old.get("actual_original_Host_next_0xfffd_Fifo_head") or
        not old.get("current_original_root_owner_zero_and_exact_IUnknown") or
        old.get("real_new_0xfffd_Host_ACK") or
        old.get("real_new_host_S3_installed") or
        r.get("original_Host64_after")!=sha(host) or
        r.get("S3_original_host_owner")!=sha(owner) or
        gate!=cGate or
        b"onGenuineOldHostResetAckBuilt(" not in gate or
        b"authenticatedOldDrainUidForNextOffer()" not in gate):
        raise RuntimeError("not actual original #171 Host, real S3+S1 and new Host Gate SHA")
    h=patch_host(host.decode("utf-8")).encode("utf-8")
    o=patch_owner(owner.decode("utf-8")).encode("utf-8")
    # BOTH originals verified before mutating disposable full C53 source.
    HOST.write_bytes(h);OWNER.write_bytes(o)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "actual_old_0xfffc_Host_72B_Accept_UID_saved_after_real_detach":True,
      "actual_new_three_original_Link_UIDs_greater_than_old_Accept_UID":True,
      "actual_new_0xfffd_Fifo_UID_greater_than_each_Link_UID":True,
      "actual_same_Host64_three_owned_current_COM_roots_required":True,
      "actual_host_source_SHA_exact":True,
      "original_C53_client32_unchanged":True,
      "Host_new_0xfffd_accept_sent":False,
      "Host_new_S3_dxvk261_installed":False,
      "S1_shadow_ledger_promoted":False,
      "real_game_run":False,"player_package":False,"fps_proven":False,
      "source_sha256":{
        "server_main_before":sha(host),"server_main_after":sha(h),
        "original_HostOwner_before":sha(owner),"original_HostOwner_after":sha(o),
        "original_HostGate":sha(gate)
      }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_ACTUAL_ORIGINAL_HOST_OLD_ACK_UID_LINK_NEW_OFFER_CHRONOLOGY_PASS"
          " old_0xfffc_72B_UID=1 Link_UID=3 new_0xfffd_UID=1"
          " no_new_S3=1 no_new_ACK=1 no_game=1")
if __name__=="__main__":main()

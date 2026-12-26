#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Post-#171 disposable original Host source adapter. Captures actual old
drain UID and prepares a same-head promotion ticket. The final promote
entrypoint is deliberately not called until M installs the new S3/DXVK.
No new ACK, COM calls, original queue, or game activation."""
import hashlib
import json
import m105_m_stage_actual_host_owned_roots_at_original_offer as prev

ROOT=prev.ROOT
HOST=prev.HOST
OWNER=prev.OWNER
SRC=ROOT/"experiments/ipc-3.0/direct-span/s1_m105_same_offer_shadow_commit.h"
DEST=prev.DEST.parent/SRC.name
OUT=ROOT/"work/s1-m105-same-offer-shadow-commit.json"
SCHEMA="ldb.s1.m105.original-host-same-offer-shadow-commit-prepared-v1"
MARK="S1_M105_ORIGINAL_HOST_SAME_OFFER_SHADOW_PREPARE_ONLY"

def sha(b):return hashlib.sha256(b).hexdigest()
def one(s,a,b):
    if s.count(a)!=1:raise ValueError("same Offer source anchor drift: "+a[:90])
    return s.replace(a,b,1)

def patch_owner(s):
    if "m105S1SameOfferCommit_" in s:raise ValueError("duplicate S1 stage")
    s=one(s,'#include "m105_m_original_host_next_offer_preflight.h"',
          '#include "m105_m_original_host_next_offer_preflight.h"\n'
          '#include "s1_m105_same_offer_shadow_commit.h"')
    s=one(s,"  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};",
          "  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};\n"
          "  s1_m105_same_offer::Commit m105S1SameOfferCommit_{};")
    # Only actual completed original drain, after response construction.
    anchor="    if(acknowledged)loanFence_.reset();"
    if s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")!=1 or \
       s.index("m105HostPostresetAdmission_.onRealHostOldEpochDetached(")>s.index(anchor):
        raise ValueError("actual old Host detach path missing")
    s=one(s,anchor,
          "    if(acknowledged){\n"
          "      (void)m105S1SameOfferCommit_.recordCompletedDrain(m105Old,ownedOriginalUid);\n"
          "      loanFence_.reset();\n"
          "    }")
    methods=(
      "  template<class ChainMap,class SurfaceMap,class Owned>\n"
      "  s1_m105_same_offer::Result m105PrepareS1SameOffer(\n"
      "      const s1_m105_actual_implicit::ActualHostReaderTrace& trace,\n"
      "      const OriginalOffer& offer,uint32_t uid,uint32_t source,\n"
      "      const ldb_m105_next_host_offer::Observation& inspection,\n"
      "      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {\n"
      "    return m105S1SameOfferCommit_.prepare(m105HostPostresetAdmission_,\n"
      "      trace,offer,uid,source,inspection,chains,surfaces,owned);\n"
      "  }\n"
      "  // M: call only after the real new S3/DXVK install, before ACK/gate Live.\n"
      "  template<class ChainMap,class SurfaceMap,class Owned>\n"
      "  s1_m105_same_offer::Result m105PromoteS1SameOffer(\n"
      "      s1_m105_actual_implicit::ActualHostReaderTrace& trace,\n"
      "      const OriginalOffer& offer,uint32_t uid,uint32_t source,\n"
      "      ldb_m105_postreset::Key installedNewKey,bool actualVerifiedAttach,\n"
      "      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {\n"
      "    return m105S1SameOfferCommit_.promote(m105HostPostresetAdmission_,\n"
      "      trace,offer,uid,source,installedNewKey,actualVerifiedAttach,chains,surfaces,owned);\n"
      "  }\n")
    return one(s,"  bool installed()const noexcept {",methods+"  bool installed()const noexcept {")

def patch_host(s):
    if MARK in s or s.count(prev.MARK)!=0:
        # prev.MARK identifies the staging contract, not a runtime log.
        raise ValueError("duplicate or unexpected root stage marker")
    a=s.index("      case static_cast<Commands::D3D9Command>(0xfffdu):\n")
    b=s.index("      case static_cast<Commands::D3D9Command>(0xfffcu):\n",a)
    block=s[a:b]
    if block.count("m105CurrentThreeOwnedRoots;")!=1 or \
       block.count("m105Owner.m105InspectOriginalNextOffer(")!=1:
        raise ValueError("not #171 same original Offer head")
    anchor='          Logger::info("M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY result="+'
    addition=(
       "          if(m105NextInspection.onlyReadOnlyCandidate) {\n"
       "            const auto s1SameOffer=m105Owner.m105PrepareS1SameOffer(\n"
       "              m105Shadow,m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
       "              m105NextInspection,gpD3DSwapChains,gpD3DResources,gSwapchainReferences);\n"
       "            Logger::info(\""+MARK+" result=\"+\n"
       "              std::to_string(uint32_t(s1SameOffer))+\" fresh_ACK=0 new_S3=0 promoted=0\");\n"
       "          }\n")
    block=one(block,anchor,addition+anchor)
    return s[:a]+block+s[b:]

def main():
    prior=json.loads(prev.OUT.read_text("utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    hashes=prior.get("source_sha256",{})
    if (prior.get("schema")!=prev.SCHEMA or prior.get("real_new_0xfffd_Host_ACK") or
        prior.get("real_new_host_S3_installed") or
        hashes.get("original_Host64_after")!=sha(host) or
        hashes.get("S3_original_host_owner")!=sha(owner) or DEST.exists()):
        raise RuntimeError("not the exact #171 prepared original Host source")
    newHost=patch_host(host.decode("utf-8")).encode("utf-8")
    newOwner=patch_owner(owner.decode("utf-8")).encode("utf-8")
    header=SRC.read_bytes().replace(b"\r\n",b"\n")
    DEST.write_bytes(header);HOST.write_bytes(newHost);OWNER.write_bytes(newOwner)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,"actual_old_drain_uid_receipt":True,
        "actual_original_offer_prepare_source":True,
        "promotion_entrypoint_available_not_called":True,
        "new_S3_installed":False,"new_ACK_sent":False,"game":False,
        "source_sha256":{"host_before":sha(host),"host_after":sha(newHost),
            "owner_before":sha(owner),"owner_after":sha(newOwner),"header":sha(header)}
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("S1_M105_SAME_ORIGINAL_OFFER_SHADOW_PREPARE_STAGED_PASS new_S3=0 new_ACK=0 game=0")
if __name__=="__main__":main()

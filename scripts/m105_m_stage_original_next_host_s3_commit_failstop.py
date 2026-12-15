#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 M original Host next 0xfffd S3 COMMIT + fail-stop guard.

AFTER #176 original S1 same-Offer PREPARE and fresh S3 temporary PREPARE,
stage a genuine SECOND original Host64 Endpoint install/COM ledger promotion
and new exact 80B Host ACK only under explicit x64 lab compile macro.
No new IPC, default disabled, x86 actual Reset caller remains UNCALLED.
All failure after any attempted global S3 installation MUST preserve COM
owners and make original x86 verifier STOP; never legacy S_FALSE.
"""
import hashlib
import json
from pathlib import Path
import m105_m_stage_original_s1_same_offer_before_fresh_s3 as prior

ROOT=prior.ROOT
HOST=prior.HOST
OWNER=prior.OWNER
PREV=prior.OUT
SOURCE=ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_next_host_real_commit_failstop.inl"
OUT=ROOT/"work/m105-m-original-Host64-next-fffd-actual-commit-gated-failstop.json"
SCHEMA="ldb.m105.m.original-next-host64-s3-dxvk-S1-commit-80B-failstop-lab.v1"
MARK="M105_M_ORIGINAL_NEXT_HOST64_REAL_COMMIT_FAILSTOP_LAB_ONLY"
LAB="LDB_M105_NEXT_ORIGINAL_HOST_COMMIT_LAB"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def one(s,old,new):
    n=s.count(old)
    if n!=1:raise ValueError("original Host next epoch global commit source drift "+old[:90]+" n="+str(n))
    return s.replace(old,new,1)

def patch_owner(s,fragment):
    if("m105CommitOriginalNextEpochAtSameOffer(" in s or
       "m105NewOriginalHostTerminal_" in s):
        raise ValueError("original Host global COMMIT already staged")
    required={
      "m105PrepareS1SameOriginalOffer(":1,
      "m105PromoteS1SameOriginalOffer(":1,
      "m105S1SameOfferCommit_.recordCompletedDrain(":1,
      "m105PrepareOriginalNextEpochNoAttach(":2,
      "m105ProbeOriginalNextEpochNoAttach(":1,
      "m105HostPostresetAdmission_.onRealHostOldEpochDetached(":1,
      "m105OriginalAuthenticatedOldAckUidForNextOffer()":1,
      "m105S3ReallyAlreadyLost":3,
      "bool consumeOriginalHeadWithLoanFence()":1,
      "bool receiveOriginalResetDrain(":1,
    }
    if any(s.count(k)!=v for k,v in required.items()):
        raise ValueError("actual S1 and S3 same Host64 source not exactly #176")
    if (fragment.count("m105CommitOriginalNextEpochAtSameOffer(")!=1 or
        fragment.count("installRealS3OriginalSession(")!=1 or
        fragment.count("m105PromoteS1SameOriginalOffer(")!=1 or
        fragment.count("onActualNewS3AndDxvkInstalled(")!=1 or
        fragment.count("makeAccept(")!=1 or
        fragment.count("m105NewOriginalHostTerminal_=true;")!=3 or
        "receiveOriginalOffer(" in fragment):
        raise ValueError("new original Host S3 COMMIT must preserve failstop and origin")
    s=one(s,"  uint32_t installedOriginalX86DeviceHandle_=0;",
      "  uint32_t installedOriginalX86DeviceHandle_=0;\n"
      "  // Never destroy the installed S3 Owner after any uncertain global\n"
      "  // attach/promotion; stop ALL future V2 and Reset traffic.\n"
      "  bool m105NewOriginalHostTerminal_=false;")
    s=one(s,"  bool installed()const noexcept {",
      fragment+"\n  bool installed()const noexcept {")
    # The Host reader still owns the same original DeviceBridge FIFO.
    # An irreversible new-epoch failure forbids any subsequent V2 borrow.
    s=one(s,
      "  bool consumeOriginalHeadWithLoanFence() {",
      "  bool consumeOriginalHeadWithLoanFence() {\n"
      "    if(m105NewOriginalHostTerminal_)return false;")
    s=one(s,
      "    response={};\n    if(!installed() || !authenticOriginalQueueHeadOwned ||",
      "    response={};\n    if(m105NewOriginalHostTerminal_)return false;\n"
      "    if(!installed() || !authenticOriginalQueueHeadOwned ||")
    return s

def patch_host(s):
    if MARK in s:raise ValueError("duplicate next original Host global COMMIT stage")
    start="      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
    end="      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    if s.count(start)!=1 or s.count(end)!=1:
        raise ValueError("actual original Host real 0xfffd + 0xfffc case drift")
    a=s.index(start);b=s.index(end,a+len(start));block=s[a:b]
    expected={
      "m105Owner.m105InspectOriginalNextOffer(":1,
      "m105Owner.m105PrepareS1SameOriginalOffer(":1,
      "m105Owner.m105ProbeOriginalNextEpochNoAttach(":1,
      "m105Owner.receiveOriginalOffer(":1,
      "m105CurrentThreeOwnedRoots;":1,
      "m105NextS3PrecommitOnly":2,
      "m105S1SameOfferReady":2,
    }
    if any(block.count(k)!=v for k,v in expected.items()):
        raise ValueError("not true original #176 Host same-Offer-prepared before S3 case")
    # First, protect the ENTIRE original 0xfffd case, even if subsequent
    # S1/COM preflight would skip the global COMMIT call. A previous terminal
    # or already-installed S3 owner MUST NEVER reach the old legacy S_FALSE.
    # Emit one invalid fixed-size 80B original ACK and stop the reader.
    # This branch adds no packet, COM call, or success-path IPC; LAB only.
    owner_anchor=(
      "        auto& m105Owner=ldb_m105_create_device::"
      "originalGameOwner<DeviceBridge>();\n"
    )
    repeat_guard=(
      "#if defined("+LAB+") && "+LAB+"\n"
      "        if(m105Owner.m105NewOriginalHostTerminal() ||\n"
      "           m105Owner.installed()) {\n"
      "          ServerMessage response(Commands::Bridge_Response,currentUID);\n"
      "          response.send_data(HRESULT(S_OK));\n"
      "          ldb_m105_create_device::OriginalAccept invalid{};\n"
      "          invalid.magic=0;invalid.hostSessionNonce=0;\n"
      "          response.send_data(uint32_t(sizeof(invalid)),&invalid);\n"
      "          Logger::info(\"M105_S3_REPEAT_OR_TERMINAL_OFFER_FAILSTOP\"\n"
      "            \" original_fifo_uid=\"+std::to_string(uint32_t(currentUID))+\n"
      "            \" poison_x86=1 no_legacy=1 no_new_S3=1\");\n"
      "          done=true; // never re-enter installed original Host owner\n"
      "          break;\n"
      "        }\n"
      "#endif\n"
    )
    block=one(block,owner_anchor,owner_anchor+repeat_guard)
    # The exact second Offer has already passed independent original UID
    # source, COM/owner map, S1 ticket, and transient verified Host COM check.
    # One *separate compile-time* switch enables irreversible commit work:
    # not enabled in shipped config, not used for game tests yet.
    insert=(
      "#if defined("+LAB+") && "+LAB+"\n"
      "          // "+MARK+"\n"
      "          if(m105NextS3PrecommitOnly && m105S1SameOfferReady &&\n"
      "             m105ShadowMetadataValid && m105CurrentThreeOwnedRoots) {\n"
      "            ldb_m105_create_device::OriginalAccept nextAck{};\n"
      "            const auto nextOutcome=m105Owner.m105CommitOriginalNextEpochAtSameOffer(\n"
      "              m105Offer,uint32_t(currentUID),m105OldX86Device,\n"
      "              m105Dev->second,m105NextInspection,\n"
      "              m105ShadowMetadataValid && m105CurrentThreeOwnedRoots,\n"
      "              m105S1SameOfferReady,\n"
      "              s1_m105_actual_implicit::originalReaderTrace(),\n"
      "              gpD3DSwapChains,gpD3DResources,gSwapchainReferences,\n"
      "              nextAck);\n"
      "            using NewOutcome=ldb_m105_create_device::\n"
      "              OriginalHostCreateDeviceOwner<DeviceBridge>::M105NextOriginalHostOutcome;\n"
      "            const bool committed=nextOutcome==NewOutcome::Committed;\n"
      "            const bool uncertain=nextOutcome==NewOutcome::StopAfterMutation;\n"
      "            {\n"
      "              ServerMessage response(Commands::Bridge_Response,currentUID);\n"
      "              // If any global COM/S3 installation may have happened,\n"
      "              // SEND S_OK + INVALID 80B to STOP x86 verification;\n"
      "              // NEVER produce S_FALSE and NEVER resume old scalar.\n"
      "              response.send_data(HRESULT(committed || uncertain?S_OK:S_FALSE));\n"
      "              if(committed)response.send_data(uint32_t(sizeof(nextAck)),&nextAck);\n"
      "              else if(uncertain) {\n"
      "                ldb_m105_create_device::OriginalAccept invalid{};\n"
      "                invalid.magic=0;invalid.hostSessionNonce=0;\n"
      "                response.send_data(uint32_t(sizeof(invalid)),&invalid);\n"
      "              }\n"
      "            }\n"
      "            if(uncertain) {\n"
      "              Logger::info(\"M105_M_NEXT_HOST_COMMIT_TERMINAL\"\n"
      "               \" original_fifo_uid=\"+std::to_string(uint32_t(currentUID))+\n"
      "               \" poison_x86=1 no_legacy=1 pixels=0\");\n"
      "              done=true; // retain static Host COM/S3 owner until shutdown\n"
      "            }\n"
      "            break; // one exact original FIFO response, never initial offer\n"
      "          }\n"
      "#endif\n")
    anchor='          if(m105NextS3PrecommitOnly)Logger::info('
    block=one(block,anchor,insert+anchor)
    s=s[:a]+block+s[b:]
    if (s.count(MARK)!=1 or
        s.count("M105_S3_REPEAT_OR_TERMINAL_OFFER_FAILSTOP")!=1 or
        s.count("m105Owner.m105CommitOriginalNextEpochAtSameOffer(")!=1 or
        s.count("invalid.magic=0;invalid.hostSessionNonce=0;")!=2 or
        s.count("m105Owner.receiveOriginalOffer(")!=1 or
        s.count("ServerMessage response(Commands::Bridge_Response,currentUID)")<1 or
        s.count("case static_cast<Commands::D3D9Command>(0xfffdu):")!=1):
        raise ValueError("one real original Host second 0xfffd terminal ACK branch incomplete")
    return s

def main():
    previous=json.loads(PREV.read_text("utf-8"))
    host=HOST.read_bytes().replace(b"\r\n",b"\n")
    owner=OWNER.read_bytes().replace(b"\r\n",b"\n")
    fragment=SOURCE.read_text("utf-8").replace("\r\n","\n")
    w=previous.get("source_sha256",{})
    if (previous.get("schema")!=prior.SCHEMA or
        not previous.get("exact_same_original_new_0xfffd_UID_challenge_s1_prepared") or
        not previous.get("fresh_Host_S3_raii_preparation_requires_s1_ready") or
        not previous.get("s1_shadow_promote_entrypoint_only_not_called") or
        previous.get("new_0xfffd_80B_Host_ACK") or
        previous.get("new_S3_DXVK261_global_attach") or
        w.get("original_host_main_after")!=sha(host) or
        w.get("original_owner_after")!=sha(owner) or
        b"m105CommitOriginalNextEpochAtSameOffer(" in owner):
        raise RuntimeError("not the actual #176 original C53 same Offer + S3 RAII source")
    newOwner=patch_owner(owner.decode("utf-8"),fragment).encode("utf-8")
    newHost=patch_host(host.decode("utf-8")).encode("utf-8")
    OWNER.write_bytes(newOwner);HOST.write_bytes(newHost)
    OUT.write_text(json.dumps({
      "schema":SCHEMA,
      "original_next_0xfffd_fresh_S3_new_HostSession_global_install_source":True,
      "original_next_0xfffd_actual_official_DXVK261_V2_attach_called":True,
      "S1_same_Offer_transactional_shadow_promotion_called_after_S3":True,
      "original_80B_verified_new_Host_ACK_only_after_COMMIT":True,
      "post_global_install_failure_Host_retains_COM_and_poison_x86":True,
      "original_0xfffd_HEAD_single_UID_correlated_Response_only":True,
      "actual_source_compiled_with_explicit_experimental_LAB_macro":True,
      "shipped_default_macro_OFF":True,
      "actual_x86_second_reoffer_game_reset_called":False,
      "actual_game_executed":False,"new_game_V2_draw_proven":False,
      "fps_or_moving_pixels_proven":False,
      "source_sha256":{
        "real_original_server_before":sha(host),"real_original_server_after":sha(newHost),
        "real_original_host_owner_before":sha(owner),
        "real_original_host_owner_after":sha(newOwner),
        "next_commit_fragment":sha(fragment.encode("utf-8"))
      }
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_M_REAL_ORIGINAL_HOST64_FRESH_S3_S1_COMMIT_80B_SOURCE_STAGED"
          " 64bit_Origin=1 only_LAB_macro=1 failstop=1 game=0")
if __name__=="__main__":main()

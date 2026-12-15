#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original C53 Client32 Reset and ResetEx new 0xfffd lab callsites.

Run after M #162 genuine next original 0xfffd sender is staged/ODR-used
and after the existing original UID72 old Host 0xfffc authenticated ACK,
backend Reset successful Writer-open, real implicit new Chain/BB/Depth
Link commands and ClientRearmGate::ImplicitReady.

Independent compile-only LAB flag (OFF in shipped default) invokes exact
one real original DeviceBridge 0xfffd sender after local implicit Ready and
before resetState.complete publishes success. Every refusal/timeout/bad
UID/challenge/Host ACK/new source fence/invalid Mode1/2 config stops device.
No legacy replay; no new IPC; no synthetic Host or new D3D9 device.
"""
from pathlib import Path
import hashlib
import json
import m105_m_stage_actual_client32_next_fffd_sender as prior

ROOT=prior.ROOT
CLIENT=prior.CLIENT
PREV=prior.OUT
SOURCE=prior.SENDER
OUT=ROOT/"work/m105-m-real-client32-reset-resetex-next-fffd-lab-callsite.json"
SCHEMA="ldb.m105.m.original-C53-Client32-Reset-ResetEx-real-next-fffd-lab-gated.v1"
LAB="LDB_M105_NEXT_ORIGINAL_CLIENT_REOFFER_LAB"
MARK="M105_M_REAL_CLIENT32_POSTRESET_NEXT_FFFD_CALLED_EXPLICIT_LAB"
LOCAL_READY_END='          " new_original_offer_sent=0 host_ack_proven=0 pixels_proven=0");'
GUARD=("#if defined(REMIX_BRIDGE_CLIENT) && "
       "defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK && "
       "defined("+LAB+") && "+LAB)
METHODS=("Reset","ResetEx")

def sha(v):return hashlib.sha256(v).hexdigest()
def one(s,a,b):
    n=s.count(a)
    if n!=1:raise ValueError("real original C53 Client32 reset callsite anchor drift n=%d: %s"%(n,a[:92]))
    return s.replace(a,b,1)

def patch_device(s):
    if MARK in s:raise ValueError("real next original Client32 reoffer callsite duplicate")
    if (s.count("M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED")!=1 or
        s.count("requestNextEpochOnOriginalQueue<DeviceBridge>")!=1 or
        s.count("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=")!=2 or
        s.count("requestResetDrainOnOriginalQueue<DeviceBridge>")!=2 or
        s.count("m105ResetBackendExpected")<6 or
        s.count("onRealClientImplicitRebuild(true,true,true)")!=2 or
        s.count("m105LocalImplicitRebuilt=")!=2 or
        s.count("m105SourceStillLive=")!=2):
        raise ValueError("missing real original #162 Client sender or verified #157 Reset+ResetEx")
    for method in METHODS:
        anchor="HRESULT Direct3DDevice9Ex_LSS<EnableSync>::%s("%method
        if s.count(anchor)!=1:raise ValueError("not exact original C53 Client32 "+method)
        a=s.index(anchor);b=s.find("template<bool EnableSync>",a+len(anchor))
        if b<0:raise ValueError("original Client32 Reset method callback bound missing "+method)
        block=s[a:b]
        for term in (
            LOCAL_READY_END,
            "M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method="+method+" valid=",
            "m105CompleteOriginalBackendResetAfterReply(",
            "requestResetDrainOnOriginalQueue<DeviceBridge>(",
            "m105LocalImplicitRebuilt=",
            "m105SourceStillLive=",
            "m105NextEpochLocalReady=",
            ".onRealClientImplicitRebuild(true,true,true)",
            "initImplicitObjects(presParam);",
            "  return m_resetState.complete(result, [&]() {",
        ):
            if block.count(term)!=1:
                raise ValueError("not original Client32 postbackend source verified "+method+" token="+term)
        if (block.count("m_resetState.failTransport();")<2 or
            block.count("ldb_m105_client_lifecycle::poison();")<2):
            raise ValueError("real original "+method+" missing earlier backend/implicit Reset failstop gates")
        if not(block.index("requestResetDrainOnOriginalQueue<DeviceBridge>(") <
               block.index("m105CompleteOriginalBackendResetAfterReply(") <
               block.index("initImplicitObjects(presParam);") <
               block.index(".onRealClientImplicitRebuild(true,true,true)") <
               block.index(LOCAL_READY_END)):
            raise ValueError("original Writer old drain/backend/implicit Link/local gate ordering drift "+method)
        # The C53 callback is a void lambda inside ResetState::complete();
        # NEVER return HRESULT from it. failTransport() forces that
        # state machine to return DEVICELOST instead of succeeding.
        injection=(
          "\n      "+GUARD+"\n"
          "        // "+MARK+" method="+method+"\n"
          "        // Only a real prior UID72 verified 0xfffc, backend Reset\n"
          "        // S_OK, original Writer reopened, actual new Link commands,\n"
          "        // and local S1 resources already reached ImplicitReady.\n"
          "        // Unlike the initial handshake, a rejected new Offer is\n"
          "        // irrevocable: old Host S3 was previously detached.\n"
          "        bool m105NextOriginalRearmOk=false;\n"
          "        if(m105ResetBackendExpected && m105NextEpochLocalReady &&\n"
          "           bridge_util::Config::getOption<bool>(\n"
          "              \"client.m105OriginalGameSession\",false) &&\n"
          "           ldb_m105_create_device::originalClientPostResetRearmGate().phase()==\n"
          "             ldb_m105_postreset::Phase::ImplicitReady &&\n"
          "           !ldb_m105_client_lifecycle::runtime().enabled &&\n"
          "           !ldb_m105_client_lifecycle::runtime().faulted &&\n"
          "           DeviceBridge::healthy()) {\n"
          "          const auto m105ActualPrevHostKey=\n"
          "            ldb_m105_create_device::originalClientPostResetRearmGate()\n"
          "              .previousVerifiedKeyForReoffer();\n"
          "          if(ldb_m105_postreset::valid(m105ActualPrevHostKey)) {\n"
          "            // EXACTLY ONE original 0xfffd on the existing writer\n"
          "            // mutex/UID, never a second queue or guessed source.\n"
          "            const auto m105OpenNext=\n"
          "              ldb_m105_create_device::requestNextEpochOnOriginalQueue<DeviceBridge>(\n"
          "                m105ActualPrevHostKey.source);\n"
          "            if(m105OpenNext==\n"
          "                 ldb_m105_create_device::OriginalNextEpochOpen::ArmedAfterNewHostAck &&\n"
          "               ldb_m105_client_lifecycle::ready() &&\n"
          "               ldb_m105_create_device::originalClientPostResetRearmGate().phase()==\n"
          "                 ldb_m105_postreset::Phase::Live) {\n"
          "              // M105 Client::arm always resets Draw mode to 0.\n"
          "              // Restore the explicit same config as true initial\n"
          "              // CreateDevice only AFTER new x64 Host ACK accepted.\n"
          "              const int m105NewAuthenticatedDrawMode=\n"
          "                bridge_util::Config::getOption<int>(\n"
          "                  \"client.m105OriginalDrawMode\",0);\n"
          "              m105NextOriginalRearmOk=\n"
          "                ldb_m105_client_lifecycle::configureOriginalDrawMode(\n"
          "                  m105NewAuthenticatedDrawMode);\n"
          "            }\n"
          "          }\n"
          "        }\n"
          "        if(!m105NextOriginalRearmOk) {\n"
          "          m_resetState.failTransport();\n"
          "          ldb_m105_client_lifecycle::poison();\n"
          "        }\n"
          "        Logger::info(\"M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method="+method+" verified=\"+\n"
          "          std::to_string(uint32_t(m105NextOriginalRearmOk))+\n"
          "          \" next_epoch=\"+std::to_string(\n"
          "            ldb_m105_create_device::originalClientPostResetRearmGate().expectedNextEpoch())+\n"
          "          \" original_uid_ack_required=1 original_writer_arm=1 mode_restored_only_after_ack=1\"\n"
          "          \" failed_device_stops=1 old_legacy_fallback=0 pixels_proven=0\");\n"
          "      #endif"
        )
        block=one(block,LOCAL_READY_END,LOCAL_READY_END+injection)
        s=s[:a]+block+s[b:]
    if(s.count(MARK)!=2 or
       s.count("requestNextEpochOnOriginalQueue<DeviceBridge>(")!=3 or
       s.count("configureOriginalDrawMode(")!=2 or
       s.count("m_resetState.failTransport();")<6 or
       s.count("m105NextOriginalRearmOk=false;")!=2 or
       s.count("M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method=")!=2):
        raise ValueError("real original Client32 Reset and ResetEx next Offer or Mode source drift counts="+str({k:s.count(k) for k in (MARK,"requestNextEpochOnOriginalQueue<DeviceBridge>(", "configureOriginalDrawMode(", "m_resetState.failTransport();", "m105NextOriginalRearmOk=false;", "M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method=")}))
    return s

def main():
    old=json.loads(PREV.read_text("utf-8"))
    before=CLIENT.read_bytes().replace(b"\r\n",b"\n")
    sender=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    r=old.get("source_sha256",{})
    if (old.get("schema")!=prior.SCHEMA or
        not old.get("real_original_second_offer_method_compiled") or
        old.get("real_original_second_offer_method_called_by_game") or
        old.get("game_executed") or not old.get("default_off") or
        r.get("game_client_cpp",{}).get("after")!=sha(before) or
        r.get("new_sender_header")!=sha(sender) or
        b"requestNextEpochOnOriginalQueue<DeviceBridge>" not in before):
        raise RuntimeError("not exact original Client32 M #162 dormant 0xfffd caller source")
    patched=patch_device(before.decode("utf-8")).encode("utf-8")
    CLIENT.write_bytes(patched)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,
        "original_client_Reset_and_ResetEx_both_true_next_0xfffd_sender_calls":True,
        "original_old_0xfffc_UID72_ack_then_backend_and_writer_then_new_implicit":True,
        "second_original_uid_nonce_challenge_80B_ack_required":True,
        "callback_before_ResetState_complete_Ready":True,
        "failTransport_and_poison_on_new_0xfffd_rejection":True,
        "new_Host_ACK_required_before_original_DrawMode_restoration":True,
        "original_Mode1_Mode2_from_config_restored_only_after_new_80B_ack":True,
        "one_offer_per_Reset_method_after_genuine_verified_gate":True,
        "original_fifo_same_writer_no_extra_ipc":True,
        "only_explicit_independent_Client_LAB_macro_calls_sender":True,
        "shipped_game_default_OFF":True,
        "real_game_executed":False,
        "actual_new_epoch_moving_pixels_or_fps_proven":False,
        "source_sha256":{
          "original_client_cpp_before":sha(before),
          "original_client_cpp_after":sha(patched),
          "original_client_next_0xfffd_sender":sha(sender)
        }
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_M_ACTUAL_ORIGINAL_CLIENT32_RESET_RESETEX_SECOND_FFFD_REOFFER_STAGED"
          " next_uid_from_real_original_queue=1 strict_80B_ack=1"
          " Mode1_Mode2_restored_after_ack=1 game_not_launched=1 default_off=1")
if __name__=="__main__":main()

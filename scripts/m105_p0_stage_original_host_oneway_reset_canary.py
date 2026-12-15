#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""OFFLINE ONLY: stage an explicitly compiler-gated original Host64 Reset canary.

This modifies ONLY a prepared copy of NVIDIA's original Host main.cpp under
.deps/. It cannot affect the tracked upstream source or stable LDB. This file
DOES NOT build a game package. A successful Host/Client compiler does not
prove a safe game Reset or displayed pixels.
"""
import hashlib
import json
from pathlib import Path

import m105_p0_stage_actual_game_host_swap_link as link

ROOT=link.ROOT
HOST=link.HOST
PREV=link.OUT
OUT=ROOT/"work/m105-p0-reset-oneway-host-canary-stage.json"
MACRO="LDB_M105_P0_RESET_HOST_FINALIZER_CANARY"
SCHEMA="ldb.m105.p0.real-original-host-reset-finalizer-canary-source-v1"
ORIGINAL="        const bool m105ResetPositiveGateEnabled=false; // still fail closed"
CANARY_LOG="M105_P0_GAME_HOST_RESET_FINALIZER_CANARY"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def one(text,old,new):
    count=text.count(old)
    if count!=1:
        raise ValueError(f"original Reset source anchor drift count={count}: {old[:95]}")
    return text.replace(old,new,1)

def patch(host):
    """No false ACK, raw UID, COM, side queue, or changes to Reset/ResetEx."""
    if "M105_P0_ORIGINAL_HOST64_ONEWAY_RESET_CANARY_COMPILED" in host:
        raise ValueError("original Reset canary already staged")
    refusal=ORIGINAL
    canary=(
      "#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
      "LDB_M105_EXPERIMENTAL_QUEUE_HOOK && defined("+MACRO+") && "+MACRO+"\n"
      "        // LAB-ONLY: matching real 0xfffc original FIFO head, source\n"
      "        // STOP, fully returned old UploadPool loans and quiescent\n"
      "        // verified S3/COM are ALL independently observed. The\n"
      "        // existing receiveOriginalResetDrain() RECHECKS its atomic\n"
      "        // one-way loan frontier and returns S_OK ONLY after strict\n"
      "        // S3/ledger/HostEndpoint retirement. Never bypass this.\n"
      "        const bool m105ResetPositiveGateEnabled=\n"
      "          m105ResetFrame && m105StopObserved && m105LoansReturned &&\n"
      "          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer;\n"
      '        Logger::info("'+CANARY_LOG+'"\n'
      '          " stage=PRE_FINALIZER enabled="+\n'
      "          std::to_string(uint32_t(m105ResetPositiveGateEnabled))+\n"
      '          " frame="+std::to_string(uint32_t(m105ResetFrame))+\n'
      '          " stop="+std::to_string(uint32_t(m105StopObserved))+\n'
      '          " pool="+std::to_string(uint32_t(m105LoansReturned))+\n'
      '          " preflight="+std::to_string(uint32_t(m105Preflight)));\n'
      "#else\n"
      +refusal+"\n"
      "#endif"
    )
    host=one(host,refusal,canary)

    old="              m105LoansReturned,m105ResetAck);"
    new=old+"\n"+(
      "#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
      "LDB_M105_EXPERIMENTAL_QUEUE_HOOK && defined("+MACRO+") && "+MACRO+"\n"
      '        Logger::info("'+CANARY_LOG+'"\n'
      '          " stage=POST_FINALIZER accepted="+\n'
      "          std::to_string(uint32_t(m105ResetAccepted))+\n"
      '          " detached="+std::to_string(uint32_t(!m105Owner.installed())));\n'
      "#endif"
    )
    host=one(host,old,new)
    # Fail the original M105 Host if the compiler did not actually see this
    # guarded one-way branch. Native test greps the compiler marker.
    needle="      case static_cast<Commands::D3D9Command>(0xfffcu):"
    host=one(host,needle,
      "#if defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && "
      "LDB_M105_EXPERIMENTAL_QUEUE_HOOK && defined("+MACRO+") && "+MACRO+"\n"
      '#pragma message("M105_P0_ORIGINAL_HOST64_ONEWAY_RESET_CANARY_COMPILED")\n'
      "#endif\n"+needle)
    # Validate the EXACT real 0xfffc dispatch as a whole.
    first=host.index(needle)
    nxt=host.index("      case IDirect3D9Ex_CreateDeviceEx:",first)
    body=host[first:nxt]
    required=(
      "m105HostSeesOriginalResetStop(",
      "m105OriginalResetStopAndLoansStable(",
      "m105Owner.inspectOriginalResetDrain(",
      "m105Owner.receiveOriginalResetDrain(",
      "m105ResetAck",
      "ServerMessage reply(Commands::Bridge_Response,currentUID)",
      "reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))",
      "m105Preflight==M105ResetGate::ReadyForOneWayFinalizer",
      "m105ResetPositiveGateEnabled && m105StopObserved",
      "m105ResetAccepted?S_OK:S_FALSE",
    )
    if any(x not in body for x in required):
        raise ValueError("real original Host Reset owner/ACK/stop/pool source drift")
    if not (body.index("m105HostSeesOriginalResetStop(") <
            body.index("m105OriginalResetStopAndLoansStable(") <
            body.index("m105Owner.inspectOriginalResetDrain(") <
            body.index("m105Owner.receiveOriginalResetDrain(") <
            body.index("ServerMessage reply(Commands::Bridge_Response,currentUID)")):
        raise ValueError("original Reset proof/finalizer/reply ordering changed")
    if (host.count(CANARY_LOG)!=2 or
        host.count(MACRO)!=6 or
        host.count(ORIGINAL)!=1 or
        host.count('const bool m105ResetPositiveGateEnabled=')!=2 or
        "GetDevice(" in body or
        "m105ResetPositiveGateEnabled=true" in body):
        raise ValueError("original Reset canary duplicated, bypassed, or silently default-enabled")
    return host

def main():
    old=json.loads(PREV.read_text("utf-8"))
    source=HOST.read_bytes()
    if (sha(source)!=old["host_source_sha_after"] or
        not old["runtime_default_off"] or
        not old["mapped_actual_host_swapchain_and_verified_owner_compared"] or
        old["actual_game_session_executed"] or
        old["main_menu_pixels_changed_proven"]):
        raise RuntimeError("canary source not exactly merged M #121 actual Host / S1 #118 path")
    staged=patch(source.decode("utf-8")).encode("utf-8")
    HOST.write_bytes(staged)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
        "schema":SCHEMA,
        "source_sha_before":sha(source),
        "source_sha_after":sha(staged),
        "macro_required":MACRO,
        "original_host_fifo_head_required":True,
        "original_x86_source_stop_required":True,
        "original_pool_double_frontier_required":True,
        "verified_s3_com_preflight_required":True,
        "existing_oneway_finalizer_rechecks_all":True,
        "real_original_reply_uid_and_S_FALSE_preserved":True,
        "compile_gated_default_off":True,
        "legacy_client32_host32_untouched":True,
        "experimental_build_artifact_not_created":True,
        "actual_game_runtime_executed":False,
        "gameplay_success_proven":False,
        "physical_dwm_pixel_changes_proven":False,
        "positive_production_game_reset_enabled_by_default":False,
    },indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_ORIGINAL_HOST_RESET_ONEWAY_SOURCE_CANARY_STAGED_PASS"
          " original_fifo=1 producer_stop=1 loan_double_frontier=1"
          " verified_s3_com=1 finalizer=existing one_way=1"
          " default_off=1 game_binary=0 gameplay=0")

if __name__=="__main__":
    main()

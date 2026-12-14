#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Lab-only composite: real original Host64 S1 #130 implicit COM trace FIRST,
then M #127 authenticated Reset finalizer CANARY. Does not build player files."""
import hashlib
import json
import s1_m105_stage_real_host_implicit_reset_trace as trace
import m105_p0_stage_original_host_oneway_reset_canary as canary

ROOT=trace.ROOT
HOST=trace.HOST
PREV=trace.OUT
OUT=ROOT/"work/m105-p0-original-host-trace-canary-joint.json"
SCHEMA="ldb.m105.p0.original-host-trace-reset-joint-source-v1"
RESET_START="      case static_cast<Commands::D3D9Command>(0xfffcu):"
RESET_END="      case IDirect3D9Ex_CreateDeviceEx:"
S1="S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state="
M="M105_P0_GAME_HOST_RESET_FINALIZER_CANARY"

def digest(content):
    return hashlib.sha256(content).hexdigest()

def compose(src):
    if (src.count(S1)!=1 or
        src.count("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")!=1 or
        src.count("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")!=1 or
        src.count(canary.ORIGINAL)!=1 or
        M in src or src.count(RESET_START)!=1 or src.count(RESET_END)!=1):
        raise ValueError("only the genuine original S1-traced Host C53 source is admissible")
    releases=src.count("gSwapchainReferences.release(")
    link=src.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")
    after=canary.patch(src)
    case=after[after.index(RESET_START):after.index(RESET_END)]
    if not (case.index(S1)<case.index(M)<
            case.index("ServerMessage reply(Commands::Bridge_Response,currentUID)")):
        raise ValueError("S1 real Release trace must precede M Host Reset finalizer/reply")
    if (case.count("m105Owner.receiveOriginalResetDrain(")!=1 or
        case.count("m105Preflight==M105ResetGate::ReadyForOneWayFinalizer")!=2 or
        case.count("m105ResetAccepted?S_OK:S_FALSE")!=1 or
        case.count(M)!=2 or after.count(S1)!=1 or
        after.count("gSwapchainReferences.release(")!=releases or
        after.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")!=link or
        "#else\n"+canary.ORIGINAL+"\n#endif" not in case):
        raise ValueError("original FIFO COM ownership or default-off Reset authority changed")
    return after

def main():
    s1=json.loads(PREV.read_text("utf-8"))
    present=json.loads(trace.PREV.read_text("utf-8"))
    original=HOST.read_bytes()
    if (s1.get("schema")!=trace.SCHEMA or
        s1.get("source_before_sha256")!=present.get("host_after_sha256") or
        s1.get("source_after_sha256")!=digest(original) or
        s1.get("source_original_present_uid_receipt_sha256")!=digest(trace.PREV.read_bytes()) or
        not s1.get("production_default_off") or
        not s1.get("no_new_com_getters_or_release") or
        s1.get("actual_game_execution_performed") or
        s1.get("actual_game_reset_positive_enabled")):
        raise RuntimeError("original map/UID/implicit COM source receipt chain differs")
    updated=compose(original.decode("utf-8")).encode("utf-8")
    HOST.write_bytes(updated)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
       "schema":SCHEMA,"host_sha_before":digest(original),
       "host_sha_after":digest(updated),
       "s1_receipt_sha":digest(PREV.read_bytes()),
       "original_host_owner_trace_and_reset_canary":True,
       "original_com_release_calls_unchanged":True,
       "real_fifo_reset_reply_unchanged":True,
       "default_off_original_s_false":True,
       "compile_x64_lab_only":True,
       "game_run":False,"game_zip":False,"moving_pixels":False
    },indent=2,sort_keys=True)+"\n")
    print("M105_P0_JOINT_REAL_HOST64_COM_TRACE_RESET_CANARY_SOURCE_PASS"
          " actual_original_host=1 source_chain=1 default_off=1 gameplay=0")

if __name__=="__main__":
    main()

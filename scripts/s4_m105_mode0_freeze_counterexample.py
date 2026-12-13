#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 P0 same-session frozen-image counterexample reviewer (source-neutral).
Consumes curated observations, not private logs; does not certify pixels/frames.
"""
import argparse, json, math
from pathlib import Path
SCHEMA="ldb.s4.m105.mode0-frozen-counterexample.v1"
KINDS={"client_swap_present_enter","client_swap_present_return",
       "host_swap_present_enter","host_swap_present_return",
       "client_device_present_enter","client_device_present_return",
       "client_reset_blocked","client_draw_route","host_v2_block"}
class Invalid(ValueError):pass
def need(v,msg):
    if not v:raise Invalid(msg)
def oknum(v):return type(v) in (float,int) and math.isfinite(v) and v>=0
def uint(v):return type(v)==int and v>=0
def audit(x):
    need(type(x)==dict and x.get("schema")==SCHEMA,"schema")
    need(type(x.get("session_id"))==str and 0<len(x["session_id"])<=100,"session id")
    need(x.get("effective_game_session") is True and x.get("effective_draw_mode")==0,
         "not actual mode0")
    need(x.get("user_observed_frozen") is True,"only known frozen negative control")
    need(x.get("audio_input_responsive") in (True,False,None),"invalid audio observation")
    events=x.get("events")
    need(type(events)==list and 0<len(events)<=10000,"events")
    bypath={};seen={}
    all_reset=[];all_draw=[];v2=0;last=-1
    for e in events:
        need(type(e)==dict and e.get("kind") in KINDS and oknum(e.get("elapsed_ms"))
             and e["elapsed_ms"]>=last,"invalid event/time sequence")
        last=e["elapsed_ms"]
        kind=e["kind"]
        if kind.endswith("_present_enter") or kind.endswith("_present_return"):
            n=e.get("sample_count")
            need(uint(n) and n>0,"sample count")
            path=kind.rsplit("_",1)[0]
            lane=bypath.setdefault(path,{"enter":set(),"return":set(),"times":{}})
            op=kind.rsplit("_",1)[-1]
            need(n not in lane[op],"duplicate sample")
            lane[op].add(n);lane["times"][(op,n)]=e["elapsed_ms"]
            if op=="return" and n in lane["enter"]:
                need(e["elapsed_ms"]>=lane["times"][("enter",n)],"time reversal")
        elif kind=="client_reset_blocked":
            need(e.get("method") in ("Reset","ResetEx") and e.get("draw_mode")==0,
                 "Reset marker mismatch")
            all_reset.append(e["elapsed_ms"])
        elif kind=="client_draw_route":
            need(e.get("route")==0 and e.get("mode")==0,"Mode0 nonlegacy Draw")
            all_draw.append(e["elapsed_ms"])
        else:
            v2+=1
            raise Invalid("Mode0 has forbidden V2 direct accepted block")
    for path,p in bypath.items():
        need(p["return"]<=p["enter"],"unpaired path-specific Present return: "+path)
    swap=bypath.get("client_swap_present",{"enter":set(),"return":set(),"times":{}})
    host=bypath.get("host_swap_present",{"enter":set(),"return":set(),"times":{}})
    first_two=sorted(swap["enter"])[:2]
    gap=(swap["times"][("enter",first_two[1])]-swap["times"][("enter",first_two[0])]
         if len(first_two)==2 else None)
    first_reset=min(all_reset) if all_reset else None
    host_after_reset=sum(host["times"][("return",n)]>first_reset for n in host["return"]) if first_reset is not None else None
    client_after_reset=sum(swap["times"][("enter",n)]>first_reset for n in swap["enter"]) if first_reset is not None else None
    return {"schema":"ldb.s4.m105.mode0-frozen-counterexample-review.v1",
       "stage":"MODE0_FROZEN_NEGATIVE_CONTROL","session_id":x["session_id"],
       "first_two_client_swap_present_gap_ms":gap,
       "client_reset_blocked_observed":bool(all_reset),
       "first_reset_elapsed_ms":first_reset,
       "host_swap_present_return_after_reset_samples":host_after_reset,
       "client_swap_present_enter_after_reset_samples":client_after_reset,
       "client_present_trace_missing_after_fault_is_not_no_frames":True,
       "host_present_return_implies_moving_pixels":False,
       "reported_static_picture":True,"mode0_typed_draw_allowed":False,
       "real_display_motion_verified":False,"fps_p99_eligible":False,
       "mode1_mode2_authorized":False,"m106_approved":False,
       "raw_logs_independently_authenticated":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:r=audit(json.loads(a.input.read_text(encoding="utf8")));status=0
    except (OSError,ValueError) as ex:
        r={"schema":"ldb.s4.m105.mode0-frozen-counterexample-review.v1",
           "stage":"FAIL_CLOSED","errors":[str(ex)],"m106_approved":False};status=2
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(r["stage"]);return status
if __name__=="__main__":raise SystemExit(main())

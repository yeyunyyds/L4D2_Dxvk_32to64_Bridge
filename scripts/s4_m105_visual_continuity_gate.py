#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 independent P0 display-freeze continuity review.
Only independently attributed moving displayed frames can permit PLAYABLE.
"""
import argparse,json,math
from pathlib import Path

SCHEMA="ldb.s4.m105.visual-continuity.v1"
class Rejected(ValueError):pass
def require(v,why):
    if not v:raise Rejected(why)
def count(v):return type(v) is int and v>=0
def value(v):return type(v) in (int,float) and math.isfinite(v) and v>=0
def run(doc):
    require(type(doc) is dict and doc.get("schema")==SCHEMA,"schema")
    entries=doc.get("runs")
    require(type(entries) is list and 0<len(entries)<=3,"runs")
    modes=set();out=[]
    for e in entries:
        require(type(e) is dict and e.get("mode") in ("off","mode0","mode1"),"mode")
        mode=e["mode"]
        require(mode not in modes,"duplicate mode");modes.add(mode)
        require(type(e.get("run_id")) is str and 0<len(e["run_id"])<=100,"run_id")
        cfg=e.get("configuration");proof=e.get("proof");obs=e.get("observation")
        require(type(cfg) is dict and type(proof) is dict and type(obs) is dict,"missing evidence")
        for k in ("effective_session_enabled","effective_draw_mode"):
            require(cfg.get(k) is None or (type(cfg[k]) is bool if k.endswith("enabled") else type(cfg[k]) is int and 0<=cfg[k]<=2), "bad config "+k)
        if mode=="off":
            require(cfg["effective_session_enabled"] in (False,None),"off mode unexpectedly enabled")
        else:
            require(cfg["effective_draw_mode"] in (None,0 if mode=="mode0" else 1),"mode mismatch")
        for k in ("client_present_enter","client_present_return",
                  "host_present_enter","host_present_return","first_v2_blocks",
                  "typed_draw_blocks","original_native_draws","capture_missing_samples"):
            require(proof.get(k) is None or count(proof[k]),"invalid count "+k)
        for a,b in (("client_present_enter","client_present_return"),
                    ("host_present_enter","host_present_return")):
            if proof[a] is not None and proof[b] is not None:
                require(proof[b]<=proof[a],"return larger than entered")
        if proof["first_v2_blocks"] is not None and proof["typed_draw_blocks"] is not None:
            require(proof["first_v2_blocks"]<=proof["typed_draw_blocks"],"V2 exceeds typed")
        if mode=="mode0":
            require(proof["typed_draw_blocks"] in (None,0) and proof["first_v2_blocks"] in (None,0),
                    "mode0 original-native Draw must not accept typed V2")
        if mode=="off":
            require(proof["typed_draw_blocks"] in (None,0) and proof["first_v2_blocks"] in (None,0),
                    "off may not accept typed V2")
        if mode=="mode1" and proof["typed_draw_blocks"] is not None:
            require(proof["typed_draw_blocks"]<=1,"mode1 typed Draw not one-shot")
        for k in ("user_saw_picture_move","user_audio_interactive","present_capture_attributed",
                  "original_game_run_authenticated"):
            require(obs.get(k) in (None,True,False),"observation "+k)
        frames=proof.get("display_frames")
        require(type(frames) is list and len(frames)<=10000,"bounded display frames")
        previous=None;updates=0
        for frame in frames:
            require(type(frame) is dict and count(frame.get("frame_id")) and
                    value(frame.get("timestamp_ms")) and
                    type(frame.get("visual_digest")) is str and
                    len(frame["visual_digest"])==64 and
                    set(frame["visual_digest"])<=set("0123456789abcdef"),"invalid presented-frame evidence")
            if previous:
                require(frame["frame_id"]>previous["frame_id"] and
                        frame["timestamp_ms"]>previous["timestamp_ms"],"display order/time")
                if frame["visual_digest"]!=previous["visual_digest"]:updates+=1
            previous=frame
        active=obs.get("active_motion_interval_ms")
        require(active is None or (type(active) is list and len(active)==2 and
                all(value(v) for v in active) and active[1]>active[0]),"motion interval")
        captured=(len(frames)>=3 and updates>=2 and
                  obs["present_capture_attributed"] is True and
                  obs["original_game_run_authenticated"] is True and
                  proof["capture_missing_samples"]==0 and
                  active is not None and
                  frames[0]["timestamp_ms"]<=active[0] and
                  frames[-1]["timestamp_ms"]>=active[1])
        if obs["user_saw_picture_move"] is False:
            classification="DISPLAY_FROZEN_REPORTED"
        elif mode=="mode1" and "mode0" not in modes and len(entries)>1:
            classification="MISSING_MODE0_CONTROL"
        elif obs["user_saw_picture_move"] is True and captured:
            classification="DISPLAY_CONTINUITY_EVIDENCED"
        elif obs["user_saw_picture_move"] is True:
            classification="USER_MOTION_ONLY_CAPTURE_UNKNOWN"
        elif proof["client_present_enter"] in (0,None):
            classification="CLIENT_PRESENT_UNKNOWN"
        elif proof["client_present_return"]==0:
            classification="CLIENT_PRESENT_WAIT_POSSIBLE"
        elif proof["host_present_enter"] in (0,None):
            classification="HOST_PRESENT_UNKNOWN"
        elif proof["host_present_return"]==0:
            classification="HOST_PRESENT_WAIT_POSSIBLE"
        else:
            classification="PRESENT_RETURNED_PIXELS_UNKNOWN"
        # A digest changing in a log is not independently authenticated without raw capture.
        out.append({"mode":mode,"run_id":e["run_id"],
          "classification":classification,"visual_digest_transitions":updates,
          "present_counter_evidence":{k:proof[k] for k in (
              "client_present_enter","client_present_return","host_present_enter",
              "host_present_return")},
          "original_native_draws":proof["original_native_draws"],
          "typed_draw_blocks":proof["typed_draw_blocks"],
          "displayed_updates_independently_verified":False,
          "playable_proven":False,"fps_performance_eligible":False,"display_p99_ms":None})
    # Mode1 must not be compared unless a mode0 control is supplied and structurally established.
    if "mode1" in modes:
        require("mode0" in modes,"mode1 requires mode0 control in same review")
    return {"schema":"ldb.s4.m105.visual-continuity-review.v1",
      "result":"FREEZE_P0_REVIEW_ONLY","runs":out,"mode2_allowed":False,
      "performance_ranking_allowed":False,"m106_approved":False,
      "raw_game_display_capture_independently_attested":False}
def template():
    return {"schema":SCHEMA,"runs":[{
        "mode":mode,"run_id":"UNFILLED-"+mode,
        "configuration":{"effective_session_enabled":False if mode=="off" else None,
                         "effective_draw_mode":None if mode=="off" else int(mode[-1])},
        "proof":{"client_present_enter":None,"client_present_return":None,
            "host_present_enter":None,"host_present_return":None,
            "first_v2_blocks":None,"typed_draw_blocks":None,
            "original_native_draws":None,"capture_missing_samples":None,
            "display_frames":[]},
        "observation":{"user_saw_picture_move":None,"user_audio_interactive":None,
            "present_capture_attributed":None,"original_game_run_authenticated":None,
            "active_motion_interval_ms":None}
    } for mode in ("off","mode0")]}
def main():
    a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest="command",required=True)
    p=sub.add_parser("audit");p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    t=sub.add_parser("template");t.add_argument("--out",type=Path,required=True)
    args=a.parse_args()
    try:
        r=template() if args.command=="template" else run(json.loads(args.input.read_text(encoding="utf-8")));status=0
    except (ValueError,OSError) as err:
        r={"schema":"ldb.s4.m105.visual-continuity-review.v1","result":"FAIL_CLOSED",
           "errors":[str(err)],"mode2_allowed":False,"m106_approved":False};status=2
    args.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(r.get("result","TEMPLATE_CREATED"));return status
if __name__=="__main__":raise SystemExit(main())

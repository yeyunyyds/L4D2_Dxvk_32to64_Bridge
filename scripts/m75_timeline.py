#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75 trace-domain audit: compute interval unions, never sum overlapping scopes.

Cross-process QPC clocks can be shared. Vulkan GPU time and an external
presentation clock are NOT the same time domain until an explicit, verified
calibration is supplied. Missing measurements stay JSON null.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

STAGES = ("client_publish", "host_consume", "dxvk_submit", "gpu_execution")
MILESTONES = ("client_published", "host_consumed", "gpu_completed", "displayed")

class InvalidTimeline(ValueError):
    pass

def check(ok, why):
    if not ok:
        raise InvalidTimeline(why)

def finite_number(value, what):
    check(type(value) in (int,float) and math.isfinite(value), what+" must be finite")
    return float(value)

def normalized_mark(mark, alignment):
    if not mark:
        return None
    check(type(mark) is dict and "clock" in mark, "malformed milestone")
    clock=mark["clock"]
    point=finite_number(mark.get("time_us"),"milestone time")
    if clock=="qpc": return point
    factor=alignment.get(clock)
    if not factor or factor.get("verified") is not True or factor.get("to")!="qpc":
        return None
    scale=finite_number(factor.get("scale"),"clock scale")
    offset=finite_number(factor.get("offset_us"),"clock offset")
    check(scale>0,"invalid clock scale")
    return point*scale+offset

def merged_intervals(spans):
    # Return union, overlap and exclusive durations; nested stage spans
    # cannot be added together to infer an end-to-end wall-clock latency.
    events=[]
    for s in spans:
        b=finite_number(s["begin_us"],"span begin")
        e=finite_number(s["end_us"],"span end")
        check(0<=b<=e,"negative span / clock rollback")
        if e==b: continue
        stage=s["stage"]
        events.append((b,1,stage))
        events.append((e,-1,stage))
    events.sort(key=lambda x:(x[0],x[1]))
    counts=defaultdict(int)
    active=set()
    last=None
    union=overlap=0.
    exclusive=defaultdict(float)
    per_stage=defaultdict(float)
    for t,action,stage in events:
        if last is not None and t>last and active:
            dt=t-last
            union+=dt
            if len(active)>1: overlap+=dt
            if len(active)==1: exclusive[next(iter(active))]+=dt
            for a in active: per_stage[a]+=dt
        counts[stage]+=action
        check(counts[stage]>=0, "unpaired span end")
        if counts[stage]: active.add(stage)
        else: active.discard(stage)
        last=t
    return {"union_us":round(union,3),"overlap_us":round(overlap,3),
            "exclusive_us":dict(exclusive), "per_stage_nonadditive_us":dict(per_stage),
            "nested_sum_us":round(sum(per_stage.values()),3)}

def audit_frame(frame,alignment):
    for key in ("session","device","frame","epoch","uid_start","uid_end"):
        check(key in frame,"missing frame identity: "+key)
    check(type(frame["frame"]) is int and frame["frame"]>=0,"frame id invalid")
    check(type(frame["epoch"]) is int and frame["epoch"]>=0,"Reset epoch invalid")
    if frame["uid_start"] is not None or frame["uid_end"] is not None:
        check(type(frame["uid_start"]) is int and type(frame["uid_end"]) is int
              and frame["uid_start"]<=frame["uid_end"],"invalid command UID span")
    spans=frame.get("spans")
    check(type(spans) is list and len(spans)<=10000,"span list required/bounded")
    grouped=defaultdict(list)
    for s in spans:
        check(type(s) is dict and s.get("stage") in STAGES
              and isinstance(s.get("clock"),str),"invalid stage or clock")
        grouped[s["clock"]].append(s)
    per_clock={clk:merged_intervals(group) for clk,group in grouped.items()}
    marks=frame.get("milestones",{})
    check(type(marks) is dict and set(marks)<=set(MILESTONES),
          "unknown milestone or invalid shape")
    times={k:normalized_mark(marks.get(k),alignment) for k in MILESTONES}
    segments={}
    for start,end,label in zip(MILESTONES,MILESTONES[1:],
                               ("publish_to_consume","consume_to_gpu",
                                "gpu_to_display")):
        a,b=times[start],times[end]
        if a is None or b is None:
            segments[label]=None
        else:
            check(b>=a, "calibrated timeline runs backward at "+label)
            segments[label]=round(b-a,3)
    total=None
    if times[MILESTONES[0]] is not None and times[MILESTONES[-1]] is not None:
        check(times[MILESTONES[-1]]>=times[MILESTONES[0]],
              "presented-before-client impossible on aligned clocks")
        total=round(times[MILESTONES[-1]]-times[MILESTONES[0]],3)
    return {"session":frame["session"],"device":frame["device"],
            "frame":frame["frame"],"reset_epoch":frame["epoch"],
            "uid_start":frame["uid_start"],"uid_end":frame["uid_end"],
            "clock_spans":per_clock, "aligned_stage_elapsed_us":segments,
            "aligned_submit_to_present_us":total,
            "unattributed_stages":[name for name,value in segments.items()
                                   if value is None]}

def audit(payload):
    check(payload.get("schema")=="ldb.m75.timeline.input.v1",
          "wrong M75 timeline input version")
    check(payload.get("per_draw_text_logging") is False
          and payload.get("api_wait") is False,
          "intrusive logging or API Wait invalidates performance trace")
    alignment=payload.get("calibration",{})
    check(type(alignment) is dict,"invalid clock calibration")
    frames=payload.get("frames")
    check(type(frames) is list and frames and len(frames)<=100_000,
          "timeline requires bounded real frame records")
    output=[]
    seen=set()
    for obj in frames:
        row=audit_frame(obj,alignment)
        key=(row["session"],row["device"],row["reset_epoch"],row["frame"])
        check(key not in seen,"duplicate frame within Reset epoch")
        seen.add(key)
        output.append(row)
    last_by_device={}
    for frame in output:
        key=(frame["session"],frame["device"])
        old=last_by_device.get(key)
        if old is not None:
            check(frame["reset_epoch"]>=old["reset_epoch"] and
                  (frame["reset_epoch"]!=old["reset_epoch"] or
                   frame["frame"]>old["frame"]),
                  "frame sequence nonmonotonic across Reset epochs")
        last_by_device[key]=frame
    return {"schema":"ldb.m75.timeline.review.v1",
            "scope":"mechanism only; no displayed FPS inferred from API timestamps",
            "frame_count":len(output),
            "calibration_clocks":[k for k,v in alignment.items()
                                  if isinstance(v,dict) and v.get("verified") is True],
            "frames":output,
            "overlapping_spans_are_not_summed":True,
            "unavailable_stage_clock_values_are_null":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--in-json",type=Path,required=True)
    p.add_argument("--out-json",type=Path,required=True)
    args=p.parse_args()
    obj=json.loads(args.in_json.read_text(encoding="utf-8"))
    out=audit(obj)
    args.out_json.parent.mkdir(parents=True,exist_ok=True)
    args.out_json.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print("M75_TIMELINE_UNION_AND_CLOCK_DOMAIN_PASS",out["frame_count"])

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M106 candidate preflight: original CreateDevice session + presented frame claims.
Read-only; no runner, game binaries or runtime hooks. Raw capture is not
independently authenticated from this JSON; never auto-approve M106.
"""
import argparse
import json
import math
from pathlib import Path

SCHEMA = "ldb.s4.m106.candidate-preflight.v1"
MODES = ("A", "C-v5", "M105-public-v2")
SCENES = ("empty", "crowd-off", "crowd-on")
class Invalid(ValueError):
    pass
def check(value, why):
    if not value: raise Invalid(why)
def integer(v): return type(v) is int and v >= 0
def number(v): return type(v) in (int,float) and math.isfinite(v) and v >= 0
def sha(v): return type(v) is str and len(v)==64 and set(v) <= set("0123456789abcdef")
def percentile99(values):
    return sorted(values)[math.ceil(len(values)*.99)-1] if values else None

def template():
    return {"schema":SCHEMA, "candidate_sha":None,
            "sources_independently_attested":False,
            "sessions":[{
              "mode":m,"run_id":None,"source_commit":None,
              "process":{"client_pid":None,"host_pid":None,
                         "client_sha256":None,"host_sha256":None,
                         "dxvk261_sha256":None,"loaded_module_verified":None},
              "configuration":{"default_off":None,"requested_enabled":None,
                               "capability_negotiated":None,"session_ack":None,
                               "original_fifo_barrier":None,"device_epoch_bound":None},
              "route":{"original_fast_calls":None,"original_legacy_calls":None,
                       "v2_consumed_blocks":None,"uid_verified_records":None,
                       "original_published_blocks":None,"original_ack_blocks":None,
                       "replay_after_unknown":None},
              "capture":{"present_source":None,"pid_swapchain_bound":None,
                         "etw_lost_events":None,"etw_total_events":None,
                         "frames":[]},
              "game_checks":{"create_device":None,"first_frame":None,
                             "continuous_frames":None,"rebind":None,
                             "reset":None,"device_loss":None,"exit":None}
            } for m in MODES]}

def assess_session(s):
    check(type(s) is dict and s.get("mode") in MODES, "mode")
    mode=s["mode"]
    for key in ("process","configuration","route","capture","game_checks"):
        check(type(s.get(key)) is dict, key+" missing")
    p=s["process"]; c=s["configuration"]; r=s["route"]; cap=s["capture"]
    checks=s["game_checks"]
    for key in ("client_pid","host_pid"):
        check(p.get(key) is None or (integer(p[key]) and p[key]>0), "invalid PID")
    for key in ("client_sha256","host_sha256","dxvk261_sha256"):
        check(p.get(key) is None or sha(p[key]), "invalid PE hash")
    for key in ("loaded_module_verified",):
        check(p.get(key) in (None, True, False), "module proof flag")
    for key in ("default_off","requested_enabled","capability_negotiated",
                "session_ack","original_fifo_barrier","device_epoch_bound"):
        check(c.get(key) in (None,True,False), "configuration "+key)
    for key in ("original_fast_calls","original_legacy_calls","v2_consumed_blocks",
                "uid_verified_records","original_published_blocks","original_ack_blocks"):
        check(r.get(key) is None or integer(r[key]),"invalid route "+key)
    check(r.get("replay_after_unknown") in (None,True,False),"replay flag")
    for k in ("create_device","first_frame","continuous_frames","rebind","reset",
              "device_loss","exit"):
        check(checks.get(k) in (None,True,False),"game stage "+k)
    if mode != "M105-public-v2":
        check(r.get("v2_consumed_blocks") in (None,0) and
              r.get("original_fast_calls") in (None,0),"baseline must not claim M105")
    if r["original_published_blocks"] is not None and r["original_ack_blocks"] is not None:
        check(r["original_ack_blocks"] <= r["original_published_blocks"],"ACK exceeds publish")
    state="UNKNOWN"
    if c["requested_enabled"] is False or c["default_off"] is True:
        state="DEFAULT_OFF"
        check(r["original_fast_calls"] in (None,0) and r["v2_consumed_blocks"] in (None,0),
              "disabled path has fast hits")
    elif c["requested_enabled"] is True and c["capability_negotiated"] is False:
        state="NEGOTIATION_FAILED"
        check(r["original_fast_calls"] in (None,0) and r["v2_consumed_blocks"] in (None,0),
              "failed negotiation consumed v2")
    elif (mode=="M105-public-v2" and c["requested_enabled"] is True and
          c["capability_negotiated"] is True and c["session_ack"] is True and
          c["original_fifo_barrier"] is True and c["device_epoch_bound"] is True):
        hits=r["original_fast_calls"];v2=r["v2_consumed_blocks"]
        if hits == 0 and v2 == 0: state="ENABLED_ZERO_HIT"
        elif hits is not None and hits>0 and v2 is not None and v2>0:
            state="V2_HIT_CLAIM"
            check(r["original_published_blocks"] is not None and
                  r["original_ack_blocks"]==r["original_published_blocks"],
                  "M105 claimed hits with unbalanced pool ACK")
            check(r["uid_verified_records"] is not None and
                  r["uid_verified_records"]>=hits,"V2 UID record shortage")
        elif hits is not None and v2 is not None:
            raise Invalid("inconsistent V2 hit/publish counters")
    if r["replay_after_unknown"] is True:
        raise Invalid("post-publication unsafe replay")

    check(cap.get("present_source") in (None,"PresentMon-displayed","unverified"),"present source")
    check(cap.get("pid_swapchain_bound") in (None,True,False),"swapchain attribution")
    for key in ("etw_lost_events","etw_total_events"):
        check(cap.get(key) is None or integer(cap[key]),"ETW count")
    if cap["etw_lost_events"] is not None and cap["etw_total_events"] is not None:
        check(cap["etw_lost_events"]<=cap["etw_total_events"],"ETW lost/total")
    frames=cap.get("frames")
    check(type(frames) is list and len(frames)<=2000000,"bounded frames")
    groups={k:[] for k in SCENES}
    for f in frames:
        check(type(f) is dict and f.get("scene") in SCENES and
              number(f.get("displayed_ms")) and f["displayed_ms"]>0,
              "unreliable displayed sample")
        groups[f["scene"]].append(f["displayed_ms"])
    capture_valid=(cap["present_source"]=="PresentMon-displayed" and
       cap["pid_swapchain_bound"] is True and cap["etw_lost_events"]==0 and
       cap["etw_total_events"] is not None and cap["etw_total_events"]>0 and
       len(frames)>0 and p["loaded_module_verified"] is True and
       p["client_pid"] is not None and p["host_pid"] is not None and
       all(sha(p[k]) for k in ("client_sha256","host_sha256","dxvk261_sha256")))
    metrics={}
    for key,values in groups.items():
        duration_ms=sum(values)
        metrics[key]={"frame_count":len(values),"P99_ms":percentile99(values) if capture_valid else None,
          "long_frames_gt_50ms_per_min":(sum(v>50 for v in values)*60000/duration_ms
                     if capture_valid and duration_ms>0 else None),
          "observed_duration_ms":duration_ms if capture_valid else None}
    return {"mode":mode,"state":state,"captured_frames_present":bool(frames),
       "actual_display_capture_preflight_pass":capture_valid,
       "independent_raw_capture_attestation":False,
       "game_check_status":checks,"scene_metrics":metrics,
       "original_legacy_fallback_calls":r["original_legacy_calls"],
       "game_v2_runtime_proven":False}

def audit(d):
    check(type(d) is dict and d.get("schema")==SCHEMA,"candidate schema")
    check(d.get("candidate_sha") is None or sha(d["candidate_sha"]),"candidate SHA")
    check(d.get("sources_independently_attested") in (None,True,False),"attestation marker")
    sessions=d.get("sessions")
    check(type(sessions) is list and 0<len(sessions)<=9,"sessions")
    rows=[assess_session(s) for s in sessions]
    modes=[r["mode"] for r in rows]
    check(len(modes)==len(set(modes)),"duplicate mode")
    missing=[m for m in MODES if m not in modes]
    return {"schema":"ldb.s4.m106.candidate-preflight-review.v1",
       "result":"PRECHECK_ONLY","modes_missing":missing,"sessions":rows,
       "actual_game_build_verified":False,"m106_approved":False,
       "high_pressure_p99_ready":False,
       "manual_independent_original_logs_and_display_review_required":True}

def main():
    pa=argparse.ArgumentParser(description=__doc__)
    sub=pa.add_subparsers(dest="cmd",required=True)
    t=sub.add_parser("template");t.add_argument("--out",type=Path,required=True)
    p=sub.add_parser("audit");p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=pa.parse_args()
    try:
        result=template() if a.cmd=="template" else audit(json.loads(a.input.read_text(encoding="utf-8")))
        status=0
    except (ValueError,OSError) as e:
        result={"schema":"ldb.s4.m106.candidate-preflight-review.v1","result":"FAIL_CLOSED",
                "errors":[str(e)],"m106_approved":False};status=2
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result.get("result","TEMPLATE_CREATED"))
    return status
if __name__=="__main__":raise SystemExit(main())

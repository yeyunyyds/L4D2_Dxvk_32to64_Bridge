#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M105 same-ZIP Mode0/2 displayed-frame ABBA preflight, no performance promotion."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path

from m75_presentmon_import import verify_against_original
from s4_m105_mode012_counter_gate import SCHEMA as COUNT_SCHEMA, audit as count_audit

SCHEMA = "ldb.s4.m105.mode02-presentmon-abba-input.v1"
SCENES = ("empty", "off", "on")
ORDER = ((0, 2, 2, 0), (2, 0, 0, 2))

def require(ok, why):
    if not ok:
        raise ValueError(why)

def percentile99(values):
    sorted_ms = sorted(values)
    return sorted_ms[math.ceil(len(sorted_ms)*.99)-1]

def segment_metrics(sample_file):
    scene_data = {s: [] for s in SCENES}
    with Path(sample_file).open("r",encoding="utf-8",newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames==["frame_id","section","frame_us"],
                "invalid M75 source-derived display CSV headers")
        prev=0
        for row in reader:
            require(None not in row and all(v is not None for v in row.values()),
                    "malformed display sample")
            try:
                uid=int(row["frame_id"])
                micros=int(row["frame_us"])
            except (ValueError,TypeError) as exc:
                raise ValueError("invalid real displayed-frame sample") from exc
            require(uid>prev and 0<micros<60_000_000,
                    "non-monotonic frame row or invalid displayed interval")
            prev=uid
            name=row["section"]
            require(name in scene_data, "unexpected display scene")
            scene_data[name].append(micros/1000)
            require(prev<=1_500_000,"unbounded displayed-frame samples")
    results={}
    for scene,values in scene_data.items():
        require(len(values)>10,"insufficient displayed frame rows: "+scene)
        duration=sum(values)/1000
        require(duration>=60,"displayed samples less than 60s: "+scene)
        results[scene]={
            "displayed_frame_count":len(values),
            "displayed_duration_seconds":duration,
            "displayed_mean_fps":len(values)/duration,
            "displayed_p99_ms":percentile99(values),
            "long_over_50ms_per_min":sum(v>50 for v in values)*60/duration,
        }
    return results

def audit(payload, raw_root):
    require(type(payload) is dict and payload.get("schema")==SCHEMA, "schema")
    runs=payload.get("runs")
    require(type(runs) is list and len(runs)==4,"exactly 4 cold-start ABBA runs")
    require(tuple(r.get("mode") for r in runs) in ORDER,
            "Mode0/2 ABBA or BAAB required")
    counters_doc={"schema":COUNT_SCHEMA,"runs":[x.get("counter_run") for x in runs]}
    require(all(type(x) is dict for x in counters_doc["runs"]),
            "counter run required for each display run")
    count_result=count_audit(counters_doc,raw_root=raw_root)
    reviewed=[]
    config=None
    unique_guids=set()
    for ix,run in enumerate(runs):
        cr=run["counter_run"]
        require(cr["mode"]==run["mode"],"mode/counter mismatch")
        require(cr.get("run_id")==run.get("run_id"),"display/counter identity mismatch")
        require(cr.get("snapshot_kind")=="terminal","in-flight counters cannot be AB verdict")
        require(count_result["runs"][ix]["unretired_fast"]==0,
                "unretired fast packets in AB window")
        guid=cr["session_guid"].lower()
        require(guid not in unique_guids,
                "ABBA modes require independent cold-start session GUIDs")
        unique_guids.add(guid)
        for key in ("game_map","mods_sha256","game_quality_profile",
                    "resolution","capture_clock"):
            require(isinstance(run.get(key),str) and run[key],
                    "missing comparable condition "+key)
        current=tuple(run[k] for k in (
            "game_map","mods_sha256","game_quality_profile","resolution","capture_clock"))
        if config is None:config=current
        require(current==config,"incomparable game/mods/display capture conditions")
        pid=run.get("client_pid")
        require(type(pid) is int and pid>0,"original game PID absent")
        require(run.get("moving_game_content_confirmed") is True,
                "motion not independently observed for each run")
        require(run.get("no_visible_misdraw") is True,
                "visual equivalence not confirmed")
        raw_dir=Path(raw_root)/run["run_id"]
        provenance=verify_against_original(run,raw_dir)
        require(provenance["actual_collector_etw_zero_loss_verified"] is True and
                provenance["undisplayed_original_rows"]==0 and
                run.get("sample_loss_reported")==0,
                "ETW loss or dropped original display samples")
        require(run.get("swapchain")==provenance["display_swapchain"],
                "mixed PresentMon swapchain")
        metrics=segment_metrics(raw_dir/run["samples_csv"])
        reviewed.append({"mode":run["mode"],"run_id":run["run_id"],
                         "client_pid":pid,"source_receipt":provenance,
                         "scenes":metrics})
    report={}
    for scene in SCENES:
        baseline=[r["scenes"][scene] for r in reviewed if r["mode"]==0]
        candidate=[r["scenes"][scene] for r in reviewed if r["mode"]==2]
        avg=lambda data,key:statistics.mean(x[key] for x in data)
        report[scene]={
            "mode2_minus_mode0_fps_percent":
                100*(avg(candidate,"displayed_mean_fps")/
                     avg(baseline,"displayed_mean_fps")-1),
            "mode2_minus_mode0_p99_ms":
                avg(candidate,"displayed_p99_ms")-avg(baseline,"displayed_p99_ms"),
            "mode2_minus_mode0_long_frames_per_min":
                avg(candidate,"long_over_50ms_per_min")-
                avg(baseline,"long_over_50ms_per_min"),
        }
    return {"schema":"ldb.s4.m105.mode02-presentmon-abba-review.v1",
            "status":"SOURCE_MATCHED_DISPLAYED_ABBA_REVIEW_ONLY",
            "runs":reviewed,"paired_scenes":report,
            "physical_capture_authenticated_by_S4":False,
            "actual_v2_execution_independently_proven":False,
            "display_content_pixels_independently_proven":False,
            "performance_claim_authorized":False,"player_ready":False,
            "m106_approved":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--raw-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        report=audit(json.loads(a.input.read_text("utf-8")),a.raw_dir)
        rc=0
    except (ValueError,TypeError,KeyError,OSError,ZeroDivisionError) as exc:
        report={"schema":"ldb.s4.m105.mode02-presentmon-abba-review.v1",
                "status":"FAIL_CLOSED","reason":str(exc),
                "performance_claim_authorized":False,"player_ready":False}
        rc=2
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(report["status"])
    return rc

if __name__=="__main__":
    raise SystemExit(main())

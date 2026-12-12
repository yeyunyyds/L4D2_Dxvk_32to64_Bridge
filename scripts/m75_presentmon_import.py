#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 strict PresentMon original CSV -> M75 displayed-frame evidence converter.

Zero live game hooks, zero FPS inference from API Present intervals.
Never accepts MsBetweenPresents, FrameTime, MsInPresentAPI or GPUTime as a
DISPLAYED-frame interval. Supports official legacy MsBetweenDisplayChange
and 2.x DisplayedTime only, with exact input/output SHA and event-loss flags.

This is an ingestion tool, NOT an authenticated game-performance outcome.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

SCENES=("empty","off","on")
TIME_COLUMNS={
    "TimeInSeconds":1.0,
    "TimeInMs":0.001,
    "CPUStartTimeInSeconds":1.0,
    "CPUStartTimeInMs":0.001,
}
FRAME_FIELDS=("DisplayedTime","MsBetweenDisplayChange",
              "msBetweenDisplayChange")
EVENT_GUARDS=("EtwEventsLost","EtwBuffersLost","OverflowedPresents")

class InvalidCapture(ValueError):
    pass

def require(ok,why):
    if not ok:
        raise InvalidCapture(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def parse_number(value,field):
    try:x=float(value)
    except (ValueError,TypeError) as exc:
        raise InvalidCapture("invalid numeric "+field) from exc
    require(math.isfinite(x),"nonfinite "+field)
    return x

def parse_bounds(path):
    obj=json.loads(Path(path).read_text(encoding="utf-8"))
    keys=("empty_start_s","off_start_s","on_start_s","end_s")
    require(isinstance(obj,dict) and all(k in obj for k in keys),
            "missing explicit capture-clock scene boundaries")
    bounds=[parse_number(obj[x],x) for x in keys]
    require(all(a<b for a,b in zip(bounds,bounds[1:])),
            "scene boundaries must be strictly empty -> off -> on -> end")
    require(all(b-a>=70 for a,b in zip(bounds,bounds[1:])),
            "each capture-clock scene requires >=70s including 10s warmup")
    return obj,bounds

def convert(original_csv,marker_json,out_csv,out_receipt,process_id,
            swapchain=None,time_column=None):
    path=Path(original_csv)
    require(path.is_file() and 0<path.stat().st_size<200_000_000,
            "original PresentMon capture missing or too large")
    input_bytes=path.read_bytes()
    markers,bounds=parse_bounds(marker_json)
    require(type(process_id) is int and process_id>0,"need real game ProcessID")
    require(Path(out_csv).resolve()!=path.resolve(),"refuse to overwrite raw ETW capture")
    observations=[]
    source_headers=None
    time_name=None
    display_name=None
    seen_swapchains=set()
    native_last_id=None
    native_reset_count=0
    source_frame_id_present=False
    bad_frames=0
    outside=0
    other_process=0
    guarded_rows=0
    dropped=0
    seq=0
    seen_target_rows=0
    with path.open("r",encoding="utf-8-sig",newline="") as file:
        reader=csv.DictReader(file)
        headers=reader.fieldnames or []
        require(len(headers)==len(set(headers)),
                "duplicate PresentMon CSV headers")
        require(all(k in headers for k in ("Application","ProcessID",
                                          "SwapChainAddress")),
                "not original PresentMon per-process CSV")
        available=[x for x in FRAME_FIELDS if x in headers]
        require(len(available)==1,
                "need exactly one actual displayed interval field "
                "(DisplayedTime or MsBetweenDisplayChange)")
        display_name=available[0]
        if time_column:
            require(time_column in TIME_COLUMNS and time_column in headers,
                    "ambiguous/unsupported capture clock; use seconds or ms timestamp")
            time_name=time_column
        else:
            known=[x for x in TIME_COLUMNS if x in headers]
            require(len(known)==1,
                    "ambiguous capture timestamp; select explicit known time column")
            time_name=known[0]
        require(not {"TimeInQPC","CPUStartQPC"}.issuperset({time_name}),
                "QPC tick frequency unknown; use actual seconds/milliseconds")
        source_frame_id_present="FrameId" in headers
        source_headers=sorted(headers)
        present_elapsed=None
        last_t=-math.inf
        for row in reader:
            require(len(observations)<1_500_000,"too many displayed frames")
            require(None not in row and all(v is not None for v in row.values()),
                    "malformed PresentMon row width")
            name=(row["Application"] or "").lower()
            pid_raw=row["ProcessID"]
            try:pid=int(pid_raw)
            except (TypeError,ValueError):
                raise InvalidCapture("malformed raw ProcessID")
            if pid!=process_id:
                other_process+=1
                continue
            require(name=="left4dead2.exe",
                    "selected PID is not actual L4D2 client process")
            address=row["SwapChainAddress"].strip().lower()
            require(address not in ("","na","0x0"),
                    "missing swapchain identity")
            if swapchain and address!=swapchain.strip().lower():
                continue
            seen_swapchains.add(address)
            seen_target_rows+=1
            t=parse_number(row[time_name],time_name)*TIME_COLUMNS[time_name]
            require(t>=last_t,"raw target process frame timestamp out of order")
            last_t=t
            if not (bounds[0]<=t<bounds[3]):
                outside+=1
                continue
            if "FrameType" in headers:
                frame_type=row["FrameType"].strip()
                require(frame_type=="Application",
                        "frame-generation/repeated frame changes meaning of displayed metric")
            for guard in EVENT_GUARDS:
                if guard in headers:
                    item=row[guard].strip()
                    require(item not in ("","NA") and
                            parse_number(item,guard)==0.0,
                            "lost ETW events or overflowed Presents; run invalid")
            if all(k in headers for k in EVENT_GUARDS):
                guarded_rows+=1
            if source_frame_id_present:
                value=row["FrameId"].strip()
                if value not in ("","NA"):
                    original=int(value)
                    if native_last_id is not None and original<=native_last_id:
                        native_reset_count+=1
                    native_last_id=original
            section=next(k for k,lo,hi in zip(SCENES,bounds,bounds[1:])
                         if lo<=t<hi)
            seq+=1
            value=row[display_name].strip()
            lost=(value in ("","NA","na") or
                  ("Dropped" in headers and row["Dropped"].strip()=="1"))
            if lost:
                dropped+=1
                continue
            period=parse_number(value,display_name)
            require(0<period<60_000,"impossible displayed duration in ms")
            observations.append((seq,section,int(round(period*1000)),t))
    require(seen_target_rows>0 and observations,
            "no original game display events for requested PID and time range")
    require(len(seen_swapchains)==1,
            "multiple swapchains would mix unrelated displayed workloads; pass --swapchain")
    require(all(any(r[1]==section for r in observations) for section in SCENES),
            "need three actual displayed scene sections")
    require({r[1] for r in observations}==set(SCENES),
            "wrong scene section labels")
    ordered=[r[1] for r in observations]
    require([x for i,x in enumerate(ordered) if i==0 or ordered[i-1]!=x]
            ==list(SCENES), "empty/off/on scenes are out of order")
    gap_count=sum(b[0]-a[0]-1 for a,b in zip(observations,observations[1:]))
    # Gaps already count not-displayed raw rows; only leading/trailing
    # omitted rows remain outside that count. Never double count loss.
    unexplained_boundary_loss=max(0,dropped-gap_count)
    metric_kind="displayed_screen_residency" if display_name=="DisplayedTime" \
        else "display_change_interval"
    output=Path(out_csv)
    receipt=Path(out_receipt)
    require(output.resolve()!=receipt.resolve(),"CSV and provenance cannot share path")
    require(not output.exists() and not receipt.exists(),
            "refuse to overwrite original experiment evidence")
    output.parent.mkdir(parents=True,exist_ok=True)
    receipt.parent.mkdir(parents=True,exist_ok=True)
    with output.open("w",encoding="utf-8",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("frame_id","section","frame_us"))
        writer.writerows((fid,section,us) for fid,section,us,_ in observations)
    csv_bytes=output.read_bytes()
    payload={
      "schema":"ldb.m75.presentmon-import.v1",
      "source_kind":"original_presentmon_csv",
      "input_original_sha256":sha(input_bytes),
      "output_m75_csv_sha256":sha(csv_bytes),
      "original_csv":str(path),
      "frame_metric":display_name,
      "metric_semantics":metric_kind,
      "NOT_present_api_interval":True,
      "time_column":time_name,
      "capture_tool":"PresentMon",
      "capture_source":"presented_frame",
      "process_id":process_id,
      "process_name":"left4dead2.exe",
      "swapchain":next(iter(seen_swapchains)),
      "source_header_fields":source_headers,
      "etw_overflow_proven_zero":guarded_rows>0,
      "etw_overflow_missing_fields":[x for x in EVENT_GUARDS
                                     if x not in source_headers],
      "source_native_frame_id_present":source_frame_id_present,
      "native_frame_id_nonmonotonic_events":native_reset_count,
      "selected_raw_rows":seq,
      "included_displayed_rows":len(observations),
      "known_undisplayed_rows":dropped,
      "interior_frame_id_gaps":gap_count,
      "sample_loss_reported_for_m75":unexplained_boundary_loss,
      "other_process_rows_skipped":other_process,
      "out_of_scene_rows_skipped":outside,
      "scene_boundaries_seconds":dict(zip(
          ("empty_start_s","off_start_s","on_start_s","end_s"),bounds)),
      "external_visual_equivalence_not_authenticated":True,
      "external_original_event_trace_not_cryptographically_authenticated":True,
      "game_fps_gain_claim":False,
      "actual_game_frametime_gain_percent":None,
    }
    receipt.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    return payload


def verify_against_original(run,root):
    """Bind a proposed M75 run to original raw CSV, display metric and digest."""
    if run.get("capture_tool")!="PresentMon":
        raise InvalidCapture("unsupported original collector provenance format")
    for key in ("presentmon_raw_csv","presentmon_provenance","samples_csv"):
        require(isinstance(run.get(key),str) and run[key].strip(),
                "missing original display capture source: "+key)
        part=Path(run[key])
        require(not part.is_absolute() and ".." not in part.parts,
                "untrusted capture source path: "+key)
    raw=root/Path(run["presentmon_raw_csv"])
    receipt=root/Path(run["presentmon_provenance"])
    samples=root/Path(run["samples_csv"])
    require(all(p.is_file() and p.stat().st_size>0
                for p in (raw,receipt,samples)),
            "missing original PresentMon CSV / receipt / converted display samples")
    require(raw.stat().st_size<200_000_000 and
            samples.stat().st_size<70_000_000 and
            receipt.stat().st_size<50_000,
            "unbounded actual original capture source")
    obj=json.loads(receipt.read_text(encoding="utf-8"))
    require(obj.get("schema")=="ldb.m75.presentmon-import.v1" and
            obj.get("source_kind")=="original_presentmon_csv" and
            obj.get("NOT_present_api_interval") is True and
            obj.get("capture_source")=="presented_frame" and
            obj.get("process_name")=="left4dead2.exe" and
            obj.get("process_id")==run.get("client_pid") and
            obj.get("capture_tool")=="PresentMon",
            "not verified real-game display collector metadata")
    require(obj.get("frame_metric") in FRAME_FIELDS and
            obj.get("metric_semantics") in (
                "displayed_screen_residency","display_change_interval"),
            "PresentMon source is not a displayed interval")
    require(obj.get("input_original_sha256")==sha(raw.read_bytes()) and
            obj.get("output_m75_csv_sha256")==sha(samples.read_bytes()),
            "raw collector or derived frame CSV SHA mismatch")
    require(obj.get("sample_loss_reported_for_m75")==
            run.get("sample_loss_reported"),
            "collector loss report differs from M75 declared sample loss")
    require(obj.get("etw_overflow_proven_zero") in (False,True),
            "unknown ETW event-loss status")
    return {
        "raw_source_sha256":obj["input_original_sha256"],
        "derived_display_sha256":obj["output_m75_csv_sha256"],
        "captured_game_pid":obj["process_id"],
        "display_metric":obj["frame_metric"],
        "display_swapchain":obj["swapchain"],
        "actual_collector_etw_zero_loss_verified":
            obj["etw_overflow_proven_zero"],
        "native_frame_id_nonmonotonic_events":
            obj["native_frame_id_nonmonotonic_events"],
        "undisplayed_original_rows":obj["known_undisplayed_rows"]
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--presentmon-csv",type=Path,required=True)
    p.add_argument("--scene-boundaries",type=Path,required=True)
    p.add_argument("--process-id",type=int,required=True)
    p.add_argument("--swapchain")
    p.add_argument("--time-column")
    p.add_argument("--out-csv",type=Path,required=True)
    p.add_argument("--out-receipt",type=Path,required=True)
    v=p.parse_args()
    obj=convert(v.presentmon_csv,v.scene_boundaries,
                v.out_csv,v.out_receipt,v.process_id,
                swapchain=v.swapchain,time_column=v.time_column)
    print("S4_M75_PRESENTMON_TRUE_DISPLAY_METRIC_CONVERTED",
          "screen_metric="+obj["frame_metric"],
          "rows="+str(obj["included_displayed_rows"]),
          "etw_loss_verified_zero="+str(obj["etw_overflow_proven_zero"]),
          "game_speedup=unverified")

if __name__=="__main__":
    main()

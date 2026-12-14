#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 P0 read-only original game log witness: Client gap and Host owner Present.

No cross-process timestamp arithmetic, no Host Device/Swapchain count mixing,
no raw COM/HWND/session token in output, no displayed-pixel or Reset claim.
Use only with already recorded logs. No game plugin/driver/runtime changes.
"""
import argparse
import datetime
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

SCHEMA="ldb.s1.m105.p0.owner-present-gap-join.v1"
CLIENT=re.compile(r"M105_GAME_CLIENT_SWAP_PRESENT_(ENTER|ENQUEUED|RETURN|SYNC_TIMEOUT)\b[^\r\n]{0,160}?\bcount=(\d+)\b")
HOST=re.compile(r"M105_GAME_HOST_PRESENT_(ENTER|RETURN)\s+path=(SWAPCHAIN|DEVICE)\s+count=(\d+)\b")
OWNER=re.compile(r"S1_M105_GAME_HOST_PRESENT_OWNER\s+path=(SWAPCHAIN|DEVICE)\s+count=(\d+)\b")
FIELDS=re.compile(r"\b([a-z_]+)=([0-9]+)\b")
CLOCK=re.compile(r"(?:^|\[)(?:(\d{4}-\d\d-\d\d)[ T])?(\d\d):(\d\d):(\d\d)[.,](\d{3,6})(?=\]|\s|$)")
RESET=re.compile(r"M105_GAME_CLIENT_RESET_BLOCKED\s+method=(Reset|ResetEx)\b")
LIMIT=16*1024*1024
SAMPLES=(1,2,3,16,60,120,600)

def stamp(line):
    m=CLOCK.search(line)
    if m is None:return None
    day,h,mn,s,frac=m.groups()
    hour,minute,second=map(int,(h,mn,s))
    if hour>23 or minute>59 or second>59:return None
    value=((hour*60+minute)*60+second)*1000+int((frac+"000")[:3])
    if day:
        try:value+=datetime.date.fromisoformat(day).toordinal()*86400000
        except ValueError:return None
    return value,bool(day)

def gap(a,b):
    # Compare only local Client events from this ONE process log.
    if not a or not b or a["clock"] is None or b["clock"] is None:return None
    x,y=a["clock"],b["clock"]
    if x[1]!=y[1]:return None
    diff=y[0]-x[0]
    if diff<0 or (not x[1] and diff>=12*3600*1000):return None
    return diff

def client_witness(log):
    events=defaultdict(list)
    reset=[]
    for n,line in enumerate(log.splitlines(),1):
        m=CLIENT.search(line)
        if m:
            kind,count=m.groups()
            count=int(count)
            if count in SAMPLES:
                events[(kind,count)].append({"line":n,"clock":stamp(line)})
        if RESET.search(line):reset.append(n)
    def single(kind,count):
        rows=events.get((kind,count),[])
        return rows[0] if len(rows)==1 else None
    duplicate=any(len(rows)>1 for rows in events.values())
    r1,r2=single("RETURN",1),single("RETURN",2)
    e1,e2=single("ENTER",1),single("ENTER",2)
    ret_delta=None if duplicate else gap(r1,r2)
    between=None if duplicate else gap(r1,e2)
    within1=None if duplicate else gap(e1,r1)
    within2=None if duplicate else gap(e2,r2)
    if duplicate:state="DUPLICATE_CLIENT_PRESENT_COUNTER_AMBIGUOUS"
    elif ret_delta is None:state="CLIENT_SAME_CLOCK_EVIDENCE_INSUFFICIENT"
    elif between is not None and within1 is not None and within2 is not None:
        state="CLIENT_TWO_SAMPLED_PRESENT_SEGMENTS_LOCATED_CAUSE_UNKNOWN"
    else:state="CLIENT_PRESENT_RETURNS_SEPARATED_INNER_SPAN_UNKNOWN"
    return {
        "stage":state,
        "return1_to_return2_ms":ret_delta,
        "return1_to_enter2_ms":between,
        "present1_enter_to_return_ms":within1,
        "present2_enter_to_return_ms":within2,
        "reset_blocked_event_count":len(reset),
        "reset_blocked_after_return2":
            None if not r2 or not reset or duplicate
            else all(n>r2["line"] for n in reset),
        "sampled_counter_reused_or_duplicate":duplicate,
        "client_clock_is_independent_from_host":True,
        "delay_root_cause_proven":False,
    }

ROUTE_FLAGS=("hwnd_alive","window_client_area","window_visible",
             "window_host_process","window_monitor","window_focus_match",
             "window_override","present_params","backbuffer_valid",
             "surface_equal_size")
ROUTE_DIMS=("backbuffer_width","backbuffer_height","client_width",
            "client_height")
ROUTE_DETAILS=ROUTE_FLAGS+ROUTE_DIMS+("swap_effect","backbuffer_format")

def window_route_stage(fields,authenticated):
    """Read-only original Host target metadata, never physical pixels.

    A sampled window can be invisible, cross-process, scaled, or RT0 can be
    offscreen legitimately. Distinguish candidates from causes. Missing
    fields from older/flag-OFF logs mean UNINSTRUMENTED, NOT incorrect HWND.
    """
    if not authenticated:
        return "S1_WINDOW_ROUTE_OWNER_UNATTRIBUTED"
    if any(key not in fields for key in ROUTE_DETAILS):
        return "S1_WINDOW_ROUTE_UNINSTRUMENTED_LEGACY_LOG"
    if any(fields[key] not in (0,1) for key in ROUTE_FLAGS):
        return "S1_WINDOW_ROUTE_BOOL_FIELD_INVALID"
    if fields["backbuffer_valid"] and not (
            fields["backbuffer_width"]>0 and fields["backbuffer_height"]>0):
        return "S1_BACKBUFFER_VALIDITY_INCONSISTENT"
    if fields["hwnd_alive"]==0:
        return "S1_PRESENT_WINDOW_NOT_ALIVE_CANDIDATE"
    if fields["window_client_area"]==0 or (
            fields["client_width"]==0 or fields["client_height"]==0):
        return "S1_PRESENT_WINDOW_CLIENT_AREA_MISSING_CANDIDATE"
    if fields["present_params"]==0 or fields["backbuffer_valid"]==0:
        return "S1_PRESENTABLE_BACKBUFFER_NOT_READY_CANDIDATE"
    if fields["window_visible"]==0:
        return "S1_PRESENT_WINDOW_NOT_VISIBLE_CANDIDATE"
    if fields["window_monitor"]==0:
        return "S1_PRESENT_WINDOW_WITHOUT_MONITOR_CANDIDATE"
    return "S1_HOST_WINDOW_AND_BACKBUFFER_TARGET_METADATA_READY_NOT_PIXELS"

def host_witness(log):
    events=defaultdict(lambda:defaultdict(list))
    # The existing Host has TWO INDEPENDENT Present counters, including
    # when Device::Present forwards to Swapchain::Present. Never join by
    # count alone; also require strict line-order of ENTER/OWNER/RETURN.
    for n,line in enumerate(log.splitlines(),1):
        o=OWNER.search(line)
        h=HOST.search(line)
        if o:
            path,count=o.groups()
            events[(path,int(count))]["OWNER"].append((n,line))
        elif h:
            kind,path,count=h.groups()
            events[(path,int(count))][kind].append((n,line))
    out=[]
    authenticated=[]
    for (path,count),kinds in sorted(events.items()):
        enter,owner,returned=(kinds["ENTER"],kinds["OWNER"],kinds["RETURN"])
        dup=any(len(v)>1 for v in (enter,owner,returned))
        fields=dict((key,int(value)) for key,value in FIELDS.findall(owner[0][1])) if len(owner)==1 else {}
        auth=fields.get("authenticated")
        zero_tags=(fields.get("session_tag",0)==0 and
                   fields.get("swapchain_tag",0)==0 and
                   fields.get("window_tag",0)==0 and
                   fields.get("stream",0)==0 and fields.get("epoch",0)==0)
        stage=None
        if dup:stage="AMBIGUOUS_REUSED_HOST_PATH_COUNTER"
        elif len(enter)!=1 or len(returned)!=1:
            stage="HOST_PRESENT_ENTER_RETURN_PAIR_INCOMPLETE"
        elif not enter[0][0]<returned[0][0]:
            stage="HOST_PRESENT_ENTER_RETURN_ORDER_INVALID"
        elif not owner:
            stage="S1_OWNER_AUDIT_MISSING_OR_OFF"
        elif not enter[0][0]<owner[0][0]<returned[0][0]:
            stage="S1_OWNER_PROBE_OUTSIDE_MATCHED_PRESENT"
        elif "phase=BEFORE_PRESENT_ON_BACKEND" not in owner[0][1]:
            stage="S1_OWNER_EXECUTION_PHASE_UNKNOWN"
        elif auth==0 and not zero_tags:
            stage="UNAUTHENTICATED_OWNER_HAS_NONZERO_TAGS"
        elif auth==0:stage="S1_PRESENT_ORIGINAL_OWNER_UNKNOWN"
        elif auth!=1:stage="S1_OWNER_AUTH_VALUE_UNKNOWN"
        elif not all(fields.get(k,0)>0 for k in (
            "session_tag","stream","epoch","swapchain_tag")):
            stage="S1_AUTHENTICATED_OWNER_METADATA_INCOMPLETE"
        elif fields.get("window_tag",0)==0 and fields.get("hwnd_alive",0)==1:
            stage="S1_WINDOW_RESOLVED_BUT_WINDOW_TAG_MISSING"
        else:stage="S1_ORIGINAL_HOST_DEVICE_TARGET_AUTHENTICATED_METADATA_ONLY"
        valid=stage=="S1_ORIGINAL_HOST_DEVICE_TARGET_AUTHENTICATED_METADATA_ONLY"
        route=window_route_stage(fields,valid)
        has_route_fields=all(k in fields for k in ROUTE_DETAILS)
        out.append({"path":path.lower(),"sample_count":count,"stage":stage,
                    "window_target_route_stage":route,
                    "window_route_metadata_complete":bool(valid and has_route_fields),
                    "target_window_owns_host_process":
                       (bool(fields["window_host_process"]) if valid and
                        has_route_fields else None),
                    "target_window_explicit_override":
                       (bool(fields["window_override"]) if valid and
                        has_route_fields else None),
                    "backbuffer_matches_window_client_dimensions":
                       (bool(fields["backbuffer_width"]==fields["client_width"] and
                        fields["backbuffer_height"]==fields["client_height"])
                        if valid and has_route_fields else None),
                    "rt0_same_as_presentable_backbuffer":
                       (bool(fields.get("rt0_is_backbuffer",0)) if valid and
                        has_route_fields else None),
                    "physical_target_window_onscreen_changed_proven":False,
                    "has_enter":bool(enter),"has_return":bool(returned),
                    "original_device_owner_authenticated":valid,
                    "backend_present_return_hr":
                        (dict(FIELDS.findall(returned[0][1])).get("hr")
                         if len(returned)==1 else None),
                    "physical_display_changed_proven":False})
        if valid:
            authenticated.append({"path":path,"line":owner[0][0],
                "count":count,
                "session":fields["session_tag"],
                "stream":fields["stream"],"epoch":fields["epoch"],
                "swapchain":fields["swapchain_tag"],
                "window":fields.get("window_tag",0)})
    transitions=[]
    for path in ("DEVICE","SWAPCHAIN"):
        candidates=sorted((v for v in authenticated if v["path"]==path),
                          key=lambda v:v["line"])
        for before,after in zip(candidates,candidates[1:]):
            changed=(before["session"]!=after["session"] or
                     before["epoch"]!=after["epoch"] or
                     before["stream"]!=after["stream"])
            if changed:
                transitions.append({
                    "path":path.lower(),
                    "from_sample_count":before["count"],
                    "to_sample_count":after["count"],
                    "same_window_token_nonzero":
                        bool(before["window"] and before["window"]==after["window"]),
                    "same_swapchain_token_nonzero":
                        bool(before["swapchain"]==after["swapchain"]),
                    "device_session_or_epoch_changed":True,
                    "genuine_reset_event_proven":False,
                    "on_screen_continuity_proven":False,
                })
    return {
        "sampled_original_host_paths":out[:64],
        "path_sample_count":len(out),
        "truncated_sample_report":len(out)>64,
        "authenticated_metadata_samples":len(authenticated),
        "candidate_session_epoch_transitions":transitions[:32],
        "transition_report_truncated":len(transitions)>32,
        "original_com_d3d9_owner_proven_in_game":False,
        "physical_display_changed_proven":False,
        "present_s_ok_is_pixel_proof":False,
        "raw_session_window_com_tokens_emitted":False,
    }

def analyze(client,host):
    if len(client.encode("utf-8"))>LIMIT or len(host.encode("utf-8"))>LIMIT:
        raise ValueError("refuse oversized original session")
    return {"schema":SCHEMA,
            "client":client_witness(client),
            "host":host_witness(host),
            "client_host_clock_subtraction_allowed":False,
            "client_host_present_counter_join_allowed":False,
            "same_game_session_independently_proven":False,
            "moving_pixels_independently_proven":False,
            "reset_completed_in_game_proven":False,
            "gameplay_freeze_fixed_proven":False}

def analyze_zip(path):
    paired=defaultdict(dict)
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            p=PurePosixPath(info.filename)
            if p.is_absolute() or ".." in p.parts or "\\" in info.filename:
                raise ValueError("reject noncanonical ZIP path")
            if p.name not in ("bridge-client.log","bridge-host-x64.log"):
                continue
            if info.is_dir() or info.file_size>LIMIT:
                raise ValueError("reject oversized/nonfile original log")
            typ="client" if p.name=="bridge-client.log" else "host"
            folder=str(p.parent)
            if folder not in paired and len(paired)>=8:
                raise ValueError("too many original sessions in bundle")
            if typ in paired[folder]:raise ValueError("duplicate original log")
            with z.open(info) as stream:data=stream.read(LIMIT+1)
            if len(data)>LIMIT:raise ValueError("oversized original log body")
            paired[folder][typ]=data.decode("utf-8-sig","replace")
    if not paired:raise ValueError("no matching original LDB logs")
    result=[]
    for i,(_,record) in enumerate(sorted(paired.items()),1):
        if "client" not in record or "host" not in record:
            row={"schema":SCHEMA,"status":"MISSING_PAIRED_ORIGINAL_LOG",
                 "moving_pixels_independently_proven":False}
        else:row=analyze(record["client"],record["host"])
        row["session_index"]=i
        result.append(row)
    return {"schema":"ldb.s1.m105.p0.owner-present-gap-bundle.v1",
            "session_count":len(result),"sessions":result,
            "cross_session_events_joined":False,
            "player_logs_or_private_paths_in_output":False,
            "moving_pixels_independently_proven":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("original_client_log_or_zip",type=Path)
    p.add_argument("original_host_log",type=Path,nargs="?")
    a=p.parse_args()
    if a.original_client_log_or_zip.suffix.lower()==".zip":
        if a.original_host_log is not None:
            p.error("ZIP mode accepts only one original LDB bundle")
        result=analyze_zip(a.original_client_log_or_zip)
    else:
        if a.original_host_log is None:
            p.error("must supply original paired Host64 log")
        c=a.original_client_log_or_zip.read_bytes()
        h=a.original_host_log.read_bytes()
        if max(len(c),len(h))>LIMIT:
            raise ValueError("oversized original session")
        result=analyze(c.decode("utf-8-sig","replace"),
                       h.decode("utf-8-sig","replace"))
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":
    main()

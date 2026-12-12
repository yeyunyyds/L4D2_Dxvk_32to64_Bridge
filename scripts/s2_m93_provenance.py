#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 M93 strict same-session Client raw->queue->Host consumed->reply join.

Analysis-only. Consumes opt-in records emitted AFTER original source/Host
operations; never allocates UIDs, deletes commands, or invents missing result.
If any original Client/Host event seam isn't instrumented, outcome UNKNOWN.
"""
from __future__ import annotations
import argparse
import collections
import json
import re
from pathlib import Path

SCHEMA="ldb.s2.m93.true-provenance.v1"
REPORT="ldb.s2.m93.correlated.v1"
DLL_SHA="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
FAMILIES=("vsF","vsI","vsB","psF","psI","psB","tex")
BRANCHES=("VS_FLOAT_EARLY_A","VS_FLOAT_EARLY_B")
TAGS=("api","skip","queued","source_failed","client_result","host_consumed")
DISPATCH=("generic","native")
MAX_U32=(1<<32)-1
BUILD=re.compile(r"ldb-pscs-c53-host\+[a-z0-9]{8,64}$")
SESSION=re.compile(r"[0-9a-zA-Z_-]{8,128}$")

def require(condition,what):
    if not condition:raise ValueError("S2 M93 provenance FAIL CLOSED: "+what)

def u32(v):
    return type(v) is int and 0<=v<=MAX_U32

def integer(v):
    return type(v) is int and -(1<<31)<=v<(1<<31)

def load(text,role):
    try:
        lines=[(i,json.loads(line)) for i,line in enumerate(text.splitlines(),1)
               if line.strip()]
    except json.JSONDecodeError as exc:
        raise ValueError("S2 M93 provenance FAIL CLOSED: no source events with exact JSONL schema") from exc
    require(len(lines)>1,"no source events")
    head=lines[0][1]
    require(isinstance(head,dict) and set(head)=={
        "kind","schema","role","source_build_id","dxvk_sha256",
        "session_id","client_pid","host_pid"},
        "exact original process header fields required")
    require(head["kind"]=="header" and head["schema"]==SCHEMA and
            head["role"]==role and head["dxvk_sha256"]==DLL_SHA and
            bool(BUILD.fullmatch(head["source_build_id"])) and
            bool(SESSION.fullmatch(head["session_id"])) and
            u32(head["client_pid"]) and head["client_pid"]>0 and
            u32(head["host_pid"]) and head["host_pid"]>0,
            "not pinned actual-source official DXVK261 Client/Host session")
    seen=0
    values=[]
    for line_number,e in lines[1:]:
        require(isinstance(e,dict) and e.get("kind") in TAGS,
                f"invalid typed event at line {line_number}")
        require(u32(e.get("seq")) and e["seq"]==seen+1,
                f"source/Host local event sequence gap at {line_number}")
        seen=e["seq"]
        kind=e["kind"]
        require((role=="client")!=(kind=="host_consumed"),
                "Host and Client event namespace accidentally mixed")
        if kind=="api":
            required={"kind","seq","call_id","family","device","epoch"}
            require(set(e)==required and e["family"] in FAMILIES and
                    all(u32(e[k]) for k in ("call_id","device","epoch")),
                    "bad raw API provenance or absent call identity")
        elif kind=="skip":
            required={"kind","seq","call_id","branch","hresult"}
            require(set(e)==required and e["branch"] in BRANCHES and
                    u32(e["call_id"]) and integer(e["hresult"]),
                    "unproven early return cannot be called a real skip")
        elif kind=="queued":
            required={"kind","seq","call_id","uid","dispatch",
                      "device","epoch","expects_reply"}
            require(set(e)==required and e["dispatch"] in DISPATCH and
                    type(e["expects_reply"]) is bool and
                    all(u32(e[k]) for k in ("call_id","uid","device","epoch")),
                    "queue lacks actual UID/native-generic/reply provenance")
        elif kind=="source_failed":
            required={"kind","seq","call_id","hresult"}
            require(set(e)==required and u32(e["call_id"]) and
                    integer(e["hresult"]),
                    "failed original API needs original HRESULT, no UID")
        elif kind=="client_result":
            required={"kind","seq","uid","hresult"}
            require(set(e)==required and u32(e["uid"]) and
                    integer(e["hresult"]),"original source result malformed")
        elif kind=="host_consumed":
            required={"kind","seq","uid","dispatch","family","device",
                      "epoch","hresult","success"}
            require(set(e)==required and e["dispatch"] in DISPATCH and
                    e["family"] in FAMILIES and
                    type(e["success"]) is bool and
                    integer(e["hresult"]) and
                    all(u32(e[k]) for k in ("uid","device","epoch")),
                    "Host event not an actual typed consumed command")
        values.append(e)
    return head,values

def correlate(client_text,host_text):
    c,e=load(client_text,"client")
    h,f=load(host_text,"host")
    require(c==dict(h,role="client"),"Client and Host session/build/PID/DXVK mismatch")
    calls={}
    queued={}
    client_results={}
    host={}
    for v in e:
        kind=v["kind"]
        if kind=="api":
            key=v["call_id"]
            require(key not in calls,"duplicate API call_id across Client threads")
            calls[key]={"event":v,"terminal":None}
        elif kind in ("skip","source_failed","queued"):
            key=v["call_id"]
            require(key in calls,"terminal API event without original raw invocation")
            current=calls[key]
            require(current["terminal"] is None,"one API cannot have two outcomes")
            require(v["seq"]>current["event"]["seq"],
                    "API terminal event occurred before raw source invocation")
            if kind=="skip":
                require(current["event"]["family"]=="vsF",
                        "no actual preexisting skip other than VSFloat")
            if kind=="queued":
                require(current["event"]["device"]==v["device"] and
                        current["event"]["epoch"]==v["epoch"],
                        "queued device/Reset epoch changed during source call")
                require(v["uid"] not in queued,"duplicate queued source UID")
                queued[v["uid"]]=(key,v)
            current["terminal"]=v
        elif kind=="client_result":
            require(v["uid"] not in client_results,"duplicate original reply UID")
            client_results[v["uid"]]=v
    for v in f:
        key=v["uid"]
        require(key not in host,"same session Host consumed duplicate UID")
        host[key]=v
    counts={family:{
       "raw":0,"already_filtered":0,"queued_generic":0,"queued_native":0,
       "source_failed":0,"source_outcome_unknown":0,
       "host_consumed_exact_match":0,"host_unverified_or_missing":0,
       "original_reply_expected":0,"original_reply_confirmed":0,
       "original_reply_missing_or_not_measured":0,
       "new_safe_suppressions_proven":0,
    } for family in FAMILIES}
    mismatches=[]
    for call_id,op in calls.items():
        source=op["event"];family=source["family"]
        counter=counts[family];counter["raw"]+=1
        terminal=op["terminal"]
        if terminal is None:
            counter["source_outcome_unknown"]+=1
            continue
        kind=terminal["kind"]
        if kind=="skip":
            counter["already_filtered"]+=1
        elif kind=="source_failed":
            counter["source_failed"]+=1
        elif kind=="queued":
            counter["queued_"+terminal["dispatch"]]+=1
            result=host.get(terminal["uid"])
            if result is None or not result["success"]:
                counter["host_unverified_or_missing"]+=1
            else:
                same=(result["family"]==family and
                      result["dispatch"]==terminal["dispatch"] and
                      result["device"]==source["device"] and
                      result["epoch"]==source["epoch"])
                if same:counter["host_consumed_exact_match"]+=1
                else:mismatches.append({"call_id":call_id,"uid":terminal["uid"],
                                         "reason":"Host identity/Native route mismatched"})
            if terminal["expects_reply"]:
                counter["original_reply_expected"]+=1
                source_reply=client_results.get(terminal["uid"])
                if source_reply is None or result is None or not result["success"]:
                    counter["original_reply_missing_or_not_measured"]+=1
                elif source_reply["hresult"]==result["hresult"] and same:
                    counter["original_reply_confirmed"]+=1
                else:
                    mismatches.append({"call_id":call_id,"uid":terminal["uid"],
                                       "reason":"original Client HRESULT vs Host HRESULT mismatch"})
    for uid,reply in client_results.items():
        require(uid in queued,"original reply without known successful Client queue")
        require(queued[uid][1]["expects_reply"],
                "unexpected actual Client reply after async source queue")
    # Host may observe other non-setter commands not present in this typed
    # seven-family ledger. Do not infer those command counts or UID gaps.
    orphans=sorted(set(host)-set(queued))
    valid=(len(mismatches)==0)
    totals={key:sum(z[key] for z in counts.values()) for key in
            next(iter(counts.values()))}
    require(totals["raw"]==
            totals["already_filtered"]+totals["queued_generic"]+
            totals["queued_native"]+totals["source_failed"]+
            totals["source_outcome_unknown"],
            "source outcomes not partitioned exactly")
    result={
      "schema":REPORT,
      "source_build_id":c["source_build_id"],
      "dxvk_sha256":DLL_SHA,
      "session_id":c["session_id"],
      "client_pid":c["client_pid"],"host_pid":c["host_pid"],
      "source_seven_family":counts,"totals":totals,
      "unknown_orphan_host_consumes":len(orphans),
      "orphan_host_uids_sample":orphans[:16],
      "identity_or_original_hresult_mismatches":mismatches,
      "source_host_reply_consistency_verified":valid,
      "source_to_host_all_state_setters_proven":(
          valid and totals["source_outcome_unknown"]==0 and
          totals["host_unverified_or_missing"]==0 and
          totals["original_reply_missing_or_not_measured"]==0 and
          not orphans),
      "existing_skips_are_not_new_elision":True,
      "candidate_state_equal":None,
      "new_safe_elision_proven":False,
      "actual_pscs_physical_bytes_per_family":None,
      "actual_game_fps":None,
      "actual_game_p99":None,
      "warning":(
         "This only correlates logged seven-family events by original UID. "
         "Absent actual Client Native publish/Host consume/result hooks means "
         "UNKNOWN, not zero. Same-session match is necessary but not sufficient "
         "to prove safe new suppression, immutable original returns or P99."
      )
    }
    if not valid:
        raise ValueError("S2 M93 provenance mismatch: "+
                         json.dumps(mismatches[:8],sort_keys=True))
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--client",required=True,type=Path)
    p.add_argument("--host",required=True,type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    result=correlate(a.client.read_text(encoding="utf-8"),
                     a.host.read_text(encoding="utf-8"))
    txt=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if a.out:
        if a.out.exists():raise ValueError("S2 M93 never overwrites original report")
        a.out.write_text(txt,encoding="utf-8")
    else:print(txt,end="")

if __name__=="__main__":main()

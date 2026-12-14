#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent read-only ORIGINAL game Host SwapChain Link->Owner->Present join.

Never mix DEVICE and SWAPCHAIN counters, cross-process clocks, older
sessions, or offscreen/backbuffer metadata with physically displayed pixels.
No original handle, HWND, PID or COM pointer is written to JSON.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

SCHEMA="ldb.m105.p0.real-host-original-swapchain-link-owner-present-join.v1"
LIMIT=16*1024*1024
ENTER=re.compile(r"\bM105_GAME_HOST_PRESENT_ENTER\s+path=SWAPCHAIN\s+count=(\d+)\b")
LINK=re.compile(r"\bM105_GAME_HOST_SWAP_LINK\s+path=SWAPCHAIN\s+count=(\d+)\b")
OWNER=re.compile(r"\bS1_M105_GAME_HOST_PRESENT_OWNER\s+path=SWAPCHAIN\s+count=(\d+)\b")
RETURN=re.compile(r"\bM105_GAME_HOST_PRESENT_RETURN\s+path=SWAPCHAIN\s+count=(\d+)\b")
FIELDS=re.compile(r"\b([a-z_]+)=([0-9]+)\b")
SAMPLES=(1,2,3,16,60,120,600)
REQUIRED_LINK=("link_seen","preowner_link","link_uid","map_match",
               "chain_match","owner_match","authenticated")
REQUIRED_OWNER=("authenticated","session_tag","stream","epoch",
                "swapchain_tag","phase")
PHASE="phase=BEFORE_PRESENT_ON_BACKEND"
LINK_PHASE="phase=BEFORE_PRESENT_ON_ORIGINAL_READER"

def fields(line):
    return {key:int(value) for key,value in FIELDS.findall(line)}

def inspect(text):
    rows=defaultdict(lambda:defaultdict(list))
    for lineno,line in enumerate(text.splitlines(),1):
        for key,regex in (("ENTER",ENTER),("LINK",LINK),("OWNER",OWNER),("RETURN",RETURN)):
            m=regex.search(line)
            if m and int(m.group(1)) in SAMPLES:
                rows[int(m.group(1))][key].append((lineno,line))
    out=[]
    for count in sorted(rows):
        phases=rows[count]
        duplicates=any(len(phases[k])>1 for k in ("ENTER","LINK","OWNER","RETURN"))
        e=phases["ENTER"];l=phases["LINK"];o=phases["OWNER"];rr=phases["RETURN"]
        lf=fields(l[0][1]) if len(l)==1 else {}
        of=fields(o[0][1]) if len(o)==1 else {}
        rf=fields(rr[0][1]) if len(rr)==1 else {}
        if duplicates:
            stage="AMBIGUOUS_REUSED_HOST_SWAPCHAIN_COUNTER"
        elif not l:
            stage="NOT_INSTRUMENTED_OR_LINK_WITNESS_ABSENT"
        elif len(e)!=1 or len(o)!=1 or len(rr)!=1:
            stage="INCOMPLETE_ORIGINAL_HOST_SWAPCHAIN_PRESENT"
        elif not (e[0][0]<l[0][0]<o[0][0]<rr[0][0]):
            stage="UNTRUSTED_ORIGINAL_HOST_EVENT_ORDER"
        elif (not all(key in lf for key in REQUIRED_LINK) or
              not all(key in of for key in REQUIRED_OWNER) or
              LINK_PHASE not in l[0][1] or PHASE not in o[0][1] or
              "hr" not in rf or of.get("authenticated") not in (0,1) or
              lf.get("authenticated") not in (0,1)):
            stage="UNTRUSTED_OR_INCOMPLETE_LINK_OWNER_FIELDS"
        elif not lf["link_seen"]:
            stage="ACTUAL_HOST_LINK_NOT_RECORDED"
        elif not lf["map_match"]:
            stage="ACTUAL_HOST_MAP_CHANGED_SINCE_LINK"
        elif not lf["chain_match"]:
            stage="PRESENT_RECEIVER_DIFFERS_FROM_LINKED_CHAIN"
        elif not lf["owner_match"] or not lf["authenticated"] or not of["authenticated"]:
            stage="NOT_AUTHENTICATED_TO_CURRENT_S3_HOSTOWNER"
        elif lf["preowner_link"] not in (0,1):
            stage="INVALID_PREOWNER_LINK_CLASSIFICATION"
        elif not (of["session_tag"] and of["stream"] and of["epoch"] and
                  of["swapchain_tag"]):
            stage="MISSING_OR_UNATTRIBUTED_HOSTOWNER_SESSION"
        elif rf["hr"] != 0:
            stage="ACTUAL_HOST_SWAPCHAIN_BACKEND_PRESENT_FAILED"
        else:
            stage="ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED"
        out.append({
           "count":count,
           "stage":stage,
           "link_happened_before_hostowner":
               lf.get("preowner_link") if stage==
               "ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED" else None,
           "original_host_link_uid":
               lf.get("link_uid") if stage==
               "ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED" else None,
           "same_original_host_fifo_line_order_required":True,
           "original_production_host_gpD3DSwapChains_link_attested":
               stage=="ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED",
           "actual_host_present_backend_api_returned_sok":
               stage=="ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED",
           "client32_present_uid_matched":False,
           "physical_windows_compositor_frames_proven":False,
           "game_main_menu_pixels_changed_proven":False,
        })
    return {
      "schema":SCHEMA,
      "records":out,
      "sampled_swapchain_counts_checked":[x["count"] for x in out],
      "device9_present_events_ignored":True,
      "cross_process_clock_join_attempted":False,
      "raw_hwnd_pid_com_printed":False,
      "actual_game_log_supplied":bool(text.strip()),
      "actual_client32_link_uid_join_proven":False,
      "physical_windows_compositor_frames_proven":False,
      "game_freeze_fixed_proven":False,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host_log",type=Path)
    args=parser.parse_args()
    if args.host_log.stat().st_size>LIMIT:
        raise SystemExit("Host log too large for bounded single-session audit")
    blob=args.host_log.read_bytes()
    if len(blob)>LIMIT:
        raise SystemExit("Host log too large")
    print(json.dumps(inspect(blob.decode("utf-8",errors="replace")),
                     sort_keys=True,indent=2))
if __name__=="__main__":
    main()

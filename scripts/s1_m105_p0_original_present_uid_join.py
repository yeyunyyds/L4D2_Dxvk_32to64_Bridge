#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 M105: fail-closed ORIGINAL Client32 Present UID -> Host64 SwapChain UID.

This joins TWO original logs supplied as one purported session. Link provenance
is independently checked against existing M #121 + #123 analyzers. A UID match
is physical FIFO API provenance only, NEVER proof of displayed DWM pixels.
"""
import argparse
import json
import re
from collections import Counter,defaultdict
from pathlib import Path

import m105_p0_actual_host_swap_link_join as host_link
import m105_p0_client_host_swapchain_link_uid_join as client_link

LIMIT=host_link.LIMIT
SCHEMA="ldb.s1.m105.p0.original-client32-host64-present-uid-v1"
SAMPLES=set(host_link.SAMPLES)
C=re.compile(r"\bS1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE\s+count=(\d+)\s+original_uid=(\d+)\s+source_scope_closed=1\s+host_delivered=0\b")
H_ENTER=re.compile(r"\bM105_GAME_HOST_PRESENT_ENTER\s+path=SWAPCHAIN\s+count=(\d+)\s+original_uid=(\d+)\b")
H_RETURN=re.compile(r"\bM105_GAME_HOST_PRESENT_RETURN\s+path=SWAPCHAIN\s+count=(\d+)\s+hr=(\d+)\s+original_uid=(\d+)\b")
C_ANY=re.compile(r"\bS1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE\b")
H_ANY=re.compile(r"\bM105_GAME_HOST_PRESENT_(ENTER|RETURN)\s+path=SWAPCHAIN\s+count=(\d+)\b")
SUCCESS="ORIGINAL_CLIENT32_HOST64_PRESENT_UID_WITH_LINK_AND_OWNER_ATTESTED"

def extract(text,rx):
    return [(line,tuple(int(x) for x in m.groups())) for line,row in enumerate(text.splitlines(),1) if (m:=rx.search(row))]

def inspect(client,host):
    if max(len(client.encode("utf-8")),len(host.encode("utf-8")))>LIMIT:
        raise ValueError("refuse oversize purported single-session logs")
    cl=extract(client,C)
    he=extract(host,H_ENTER)
    hr=extract(host,H_RETURN)
    malformed_client=len(C_ANY.findall(client))!=len(cl)
    malformed_host=len(H_ANY.findall(host))!=len(he)+len(hr)
    client_uids=Counter(uid for _,(count,uid) in cl)
    client_counts=Counter(count for _,(count,uid) in cl)
    host_uid_counts=Counter(uid for _,(_,uid) in he)
    enters=defaultdict(list)
    returns=defaultdict(list)
    for line,(count,uid) in he:enters[count].append((line,uid))
    for line,(count,result,uid) in hr:returns[count].append((line,result,uid))
    previous=client_link.inspect(client,host)
    host_records={rec["count"]:rec for rec in host_link.inspect(host)["records"]}
    linked={rec["host_swapchain_count"]:rec for rec in previous["records"]}
    result=[]
    for count in sorted(set(enters)|set(returns)|set(host_records)):
        if count not in SAMPLES:continue
        e=enters[count];r=returns[count]
        pre=host_records.get(count,{})
        lk=linked.get(count,{})
        provenance=(pre.get("stage")=="ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED")
        link_uid=(lk.get("original_client32_host64_link_uid_attested") is True)
        source_count=None
        stage="HOST_PRESENT_UID_INSTRUMENTATION_INCOMPLETE"
        matched=False
        if malformed_host or len(e)!=1 or len(r)!=1:
            stage="HOST_PRESENT_UID_MISSING_DUPLICATE_OR_MALFORMED"
        elif e[0][0]>=r[0][0]:
            stage="HOST_PRESENT_UID_EVENT_ORDER_INVALID"
        elif e[0][1]!=r[0][2]:
            stage="HOST_ENTER_RETURN_ORIGINAL_UID_MISMATCH"
        elif r[0][1]!=0:
            stage="HOST_PRESENT_BACKEND_HRESULT_NOT_S_OK"
        elif malformed_client:
            stage="CLIENT_PRESENT_UID_SOURCE_INSTRUMENTATION_MALFORMED"
        elif not provenance:
            stage="PRODUCTION_HOST_SWAPCHAIN_MAP_OR_OWNER_NOT_ATTESTED"
        elif host_uid_counts[e[0][1]]!=1:
            stage="HOST_ORIGINAL_PRESENT_UID_REUSED_AMBIGUOUS"
        elif client_uids[e[0][1]]!=1:
            stage=("CLIENT_PRESENT_UID_NOT_SAMPLED" if not client_uids[e[0][1]]
                   else "CLIENT_ORIGINAL_PRESENT_UID_DUPLICATE_AMBIGUOUS")
        else:
            source_count=next(c for _,(c,uid) in cl if uid==e[0][1])
            if client_counts[source_count]!=1:
                stage="CLIENT_PRESENT_SAMPLE_COUNTER_DUPLICATED"
            elif not link_uid:
                stage="ORIGINAL_CLIENT_PRESENT_UID_CORRELATED_BUT_LINK_UNPROVEN"
            else:
                stage=SUCCESS
                matched=True
        result.append({
            "host_swapchain_count":count,
            "client_source_sample_count":source_count,
            "stage":stage,
            "same_original_fifo_present_uid_attested":matched,
            "original_client_implicit_link_uid_attested":bool(link_uid),
            "actual_production_host_swapchain_map_owner_attested":bool(provenance),
            "host_backend_present_returned_s_ok":bool(len(r)==1 and r[0][1]==0),
            "different_client_host_present_counters_are_not_equated":True,
            "physical_compositor_frames_proven":False,
            "freeze_repaired_proven":False,
        })
    return {
        "schema":SCHEMA,
        "records":result,
        "client_present_source_samples":len(cl),
        "host_swapchain_enter_uid_samples":len(he),
        "host_swapchain_return_uid_samples":len(hr),
        "matched_original_present_uid_with_production_host_provenance":any(
            r["same_original_fifo_present_uid_attested"] for r in result),
        "caller_claimed_same_session_not_independently_authenticated":True,
        "host_device_present_counter_equated_to_swapchain":False,
        "client_host_wall_clocks_subtracted":False,
        "raw_uids_handles_com_hwnd_output":False,
        "real_game_session_executed_by_analyzer":False,
        "physical_displayed_pixels_proven":False,
        "frozen_menu_fixed_proven":False,
    }

def read(path):
    if path.stat().st_size>LIMIT:raise ValueError("original log too large")
    data=path.read_bytes()
    if len(data)>LIMIT:raise ValueError("original log too large")
    return data.decode("utf-8-sig",errors="replace")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("original_client_log",type=Path)
    p.add_argument("original_host_log",type=Path)
    a=p.parse_args()
    print(json.dumps(inspect(read(a.original_client_log),read(a.original_host_log)),
                     indent=2,sort_keys=True))

if __name__=="__main__":
    main()

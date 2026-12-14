#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict x86 original implicit LinkSwapchain UID vs real Host original map UID.

Requires logs supplied as ONE matched Client/Host game session. Does not
subtract process wall clocks or equate Client/Host Present counts. Does not
prove actual displayed pixels even if all internal ownership gates pass.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
import m105_p0_actual_host_swap_link_join as host_audit

SCHEMA="ldb.m105.p0.original-client-host-link-uid-provenance.v1"
LIMIT=host_audit.LIMIT
CLIENT=re.compile(r"\bM105_GAME_CLIENT_SWAP_LINK_SOURCE\s+uid=(\d+)"
                  r"\s+source_scope_closed=1\s+host_delivered=0\b")
CLIENT_ANY=re.compile(r"\bM105_GAME_CLIENT_SWAP_LINK_SOURCE\b")

def inspect(client_text,host_text):
    clientLinks=[int(m.group(1)) for m in CLIENT.finditer(client_text)]
    malformed=CLIENT_ANY.findall(client_text)
    counts=Counter(clientLinks)
    host=host_audit.inspect(host_text)
    records=[]
    for rec in host["records"]:
        uid=rec.get("original_host_link_uid")
        hostGood=rec["stage"]==(
            "ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED")
        matched=hostGood and uid is not None and counts.get(uid,0)==1 and (
            len(malformed)==len(clientLinks))
        if not hostGood:
            stage="ORIGINAL_HOST_LINK_OR_OWNER_PROOF_INCOMPLETE"
        elif len(malformed)!=len(clientLinks):
            stage="CLIENT_LINK_INSTRUMENTATION_INCOMPLETE"
        elif not clientLinks:
            stage="CLIENT_LINK_SOURCE_LOG_ABSENT"
        elif counts.get(uid,0)>1:
            stage="AMBIGUOUS_REUSED_CLIENT_ORIGINAL_LINK_UID"
        elif counts.get(uid,0)!=1:
            stage="ORIGINAL_CLIENT_HOST_LINK_UID_MISMATCH"
        else:
            stage="ONE_ORIGINAL_LINK_UID_MATCHED_WITH_HOST_OWNER_PRESENT"
        records.append({
            "host_swapchain_count":rec["count"],
            "stage":stage,
            "original_client32_host64_link_uid_attested":bool(matched),
            "original_host_map_and_same_owner_attested":hostGood,
            "link_happened_before_hostowner":rec["link_happened_before_hostowner"],
            "same_game_session_provided_by_caller_not_cryptographically_proven":True,
            "client_present_uid_correlated":False,
            "physical_windows_compositor_frames_proven":False,
            "game_main_menu_freeze_fixed_proven":False,
        })
    return {
      "schema":SCHEMA,
      "records":records,
      "client_original_link_events":len(clientLinks),
      "client_source_link_labels":len(malformed),
      "original_client_host_link_uid_matched_for_any_sample":
         any(x["original_client32_host64_link_uid_attested"] for x in records),
      "client_host_same_run_independently_verified":False,
      "client_present_uid_correlated":False,
      "cross_process_wall_clock_subtraction_performed":False,
      "physical_windows_compositor_frames_proven":False,
      "game_freeze_fixed_proven":False,
      "raw_x86_swapchain_handle_com_hwnd_logged":False,
    }

def read_bounded(path):
    if path.stat().st_size>LIMIT:raise ValueError("oversize original log")
    data=path.read_bytes()
    if len(data)>LIMIT:raise ValueError("oversize original log")
    return data.decode("utf-8",errors="replace")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client_log",type=Path)
    parser.add_argument("host_log",type=Path)
    args=parser.parse_args()
    print(json.dumps(inspect(read_bounded(args.client_log),
                             read_bounded(args.host_log)),
                     indent=2,sort_keys=True))
if __name__=="__main__":
    main()

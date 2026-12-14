#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 original x64 Host LinkSwapchain map -> actual SwapChain Present join.

Use only same original Host log: source-locked Link and Owner rows tagged
by a private process-local salt. No raw handle, COM pointer, salt, packet,
private log lines or filenames in output. Hash tokens are NOT security IDs.
No x86/x64 clock math, original game pixels, DWM or Reset claims.
"""
import argparse
import importlib.util
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s1_original_present_identity",ROOT/"scripts/s1_m105_p0_present_identity_join.py")
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

SCHEMA="ldb.s1.m105.p0.original-host-link-to-present-provenance.v1"
LINK=re.compile(r"S1_M105_GAME_HOST_SWAPCHAIN_LINK\b[^\r\n]{0,512}\bphase=AFTER_ORIGINAL_MAP_INSERT\b")
LIMIT=base.LIMIT

def audit(host):
    if len(host.encode("utf-8"))>LIMIT:
        raise ValueError("oversized single original Host log")
    lines=host.splitlines()
    existing=base.host_witness(host)
    samples={(p["path"],p["sample_count"]):p
             for p in existing["sampled_original_host_paths"]}
    # Host owner log event time is LINE ORDER, never subtract timestamps.
    links=[]
    owners=[]
    for line_no,line in enumerate(lines,1):
        if LINK.search(line):
            fields={k:int(v) for k,v in base.FIELDS.findall(line)}
            if not all(k in fields for k in (
                "mapped","owner_at_link","link_handle_tag","mapped_chain_tag")):
                links.append({"line":line_no,"broken":True})
            else:
                links.append({"line":line_no,"broken":False,**fields})
        marker=base.OWNER.search(line)
        if marker and marker.group(1)=="SWAPCHAIN":
            path,count=marker.groups()
            fields={k:int(v) for k,v in base.FIELDS.findall(line)}
            owners.append({"line":line_no,"count":int(count),"fields":fields})
    output=[]
    for owner in owners[:64]:
        f=owner["fields"]
        row=samples.get(("swapchain",owner["count"]))
        prior=[l for l in links if l["line"]<owner["line"]]
        handle=f.get("link_handle_tag")
        chain=f.get("mapped_chain_tag")
        swap=f.get("swapchain_tag")
        same_handle=[l for l in prior if not l.get("broken") and
                     handle and l.get("link_handle_tag")==handle]
        stage="S1_ORIGINAL_HOST_LINK_PRESENT_EVIDENCE_INCOMPLETE"
        if row is None or not row["original_device_owner_authenticated"]:
            stage="HOST_PRESENT_OWNER_OR_COUNT_UNATTRIBUTED"
        elif not all(k in f for k in (
             "link_handle_tag","mapped_chain_tag","map_entry_matches")):
            stage="S1_LINK_PROVENANCE_INSTRUMENTATION_OFF"
        elif (not handle or not chain or not swap or
              f.get("map_entry_matches") not in (0,1)):
            stage="HOST_PRESENT_LINK_TAG_OR_MAP_MISSING"
        elif not prior:
            stage="ORIGINAL_LINK_BEFORE_CAPTURE_OR_NOT_OBSERVED"
        elif len(same_handle)>1:
            stage="ORIGINAL_SWAPCHAIN_LINK_HANDLE_REUSED_AMBIGUOUS"
        elif not same_handle:
            stage="ORIGINAL_LINK_HANDLE_NOT_OBSERVED"
        elif same_handle[0].get("mapped")!=1:
            stage="ORIGINAL_SWAPCHAIN_LINK_MAP_REJECTED"
        elif f.get("map_entry_matches")!=1:
            stage="ORIGINAL_PRESENT_HOST_MAP_ENTRY_MISMATCH"
        elif (chain!=swap or
              chain!=same_handle[0].get("mapped_chain_tag")):
            stage="ORIGINAL_LINK_COM_CHAIN_IDENTITY_MISMATCH"
        elif (same_handle[0].get("owner_at_link") not in (0,1) or
              f.get("authenticated")!=1):
            stage="ORIGINAL_LINK_OWNER_AUTH_VALUE_INVALID"
        else:
            stage="ORIGINAL_HOST_LINK_MAP_TO_PRESENT_CHAIN_CORRELATED_METADATA_ONLY"
        output.append({
          "path":"swapchain",
          "sample_count":owner["count"],
          "stage":stage,
          "link_before_present_line_order":bool(same_handle) and
                                         same_handle[-1]["line"]<owner["line"],
          "link_owner_installed_when_linked":
              bool(same_handle[0]["owner_at_link"]) if len(same_handle)==1
              and same_handle[0].get("owner_at_link") in (0,1) else None,
          "host_owner_present_authenticated":
              bool(row["original_device_owner_authenticated"]) if row else False,
          "real_original_map_identity_correlated_as_metadata_only":
              stage=="ORIGINAL_HOST_LINK_MAP_TO_PRESENT_CHAIN_CORRELATED_METADATA_ONLY",
          "production_game_present_rendering_tested":False,
          "displayed_game_pixels_changed_proven":False,
        })
    return {
      "schema":SCHEMA,
      "original_host_source_link_rows":len(links),
      "source_link_rows_truncated_in_output":len(links)>128,
      "present_swapchain_owner_rows":len(owners),
      "present_samples_reported":output,
      "present_samples_truncated":len(owners)>64,
      "client32_host64_uid_cross_process_join":False,
      "original_host_com_token_logged":False,
      "original_x86_swapchain_handle_logged":False,
      "original_game_present_production_dispatch_executed_in_test":False,
      "game_main_menu_pixels_changed_proven":False,
      "compositor_frame_change_proven":False,
      "in_game_reset_proven":False,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_host_log",type=Path)
    p=parser.parse_args()
    data=p.original_host_log.read_bytes()
    if len(data)>LIMIT:
        raise ValueError("original Host log exceeds bound")
    print(json.dumps(audit(data.decode("utf-8-sig","replace")),indent=2,sort_keys=True))

if __name__=="__main__":
    main()

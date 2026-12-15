#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 physical source/audit for bounded default 96MiB UNPACED late Host failure.
S2 105s watchdog is NOT original 300x1000ms retry exhaustion/deadlock.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import (
    EXPECTED as PE_ROLES,FILENAMES,UPSTREAM_SHA,pe,require)
from s4_ipc1_s2_stalled_linked_negative_audit import one,raw_match
from s4_ipc1_s2_default96_and_wronguid_bundle_gate import EXPECTED,ROW,verify_guid
SCHEMA="ldb.s4.ipc1.s2-default96-unpaced-late-reader-bounded-negative.v1"
SOURCE_RUN=49270501108
SOURCE_COMMIT="0e3b9f215f504f2bcc0c9133bec53d24e04f3055"
BEGIN="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
END="IPC1_S2_LAB_HOST_STALL_END ms=1500"
EXHAUSTED="Max retries reached waiting on the server to process enough data to prevent a overwrite!"
def digest(v):return hashlib.sha256(v).hexdigest()
def inspect_partial_source(host):
    records=list(ROW.finditer(host))
    require(host.count("IPC1_S2_HOST_RESOURCE_BYTES")==len(records),
            "malformed observed Host resource data log")
    require(len(records)<=len(EXPECTED),"more Host consumption records than original 27+3 fixture")
    ids=[];capacity=[];positions=[]
    for i,(match,(kind,size,expected_hash)) in enumerate(zip(records,EXPECTED)):
        require((match[1],int(match[3]),match[4])==(kind,size,expected_hash),
                "actual incomplete Host source bytes differ at ordinal "+str(i))
        ids.append(int(match[2]));positions.append(int(match[5]));capacity.append(int(match[6]))
    require(all(a<b for a,b in zip(ids,ids[1:])), "actual Host UID replay")
    require(not capacity or len(set(capacity))==1 and 24000000<capacity[0]<25165824,
            "actual stopped Host data ring not original default 96MiB")
    require(all(0<=p<capacity[0] for p in positions),"actual Host cursor out of ring")
    return {"verified_complete_Host_source_events_before_watchdog":len(records),
        "matched_source_bytes_before_watchdog":sum(v[1] for v in EXPECTED[:len(records)]),
        "Host_seen_original_UIDs":ids,"Host_seen_reader_cursor_words":positions,
        "Host_reader_wraps_before_watchdog":sum(a>b for a,b in zip(positions,positions[1:]))}
def validate_pause_markers(host):
    """Require one complete, ordered Host pause/resume witness, not just substrings.

    Duplicate or embedded markers must fail closed: a misleading second pause
    would otherwise be classified as recovered after observing the first END.
    """
    begin_lines=[line for line in host.splitlines() if BEGIN in line]
    end_lines=[line for line in host.splitlines() if END in line]
    require(len(begin_lines)==1 and len(end_lines)==1,
            "Host late-reader pause/resume witness absent or duplicated")
    require(begin_lines[0].rstrip().endswith(BEGIN) and end_lines[0].rstrip().endswith(END),
            "Host pause/resume marker was embedded in unrelated log text")
    require(host.index(BEGIN)<host.index(END),
            "Host late-reader pause resumed before it began")
    return True

def audit(pair,logs):
    source=json.loads(one(pair,"ipc1-s2-source-receipt.json"))
    outer=json.loads(one(pair,"ipc1-s2-outer-abi.json"))
    manifest=json.loads(one(pair,"paired-binary-receipt.json"))
    receipt=json.loads(one(logs,"real-original-default-96MiB-unpaced-delayed-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and
            source.get("ipc_blobs")==FILENAMES and
            manifest.get("original_ipc_blobs")==FILENAMES and
            manifest.get("original_ipc_blobs_verified")==7,
            "not exact NVIDIA original IPC1 source")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,"patched transport cannot be baseline")
    pesh={}
    for role,(filename,machine,magic) in PE_ROLES.items():
        got=pe(one(pair,Path(filename).name),machine,magic)
        require(got["sha256"]==manifest["native_binaries"][role]["sha256"],
                "actual compiled original PE mismatch")
        pesh[role]=got["sha256"]
    require(receipt.get("actual_pristine_x86_Client_DLL_sha256")==pesh["client32"] and
            receipt.get("actual_pristine_x64_Host_EXE_sha256")==pesh["host64"] and
            receipt.get("actual_lab_only_observed_Host_EXE_sha256")!=pesh["host64"],
            "stalled fixture did not run source-locked original client and separate test-only Host")
    expected={
      "experiment":"original-ipc1-default-96MiB-unpaced-full-native",
      "original_transport_blobs_sha_locked":7,
      "source_default_channel_bytes":96*1024*1024,
      "source_default_command_timeout_ms":1000,
      "source_default_command_retries":300,
      "source_default_disable_timeouts":True,
      "source_default_use_shared_heap":False,
      "deliberate_1500ms_original_Host_reader_pause":True,
      "unpaced_x86_Client_Upload_rounds":27,
      "per_round_Host_Reply_Fence":False,
      "external_watchdog_seconds":105,
      "external_watchdog_killed":True,
      "unpaced_full_NVIDIA_96MiB_pass":False,
      "unpaced_failure_class":"BOUNDED_LIVENESS_WATCHDOG",
      "player_ready":False,"game_pixels":False,"fps_claim_authorized":False}
    for k,v in expected.items():
        require(receipt.get(k)==v,"bounded late-reader failure receipt incorrect: "+k)
    c=raw_match(logs,"bridge-client.log",receipt.get("actual_x86_Client_log_sha256"))
    h=raw_match(logs,"bridge-host-x64.log",receipt.get("actual_x64_Host_log_sha256"))
    require(c is not None and h is not None,"missing actual bounded-negative original raw log SHA pair")
    client=c.decode("utf8",errors="replace");host=h.decode("utf8",errors="replace")
    guid=verify_guid(client,host,receipt)
    partial=inspect_partial_source(host)
    require(receipt.get("host_log_consumer_events")==partial["verified_complete_Host_source_events_before_watchdog"],
            "S2 bounded-negative claimed Host progress != actual SHA-bound source logs")
    validate_pause_markers(host)
    claimed_exhaustion=EXHAUSTED in client
    require(receipt.get("observed_original_retry_exhaustion")==claimed_exhaustion,
            "real original source exhaustion marker disagrees with S2 receipt")
    require(not claimed_exhaustion,"unexpected source exhaustion in nominal 105s < 300s profile")
    return {"schema":SCHEMA,
      "status":"SOURCE_BOUND_REAL_DEFAULT96_UNPACED_LATE_105S_NONPROGRESS",
      "actual_S2_CI":SOURCE_RUN,"actual_S2_commit":SOURCE_COMMIT,
      "original_PE_sha256":pesh,
      "actual_Client_log_sha256":digest(c),"actual_Host_log_sha256":digest(h),
      "actual_GUID_sha256":guid,**partial,
      "original_Host_1500ms_pause_resume_marker_observed":True,
      "actual_S2_native_external_watchdog_105s_receipt":True,
      "original_source_300x1000ms_retries_exhausted":False,
      "permanent_deadlock_proven":False,
      "old_data_corruption_in_this_default_run_proven":False,
      "safe_default_game_resume_proven":False,
      "M105_game_freeze_causality_proven":False,
      "fps_eligible":False,"player_ready":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair-dir",type=Path,required=True)
    p.add_argument("--logs-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:res=audit(a.pair_dir,a.logs_dir);rc=0
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        res={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),
             "fps_eligible":False,"player_ready":False};rc=2
    a.out.write_text(json.dumps(res,sort_keys=True,indent=2)+"\n",encoding="utf8")
    print(res["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

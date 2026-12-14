#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 independent actual S2 DEFAULT 96MiB UNPACED linked DLL/Host source proof.
No per-upload Host Create reply fence; only final response as S2 CI receipt.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import (
    EXPECTED as PE_ROLES,FILENAMES,UPSTREAM_SHA,pe,require)
from s4_ipc1_s2_stalled_linked_negative_audit import one,raw_match
from s4_ipc1_s2_default96_and_wronguid_bundle_gate import (
    validate_default_host,verify_guid,EXPECTED)
SCHEMA="ldb.s4.ipc1.s2-default96-linked-unpaced-evidence.v1"
S2_RUN=49269347993
S2_COMMIT="a28dde1bcc07721407ae403c61038ba69033d0ce"
def sha(v):return hashlib.sha256(v).hexdigest()
def audit(pair,logs):
    source=json.loads(one(pair,"ipc1-s2-source-receipt.json"))
    outer=json.loads(one(pair,"ipc1-s2-outer-abi.json"))
    manifest=json.loads(one(pair,"paired-binary-receipt.json"))
    # S2 intentionally uploads the unpaced receipt in the native evidence
    # artifact; a pair-only claim cannot replace the true process raw logs.
    rec=json.loads(one(logs,"real-original-default-96MiB-unpaced-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and
            source.get("ipc_blobs")==FILENAMES and
            manifest.get("original_ipc_blobs")==FILENAMES and
            manifest.get("original_ipc_blobs_verified")==7,
            "not seven original upstream transport blobs")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,
            "not original IPC1 Client outer adapter")
    pristine={}
    for role,(filename,machine,magic) in PE_ROLES.items():
        raw=one(pair,Path(filename).name)
        result=pe(raw,machine,magic)
        require(result["sha256"]==manifest["native_binaries"][role]["sha256"],
                "uploaded original PE SHA not in source-locked pair manifest")
        pristine[role]=result["sha256"]
    expected={
        "experiment":"original-ipc1-default-96MiB-unpaced-full-native",
        "original_transport_blobs_sha_locked":7,
        "source_default_channel_bytes":96*1024*1024,
        "source_default_command_timeout_ms":1000,
        "source_default_command_retries":300,
        "source_default_disable_timeouts":True,
        "source_default_use_shared_heap":False,
        "unpaced_x86_Client_Upload_rounds":27,
        "per_round_Host_Reply_Fence":False,
        "external_watchdog_seconds":105,
        "external_watchdog_killed":False,
        "observed_original_retry_exhaustion":False,
        "unpaced_full_NVIDIA_96MiB_pass":True,
        "unpaced_failure_class":"NONE",
        "client32_exit_code":0,
        "player_ready":False,"game_pixels":False,
        "fps_claim_authorized":False}
    for field,value in expected.items():
        require(rec.get(field)==value,"S2 default unpaced runtime control drift: "+field)
    require(rec.get("actual_pristine_x86_Client_DLL_sha256")==pristine["client32"] and
            rec.get("actual_pristine_x64_Host_EXE_sha256")==pristine["host64"],
            "unpaced original x86 DLL or Host64 EXE differs from uploaded PE")
    observer=rec.get("actual_lab_only_observed_Host_EXE_sha256")
    require(isinstance(observer,str) and re.fullmatch("[a-f0-9]{64}",observer) and
            observer!=pristine["host64"],"test-only Host observer was not separate")
    require(rec.get("client_completed_upload_indexes")==list(range(27)),
            "S2 native x86 output receipt missing one of 27 consecutive Unlock completions")
    require(re.fullmatch("[0-9a-f]{64}",rec.get("client_stdout_sha256","")) is not None,
            "S2 did not hash native Client stdout")
    client=raw_match(logs,"bridge-client.log",rec.get("actual_x86_Client_log_sha256"))
    host=raw_match(logs,"bridge-host-x64.log",rec.get("actual_x64_Host_log_sha256"))
    require(client is not None and host is not None,
            "S4 cannot independently rehash actual unpaced x86/Host64 log files")
    c=client.decode("utf8",errors="replace")
    h=host.decode("utf8",errors="replace")
    guid=verify_guid(c,h,rec)
    require("Max retries reached waiting on the server" not in c,
            "actual original x86 Client data credit exhaustion")
    require("IPC1_S2_LAB_HOST_STALL_BEGIN" not in h,
            "unpaced result polluted with separately stalled Host")
    events=validate_default_host(h,False)
    require(rec.get("host_log_consumer_events")==30 and
            rec.get("real_default_host_reader_wraps")==2 and
            rec.get("default_complete_resource_bytes_checked")==226492534 and
            rec.get("actual_default_host_data_ring_words")==events["original_host_data_capacity_words"] and
            rec.get("observed_default_host_upload_uids")==events["host_original_uids"] and
            rec.get("real_default_host_reader_positions")==events["host_data_cursor_positions"],
            "unpaced receipt data/UID/physical Host reader cursor drift from real SHA-bound log")
    return {"schema":SCHEMA,"status":"ACTUAL_S2_ORIGINAL_96MIB_UNPACED_CPU_SOURCE_PARITY_VERIFIED",
      "S2_CI_run":S2_RUN,"S2_tested_commit":S2_COMMIT,
      "actual_pristine_PE_sha256":pristine,"actual_test_only_Host_sha256":observer,
      "actual_client_log_sha256":sha(client),"actual_Host_log_sha256":sha(host),
      "actual_session_guid_sha256":guid,"host_data":events,
      "no_per_upload_Host_ack_receipt":True,"S2_native_client_exit0_receipt":True,
      "S2_native_stdout_raw_independently_available":False,
      "default_96MiB_healthy_unpaced_full_data_trace":True,
      "default_96MiB_unpaced_late_reader_safe":False,
      "default_96MiB_permanently_nonreading_Host_safe":False,
      "default_96MiB_indefinite_no_progress_resolved":False,
      "GPU_VRAM_or_game_pixels_proven":False,
      "fps_eligible":False,"player_ready":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair-dir",type=Path,required=True)
    p.add_argument("--logs-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:result=audit(a.pair_dir,a.logs_dir);rc=0
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        result={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(e),
                "fps_eligible":False,"player_ready":False};rc=2
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(result["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

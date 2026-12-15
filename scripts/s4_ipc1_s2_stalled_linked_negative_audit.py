#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent S4 audit of S2 actual linked Client32 / stalled Host64 negative.
Receipt alone is NEVER proof. Requires original Host/Client raw log SHA match.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import EXPECTED,FILENAMES,UPSTREAM_SHA,pe,require
SCHEMA="ldb.s4.ipc1.s2-full-dll-stall-negative.v1"
ORIGINAL_RUN=49268118860
ORIGINAL_S2_SHA="709e876dd46bf9a32aa96a9c25dbd56006bde8bd"
OVERWRITE="Data Queue overwrite condition triggered"
EXHAUSTED="Max retries reached waiting on the server to process enough data to prevent a overwrite!"
POST="DataQueue overwrite condition resolved"
HOST_BEGIN="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
def digest(v):return hashlib.sha256(v).hexdigest()
def one(root,name):
    a=[p for p in root.rglob(name) if p.is_file()]
    require(len(a)==1,f"exactly one {name} needed (found {len(a)})")
    return a[0].read_bytes()
def raw_match(root,name,claimed):
    matches=[]
    for p in root.rglob(name):
        if p.is_file() and digest(p.read_bytes())==claimed:
            matches.append(p)
    require(len(matches)<=1,"multiple copied same-Hash original logs = ambiguous")
    return matches[0].read_bytes() if matches else None
def classify(c,h,receipt):
    c=c.decode("utf8",errors="replace");h=h.decode("utf8",errors="replace")
    guid=r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
    a=re.search("Launching server with GUID\\s+"+guid,c)
    b=re.search("Launched server with GUID\\s+"+guid,h)
    require(a and b and a[1].lower()==b[1].lower(),
            "original physical negative Client Host GUID mismatch")
    require(digest(a[1].lower().encode("ascii"))==receipt.get("session_guid_sha256"),
            "receipt re-used different negative GUID")
    for needle in (OVERWRITE,EXHAUSTED,POST):
        require(needle in c,"original Client source negative marker absent")
    require(c.index(OVERWRITE)<c.index(EXHAUSTED)<c.index(POST),
            "original warning/exhausted/fail-open order incorrect")
    require(HOST_BEGIN in h,"original test-only x64 Host stall not present")
    return {"source_client_warning_then_exhaustion_then_continuation":True,
        "same_actual_guid":True,"host_stall_start_detected":True,
        "physical_old_blob_corruption_verified_by_this_trial":False}
def audit(pair,evidence):
    source=json.loads(one(pair,"ipc1-s2-source-receipt.json"))
    outer=json.loads(one(pair,"ipc1-s2-outer-abi.json"))
    binaries=json.loads(one(pair,"paired-binary-receipt.json"))
    receipt=json.loads(one(pair,"real-host-stall-expected-negative-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and source.get("ipc_blobs")==FILENAMES,
        "not pinned original NVIDIA")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,
        "new IPC packet source entered baseline")
    pristine={}
    for role,(name,mach,magic) in EXPECTED.items():
        raw=one(pair,Path(name).name);p=pe(raw,mach,magic)
        require(p["sha256"]==binaries["native_binaries"][role]["sha256"],
            "installed compiled binary source SHA mismatch "+role)
        pristine[role]=p["sha256"]
    require(receipt.get("original_upstream_transport_files")==7 and
            receipt.get("actual_client32_sha256")==pristine["client32"] and
            receipt.get("actual_pristine_host64_sha256")==pristine["host64"],
            "negative fixture original installed Client/Host binary drift")
    require(receipt.get("test_only_stalled_host64_sha256")!=pristine["host64"] and
            re.fullmatch("[0-9a-f]{64}",receipt.get("test_only_stalled_host64_sha256","")),
            "stalled instrumented Host is not separate")
    lab=receipt.get("lab_config")
    require(type(lab) is dict and lab=={
        "clientChannelMemSize":1048576,"useSharedHeap":False,
        "disableTimeouts":False,"commandTimeout_ms":25,
        "commandRetries":2,"stall_ms":1500},
        "S2 true negative lab overrides differ from declared reduced-ring condition")
    for key in ("game_default_config_tested","safe_failure_proven",
                "player_ready","performance_claim_authorized"):
        require(receipt.get(key) is False,
                "unsafe original expected-negative receipt promoted: "+key)
    require(receipt.get("expected_negative_proven") is True and
            receipt.get("original_writer_finite_retries_exhausted") is True and
            receipt.get("original_source_exhaustion_returns_without_fault") is True and
            receipt.get("inherited_original_fail_open_negative_reproduced") is True,
            "not a genuine original S2 reported expected-negative")
    client=raw_match(evidence,"bridge-client.log",receipt.get("original_client_log_sha256"))
    host=raw_match(evidence,"bridge-host-x64.log",receipt.get("test_stalled_host_log_sha256"))
    base={"schema":SCHEMA,"s2_run_id":ORIGINAL_RUN,"s2_source_sha":ORIGINAL_S2_SHA,
        "actual_pristine_pair_sha256":pristine,
        "stalled_host_is_pristine_host_binary":False,
        "lab_client_channel_bytes":1048576,"lab_command_timeout_ms":25,
        "lab_command_retries":2,"lab_stall_ms":1500,
        "original_game_default_configuration_tested":False,
        "real_default_pressure_safe":False,"player_ready":False,
        "fps_eligible":False,"old_blob_corruption_in_linked_S2_proven":False}
    if client is None or host is None:
        return {**base,"status":"BLOCKED_MISSING_REAL_STALL_SESSION_RAW_LOGS",
           "reported_S2_negative_receipt":True,
           "independently_verified_host_stall_client_retry":False,
           "missing_client_log":client is None,"missing_host_log":host is None,
           "required_client_log_sha256":receipt.get("original_client_log_sha256"),
           "required_host_log_sha256":receipt.get("test_stalled_host_log_sha256")}
    check=classify(client,host,receipt)
    return {**base,"status":"ACTUAL_LINKED_S2_LAB_STALL_FAIL_OPEN_LOGS_INDEPENDENTLY_VERIFIED",
        "reported_S2_negative_receipt":True,
        "independently_verified_host_stall_client_retry":True,
        "actual_client_log_sha256":digest(client),
        "actual_stalled_host_log_sha256":digest(host),**check}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair-dir",type=Path,required=True)
    p.add_argument("--logs-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:out=audit(a.pair_dir,a.logs_dir);rc=0
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        out={"schema":SCHEMA,"status":"FAIL_CLOSED",
            "error":str(e),"fps_eligible":False,"player_ready":False};rc=2
    a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n",encoding="utf8")
    print(out["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent S4 source-pinned actual S2 full DLL/Host observed 3MiB ring audit.

Reads downloaded original CI artifacts; it does not launch game or recompile IPC.
"""
import argparse, hashlib, json, re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import (EXPECTED,FILENAMES,UPSTREAM_SHA,pe,require)

SCHEMA="ldb.s4.ipc1.s2-real-ring-observer-v1"
RUN=49260692898
ORIGINAL_S2="3e0c488b5a68413f030b8259c79f61a6e8e1005f"
EVENT=re.compile(r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) "
                 r"uid=(\d+) bytes=(\d+) fnv64=([a-f0-9]{16}) "
                 r"data_pos=(\d+) data_total=(\d+)")
CLIENT_LOG="bridge-client.log"
HOST_LOG="bridge-host-x64.log"
def sha(x):return hashlib.sha256(x).hexdigest()
def required_one(root,name):
    files=[p for p in root.rglob(name) if p.is_file()]
    require(len(files)==1,f"exactly one {name} in artifact required: {len(files)}")
    return files[0].read_bytes()
def checksum(data):
    h=14695981039346656037
    for b in data:h=((h^b)*1099511628211)&((1<<64)-1)
    return f"{h:016x}"
def generated(seed,n):
    return bytes((seed+17*j)&255 for j in range(n))
def expected():
    x=[("VB",48,checksum(generated(0x21,48))),
       ("IB",6,checksum(generated(0x52,6))),
       ("SURFACE",64,checksum(b"".join(generated(0x31+y,16) for y in range(4))))]
    x +=[("VB",262144,checksum(generated(0x60+i,262144))) for i in range(12)]
    return x
def analyze_host(host):
    records=[(m[1],int(m[2]),int(m[3]),m[4],int(m[5]),int(m[6]))
             for m in EVENT.finditer(host)]
    ref=expected()
    require(len(records)==len(ref),"wrong actual Host consumed event count")
    ids=[];pos=[];total=[]
    for i,(record,(kind,size,fnv)) in enumerate(zip(records,ref)):
        actualkind,uid,actualsize,actualhash,p,cap=record
        require((actualkind,actualsize,actualhash)==(kind,size,fnv),
                f"bad actual Host input size/type/FNV at ordinal {i}")
        ids.append(uid);pos.append(p);total.append(cap)
    require(all(0<=uid<=0xffffffff for uid in ids) and
            all(a<b for a,b in zip(ids,ids[1:])),
            "actual Host resource UIDs not strictly increasing")
    require(len(set(total))==1 and 0<total[0]<262144,
            "physical Host data ring not in reduced <=1MiB fixture mode")
    require(all(0<=p<total[0] for p in pos),"data reader cursor out of ring")
    wraps=sum(cur<prev for prev,cur in zip(pos,pos[1:]))
    require(wraps==3,"expected exactly 3 actual Host read cursor wraps")
    require("Max retries reached waiting on the server" not in host,
            "unresolved original client timeout mentioned in Host log")
    return {"events":len(records),"large_vb_uploads":12,
        "exact_host_cpu_source_bytes":sum(x[1] for x in ref),
        "host_resource_original_uids":ids,"host_reader_cursors_words":pos,
        "real_host_reader_wrap_count":wraps,
        "reduced_data_ring_capacity_words":total[0],
        "independent_host_fnv64":[x[2] for x in ref]}
def audit(pairroot,evidence):
    source=json.loads(required_one(pairroot,"ipc1-s2-source-receipt.json"))
    outer=json.loads(required_one(pairroot,"ipc1-s2-outer-abi.json"))
    manifest=json.loads(required_one(pairroot,"paired-binary-receipt.json"))
    receipt=json.loads(required_one(pairroot,"real-resource-ring-wrap-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and source.get("ipc_blobs")==FILENAMES,
            "not exact original NVIDIA seven-file source")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,
            "actual staged seven originals or C19 packet code mismatch")
    require(manifest.get("original_ipc_blobs")==FILENAMES and
            manifest.get("original_ipc_blobs_verified")==7,
            "actual binary manifest source not original NVIDIA")
    binaries={}
    for label,(path,machine,magic) in EXPECTED.items():
        raw=required_one(pairroot,Path(path).name)
        observed=pe(raw,machine,magic)
        claimed=manifest["native_binaries"][label]
        require(observed["sha256"]==claimed["sha256"] and
                observed["size_bytes"]==claimed["size_bytes"],
                "uploaded PE binary != source manifest: "+label)
        binaries[label]=observed["sha256"]
    require(receipt.get("client32_sha256")==binaries["client32"],
            "tested actual client DLL sha not matched to uploaded pristine pair")
    require(receipt.get("original_uninstrumented_host64_sha256")==binaries["host64"],
            "pristine original Host binary not restored or not matched")
    require(receipt.get("host64_sha256")!=binaries["host64"] and
            re.fullmatch("[0-9a-f]{64}",receipt.get("host64_sha256","")) is not None,
            "test-only instrumented Host must differ from pristine installed pair")
    require(receipt.get("test_only_host_resource_observer") is True and
            receipt.get("real_original_data_ring_wrap_stress") is True,
            "this was not explicitly an observed, reduced-ring lab stress run")
    require(receipt.get("original_upstream_transport_files")==7 and
            receipt.get("client32_exit_code")==0,"original x86 process incomplete")
    for k in ("same_guid_syn_ack_continue","actual_original_x86_d3d9_device",
              "actual_original_native_resource_calls","host_observed_device_created",
              "host_payload_byte_equivalence_proven",
              "observed_resource_upload_UID_order_proven",
              "original_real_source_reader_cursor_observed"):
        require(receipt.get(k) is True,"original S2 stress receipt fails "+k)
    for k in ("host_original_command_uid_trace_proven","game_pixels_verified",
              "performance_claim_authorized","player_ready"):
        require(receipt.get(k) is False,"reported downstream game/UID/perf proof false: "+k)
    logs=[]
    for p in evidence.rglob(HOST_LOG):
        if p.is_file() and sha(p.read_bytes())==receipt.get("original_host_log_sha256"):
            logs.append(p)
    require(len(logs)==1,"actual original Host stress log SHA unique match required")
    hostbytes=logs[0].read_bytes()
    host=hostbytes.decode("utf8",errors="replace")
    clients=[p for p in evidence.rglob(CLIENT_LOG)
             if p.is_file() and sha(p.read_bytes())==receipt.get("original_client_log_sha256")]
    require(len(clients)==1,"actual original x86 Client stress log SHA unique match required")
    ctext=clients[0].read_text(encoding="utf8",errors="replace")
    a=re.search(r"Launching server with GUID\s+([0-9a-fA-F-]{36})",ctext)
    b=re.search(r"Launched server with GUID\s+([0-9a-fA-F-]{36})",host)
    require(a and b and a[1].lower()==b[1].lower(),"Client↔Host original session GUID changed")
    require(sha(a[1].lower().encode("ascii"))==receipt.get("session_guid_sha256"),
            "source S2 ring receipt session GUID does not match actual logs")
    require("Server side D3D9 Device created successfully!" in host,
            "Host original CreateDevice absent")
    require("Max retries reached waiting on the server" not in ctext,
            "original x86 Client reported exhausted data credits")
    evidence_result=analyze_host(host)
    require(receipt.get("real_host_ring_wraps")==evidence_result["real_host_reader_wrap_count"] and
            receipt.get("healthy_original_host_ring_wraps_verified")==evidence_result["real_host_reader_wrap_count"],
            "receipt disagrees with actual Host source cursor wrap")
    require(receipt.get("host_verified_exact_bytes")==evidence_result["exact_host_cpu_source_bytes"],
            "S2 receipt did not match independent original test seed bytes")
    require(receipt.get("host_observed_original_upload_uids")==evidence_result["host_resource_original_uids"] and
            receipt.get("host_resource_data_positions_words")==evidence_result["host_reader_cursors_words"],
            "S2 receipt source UIDs or data positions differ from actual Host log")
    return {"schema":SCHEMA,"source_ci_run":RUN,"source_commit":ORIGINAL_S2,
        "status":"ACTUAL_LINKED_S2_LAB_HEALTHY_READER_WRAP_BYTES_VERIFIED",
        "actual_original_binary_pair_sha256":binaries,
        "tested_host64_observer_sha256":receipt["host64_sha256"],
        "test_only_observer_is_original_host_binary":False,
        "host_log_sha256":sha(hostbytes),"client_log_sha256":sha(clients[0].read_bytes()),
        **evidence_result,
        "game_default_queue_params_tested":False,
        "original_fail_open_absent_under_stalled_reader_proven":False,
        "actual_host_gpu_vram_parity_proven":False,
        "game_pixels_verified":False,"fps_eligible":False,"player_ready":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair-dir",required=True,type=Path)
    p.add_argument("--logs-dir",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:r=audit(a.pair_dir,a.logs_dir);rc=0
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        r={"schema":SCHEMA,"status":"FAIL_CLOSED","error":str(e),
           "fps_eligible":False,"player_ready":False};rc=2
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(r["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

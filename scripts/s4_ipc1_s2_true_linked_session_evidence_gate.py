#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent cross-artifact audit of actual S2 live x86 DLL -> x64 Host session.
Never executes uploaded binaries and never infers Host GPU payload equivalence.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import EXPECTED,RECEIPTS,FILENAMES,UPSTREAM_SHA,pe,require
SCHEMA="ldb.s4.ipc1.s2-original-linked-session-evidence.v1"
C_ORDER=("Sending SYN command, waiting for ACK from server",
         "Ack received! Handshake completed! Telling server to continue")
H_ORDER=("Server started up, waiting for connection from client",
         "Sync request received, sending ACK response",
         "Handshake completed! Now waiting for incoming commands")
GUID=r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
def sha(x):return hashlib.sha256(x).hexdigest()
def load_unique(root,name):
    items=[p for p in root.rglob(name) if p.is_file()]
    require(len(items)==1,"one "+name+" required, saw "+str(len(items)))
    return items[0].read_bytes()
def ordered(s,items):
    at=0
    for value in items:
        i=s.find(value,at)
        if i<0:return False
        at=i+len(value)
    return True
def session(cbytes,hbytes,receipt):
    c=cbytes.decode("utf8",errors="replace");h=hbytes.decode("utf8",errors="replace")
    a=re.search("Launching server with GUID\\s+"+GUID,c)
    b=re.search("Launched server with GUID\\s+"+GUID,h)
    require(a is not None and b is not None and a.group(1).lower()==b.group(1).lower(),
            "Client and Host not in a single authentic GUID session")
    require(ordered(c,C_ORDER) and ordered(h,H_ORDER),"original SYN ACK CONTINUE order broken")
    require("Timeout. Connection not established" not in c and
            "Failed to connect to client" not in h,"session contains failed handshake")
    guid=a.group(1).lower()
    require(receipt["session_guid_sha256"]==sha(guid.encode("ascii")),"session GUID receipt mismatch")
    require(receipt.get("same_guid_syn_ack_continue") is True,"S2 did not attest session")
    return sha(guid.encode("ascii"))
def audit(pair_root,evidence_root):
    # GitHub artifact roots may flatten common path segments, therefore use
    # only exact expected filenames (no arbitrary glob selecting first hit).
    source=json.loads(load_unique(pair_root,"ipc1-s2-source-receipt.json"))
    outer=json.loads(load_unique(pair_root,"ipc1-s2-outer-abi.json"))
    manifest=json.loads(load_unique(pair_root,"paired-binary-receipt.json"))
    entry=json.loads(load_unique(pair_root,"real-session-handshake-receipt.json"))
    resource=json.loads(load_unique(pair_root,"real-resource-roundtrip-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and source.get("ipc_blobs")==FILENAMES,
            "true seven original upstream source files missing")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,"S2 outer original ABI changed")
    require(manifest.get("original_ipc_blobs")==FILENAMES,"pair provenance mismatch")
    rec={}
    for role,(filename,machine,magic) in EXPECTED.items():
        data=load_unique(pair_root,Path(filename).name)
        p=pe(data,machine,magic)
        reported=manifest["native_binaries"][role]
        require(reported["sha256"]==p["sha256"] and
                reported["size_bytes"]==p["size_bytes"],"PE manifest differs from uploaded bytes: "+role)
        rec[role]=p
    for report,ck,hk in ((entry,"actual_client32_sha256","actual_host64_sha256"),
                         (resource,"client32_sha256","host64_sha256")):
        require(report.get(ck)==rec["client32"]["sha256"] and
                report.get(hk)==rec["host64"]["sha256"],
                "session uses different installed binaries than uploaded actual pair")
        require(report.get("original_upstream_transport_files")==7,
                "installed trial did not attest original NVIDIA transport")
        require(report.get("client32_exit_code")==0,"Client x86 native process nonzero exit")
    require(entry.get("real_two_process_session_proven") is True and
            entry.get("same_guid_syn_ack_continue") is True,"positive live handshake missing")
    require(all(resource.get(k) is True for k in
             ("actual_original_x86_d3d9_device","actual_original_native_resource_calls",
              "same_guid_syn_ack_continue","host_observed_device_created")),
            "real device and original VB/IB/texture source trial incomplete")
    require(all(resource.get(k) is False for k in
             ("host_payload_byte_equivalence_proven","host_original_command_uid_trace_proven",
              "game_pixels_verified","performance_claim_authorized","player_ready")),
            "resource proof falsely promoted into full payload/game/performance success")
    require(all(entry.get(k) is False for k in
             ("game_device_created","game_pixels","performance_claim_authorized","player_ready")),
            "handshake-only receipt claimed downstream game success")
    # Logs MUST match actual per-run receipt digests; matching only markers
    # from arbitrary sessions or from each other is explicitly insufficient.
    all_client=[p.read_bytes() for p in evidence_root.rglob("bridge-client.log") if p.is_file()]
    all_host=[p.read_bytes() for p in evidence_root.rglob("bridge-host-x64.log") if p.is_file()]
    require(len(all_client)>=2 and len(all_host)>=2,"two independent actual Client and Host log pairs missing")
    results={}
    for role,report,cfield,hfield in (
        ("handshake",entry,"client_log_sha256","host_log_sha256"),
        ("resources",resource,"original_client_log_sha256","original_host_log_sha256")):
        c=[v for v in all_client if sha(v)==report.get(cfield)]
        h=[v for v in all_host if sha(v)==report.get(hfield)]
        require(len(c)==1 and len(h)==1,"actual unique original session logs do not match S2 SHA receipts")
        guid_digest=session(c[0],h[0],report)
        if role=="resources":
            require("Server side D3D9 Device created successfully!" in h[0].decode("utf8",errors="replace"),
                "actual Host resource Device not attested")
        results[role]={"same_guid_session_sha256":guid_digest,
                        "client_log_sha256":sha(c[0]),
                        "host_log_sha256":sha(h[0]),
                        "different_test_session_not_shared_uid":True}
    require(results["handshake"]["same_guid_session_sha256"]!=
            results["resources"]["same_guid_session_sha256"],
            "separate handshake and D3D9 trials not independent")
    return {"schema":SCHEMA,"status":"REAL_LINKED_IPC1_S2_HANDSHAKE_AND_D3D9_API_SOURCE_VERIFIED",
        "source_run_id":49242343350,"source_commit":"72738a9aed97aaf226756e2045fb26b3122528b6",
        "actual_pair_binary_sha256":{k:v["sha256"] for k,v in rec.items()},
        "sessions":results,"real_x86_client_dll_host64_handshake":True,
        "real_x86_d3d9_host_created_device_and_client_resource_api":True,
        "host_gpu_vb_ib_texture_byte_equivalence":False,
        "full_host_command_uid_trace":False,
        "original_sync_queue_wrap_s2_linked":False,
        "actual_game_pixels":False,"fps_performance_eligible":False,"player_ready":False}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pair-dir",required=True,type=Path)
    ap.add_argument("--evidence-dir",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    try:result=audit(args.pair_dir,args.evidence_dir);rc=0
    except (ValueError,KeyError,OSError,json.JSONDecodeError,UnicodeDecodeError) as ex:
        result={"schema":SCHEMA,"status":"FAIL_CLOSED","reason":str(ex),
                "player_ready":False,"fps_performance_eligible":False};rc=2
    args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf8")
    print(result["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

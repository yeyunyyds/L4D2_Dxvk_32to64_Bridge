#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 third-party exact uploaded S2 default 96MiB + wrong UID receipts review.
Only actual source logs + matching PE SHA count. Never claims game pixels or FPS.
"""
import argparse,hashlib,json,re
from pathlib import Path
from s4_ipc1_actual_native_pair_artifact_gate import EXPECTED as PE_FILES,FILENAMES,UPSTREAM_SHA,pe,require
from s4_ipc1_s2_stalled_linked_negative_audit import one,raw_match
RUN_ID=49268118860
S2_COMMIT="709e876dd46bf9a32aa96a9c25dbd56006bde8bd"
SCHEMA="ldb.s4.ipc1.s2-actual-default96-and-wrong-uid-v1"
ROW=re.compile(r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) uid=(\d+) bytes=(\d+) fnv64=([0-9a-f]{16}) data_pos=(\d+) data_total=(\d+)")
FIXED=(("VB",48,"c0f793d2e4cdd655"),("IB",6,"20116f78967532aa"),("SURFACE",64,"dd47b68f2fe23515"))
# Independently generated from source-locked x86 fixture's (seed+17*j)&255 and
# FNV-1a64 for 8,388,608 bytes at seeds 0x80..0x9a. NOT copied from Host logs.
VB_FNV=("c59dbb1ccda22325","d0ba403bce222325","7daf4aee70222325",
"426ba88639222325","94af5486bda22325","165025daab222325",
"5c72ec201f222325","5019601d94222325","bbd905959fa22325",
"788cec91e7222325","48b399b63d222325","9084632340222325",
"3c79cedeffa22325","1e459ac31a222325","79f28942b1222325",
"aba0d3efaf222325","632c3d632fa22325","7b0b1cfa5f222325",
"0de731d370222325","6e7b16bb65222325","7ee4608fe9a22325",
"dc5bee26a4222325","35d0f23861222325","8c8f3a20b3222325",
"9ce69e943ca22325","46b97c14a4222325","72286ce488222325")
EXPECTED=FIXED+tuple(("VB",8388608,h) for h in VB_FNV)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def validate_default_host(text,delayed):
    matches=list(ROW.finditer(text))
    require(len(matches)==30 and text.count("IPC1_S2_HOST_RESOURCE_BYTES")==30,
            "exactly 30 actual Host resource byte records required")
    uids=[];positions=[];capacities=[]
    for i,(match,(kind,size,checksum)) in enumerate(zip(matches,EXPECTED)):
        require((match[1],int(match[3]),match[4])==(kind,size,checksum),
                "original Host data checksum/size/order invalid at ordinal "+str(i))
        uid=int(match[2]);require(0<=uid<=0xffffffff,"Host UID bounds")
        uids.append(uid);positions.append(int(match[5]));capacities.append(int(match[6]))
    require(all(a<b for a,b in zip(uids,uids[1:])), "Host original UID not strictly increasing")
    require(len(set(capacities))==1 and 24000000<capacities[0]<25165824,
            "actual data queue is not original 96MiB channel")
    require(all(0<=v<capacities[0] for v in positions),"Host data cursor out of bounds")
    wraps=sum(x>y for x,y in zip(positions,positions[1:]))
    require(wraps==2,"actual 96MiB reader cursor wraps must be exactly 2")
    first="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
    last="IPC1_S2_LAB_HOST_STALL_END ms=1500"
    if delayed:
        require(text.count(first)==1 and text.count(last)==1 and text.index(first)<text.index(last),
                "real test-only Host 1500ms stop/restart missing or ambiguous")
    else:
        require(first not in text and last not in text,
                "healthy control accidentally contains a stalled Host")
    return {"host_original_uids":uids,"host_data_cursor_positions":positions,
     "original_host_data_capacity_words":capacities[0],
     "host_reader_wraps":wraps,"exact_host_source_bytes":226492534,"delay_reported":delayed}
def verify_guid(client,host,receipt):
    guid=r"([a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})"
    a=re.search("Launching server with GUID\\s+"+guid,client)
    b=re.search("Launched server with GUID\\s+"+guid,host)
    require(a and b and a[1].lower()==b[1].lower(),"cross-session or absent original GUID")
    g=a[1].lower()
    require(sha(g.encode("ascii"))==receipt.get("session_guid_sha256"),
            "session GUID digest different from receipt")
    require("Server side D3D9 Device created successfully!" in host,
            "actual original Host CreateDevice missing")
    return sha(g.encode("ascii"))
def audit(pair,logs):
    source=json.loads(one(pair,"ipc1-s2-source-receipt.json"))
    outer=json.loads(one(pair,"ipc1-s2-outer-abi.json"))
    manifest=json.loads(one(pair,"paired-binary-receipt.json"))
    require(source.get("source_commit")==UPSTREAM_SHA and source.get("ipc_blobs")==FILENAMES,
            "incorrect NVIDIA original seven transport blobs")
    require(outer.get("transport_seven_unchanged") is True and
            outer.get("legacy_client_c19_constructor_count")==0,"not genuine original outer path")
    original={}
    for role,(p,mach,magic) in PE_FILES.items():
        binary=pe(one(pair,Path(p).name),mach,magic)
        require(binary["sha256"]==manifest["native_binaries"][role]["sha256"],
                "actual PE hash not in paired manifest")
        original[role]=binary["sha256"]
    results={}
    guids=[]
    for label,filename,delay in (
         ("default_healthy","real-resource-original-default-96MiB-receipt.json",False),
         ("default_1500ms_resume","real-resource-original-default-reader-recovery-receipt.json",True)):
        receipt=json.loads(one(pair,filename))
        require(receipt.get("source_default_96MiB_mode") is True and
                receipt.get("real_default_1500ms_reader_recovery_test") is delay,
                "actual S2 receipt does not identify correct default-channel control")
        require(receipt.get("client32_sha256")==original["client32"] and
                receipt.get("original_uninstrumented_host64_sha256")==original["host64"],
                "S2 original 96MiB trial binaries not same uploaded PE pair")
        require(receipt.get("test_only_host_resource_observer") is True and
                receipt.get("host64_sha256")!=original["host64"],
                "S2 trace did not use separate test-only Host")
        require(receipt.get("client32_exit_code")==0 and
                receipt.get("host_payload_byte_equivalence_proven") is True and
                receipt.get("observed_resource_upload_UID_order_proven") is True and
                receipt.get("original_default_bridge_parameters_source_attested") is True,
                "original 96MiB real x86/x64 trial did not complete verified source bytes")
        for k in ("game_pixels_verified","performance_claim_authorized","player_ready","host_original_command_uid_trace_proven"):
            require(receipt.get(k) is False,"S2 original resource trial claims beyond CPU source proof "+k)
        client=raw_match(logs,"bridge-client.log",receipt.get("original_client_log_sha256"))
        host=raw_match(logs,"bridge-host-x64.log",receipt.get("original_host_log_sha256"))
        require(client is not None and host is not None,"actual 96MiB source log SHA not present")
        c=client.decode("utf8",errors="replace");h=host.decode("utf8",errors="replace")
        require("Max retries reached waiting on the server" not in c,
                "original Client timeout exhausted in supposed positive")
        guid=verify_guid(c,h,receipt)
        detail=validate_default_host(h,delay)
        require(receipt.get("real_default_host_reader_wraps")==detail["host_reader_wraps"] and
                receipt.get("default_complete_resource_bytes_checked")==detail["exact_host_source_bytes"] and
                receipt.get("actual_default_host_data_ring_words")==detail["original_host_data_capacity_words"] and
                receipt.get("observed_default_host_upload_uids")==detail["host_original_uids"] and
                receipt.get("real_default_host_reader_positions")==detail["host_data_cursor_positions"],
                "claimed default 96MiB receipt diverges from actual host source log")
        if delay:
            require(receipt.get("instrumented_host_real_delay_begin_end_proven") is True and
                    receipt.get("host_delay_ms_from_instrumentation")==1500,
                    "S2 default recovery receipt not genuine bounded delay")
        results[label]={"client_log_sha256":sha(client),"host_log_sha256":sha(host),
                        "guid_sha256":guid,**detail}
        guids.append(guid)
    require(len(set(guids))==2,"independent default healthy and delayed trials share GUID")
    receipt=json.loads(one(pair,"real-wrong-uid-response-expected-negative-receipt.json"))
    require(receipt.get("original_transport_source_files")==7 and
            receipt.get("original_Client32_sha256")==original["client32"] and
            receipt.get("original_Host64_uninstrumented_sha256")==original["host64"],
            "wrong UID negative uses different original PE pair")
    require(receipt.get("test_only_wrong_UID_Host64_sha256")!=original["host64"] and
            re.fullmatch("[a-f0-9]{64}",receipt.get("test_only_wrong_UID_Host64_sha256","")),
            "Host wrong UID was not a separate test-only binary")
    require(receipt.get("source_default_96MiB_channel_and_wait_parameters") is True and
            receipt.get("original_Client_wrong_UID_rejection_proven") is True and
            receipt.get("original_Client_strict_Bridge_Response_UID_rejected") is True and
            receipt.get("wrong_UID_header_accepted_as_success") is False and
            receipt.get("real_Client_CreateVertexBuffer_returncode")==9 and
            receipt.get("original_Client32_exit_code")==9,
            "native wrong UID failure not attested at original CreateVertexBuffer boundary")
    for k in ("player_ready","game_pixels","performance_claim_authorized"):
        require(receipt.get(k) is False,"wrong UID expected negative promoted to game proof")
    client=raw_match(logs,"bridge-client.log",receipt.get("actual_original_Client_log_sha256"))
    host=raw_match(logs,"bridge-host-x64.log",receipt.get("actual_test_only_wrong_UID_Host_log_sha256"))
    require(client is not None and host is not None,
            "actual wrong UID raw Client and Host SHA-matched logs missing")
    c=client.decode("utf8",errors="replace");h=host.decode("utf8",errors="replace")
    uid_guid=verify_guid(c,h,receipt)
    require(uid_guid not in guids,"wrong UID trial mixed with positive run")
    marker=re.findall(r"IPC1_S2_LAB_WRONG_UID_CREATEVB expected=(\d+) sent=(\d+) bytes=48",h)
    require(len(marker)==1,"exactly one Host wrong UID response publication needed")
    expected,sent=map(int,marker[0])
    require(0<=expected<=(1<<32)-1 and sent==(expected+1)&((1<<32)-1),
            "actual Host wrong UID not expected+1")
    require(receipt.get("actual_original_Host_response_expected_UID")==expected and
            receipt.get("actual_original_Host_response_mismatched_UID")==sent,
            "Host wrong UID raw original log disagrees with receipt")
    require("CreateVertexBuffer() failed with: no response from server." in c,
            "wrong UID original Client did not log matching response rejection")
    return {"schema":SCHEMA,"tested_S2_CI":RUN_ID,"tested_S2_commit":S2_COMMIT,
        "status":"S2_ORIGINAL_DEFAULT96_AND_WRONG_UID_RAW_LOGS_INDEPENDENTLY_VERIFIED",
        "actual_pristine_pair_sha256":original,
        "positive_default_sessions":results,
        "wrong_uid_actual_client_log_sha256":sha(client),
        "wrong_uid_actual_host_log_sha256":sha(host),
        "wrong_uid_rejected_at_CreateVB":True,
        "game_default_indefinite_nonreader_safety_proven":False,
        "unpaced_game_default_contention_liveness_proven":False,
        "GPU_VRAM_bytes_proven":False,"game_pixels_proven":False,
        "fps_eligible":False,"player_ready":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair-dir",required=True,type=Path)
    p.add_argument("--logs-dir",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:d=audit(a.pair_dir,a.logs_dir);rc=0
    except (OSError,ValueError,KeyError,json.JSONDecodeError) as e:
        d={"schema":SCHEMA,"status":"FAIL_CLOSED","error":str(e),
            "fps_eligible":False,"player_ready":False};rc=2
    a.out.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(d["status"]);return rc
if __name__=="__main__":raise SystemExit(main())

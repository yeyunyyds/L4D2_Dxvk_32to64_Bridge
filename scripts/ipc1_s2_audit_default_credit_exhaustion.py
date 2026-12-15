# SPDX-License-Identifier: MIT
"""Read-only offline forensic audit of the exact S2 restored-credit native artifact.
No game, native process rerun, transport mutation or release authorization.
Usage: python scripts/ipc1_s2_audit_default_credit_exhaustion.py evidence.zip
"""
import argparse
import hashlib
import json
import re
import zipfile

ARTIFACT_SHA="71582ca35af8ce745ca65e4838bc211f48b531889f705e449eefb3cb4ee83bd0"
CREDIT_SHA="aa28b2128e224257bc87c62f8437a276954486a38b16d08d2331aea352ad2f94"
SEED=14695981039346656037
PRIME=1099511628211
MOD=1<<64
MASK=MOD-1
FAIL_OPEN="Max retries reached waiting on the server to process enough data to prevent a overwrite!"
RESOURCE=re.compile(r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) uid=(\d+) bytes=(\d+) fnv64=([0-9a-f]{16}) data_pos=(\d+) data_total=(\d+)")
HOST_CREDIT=re.compile(r"IPC1_S2_HOST_CREDIT phase=(PRE|POST) tick_ms=(\d+) uid=(\d+) command=(\d+) header_end=(\d+) reader_pos=(\d+) server_pos=(-?\d+) expected_pos=(-?\d+) reset_required=([01])")
CLIENT_CREDIT=re.compile(r"IPC1_S2_CLIENT_CREDIT phase=([A-Z_]+) tick_ms=(\d+) uid=(\d+) command=(\d+) writer_pos=(\d+) server_pos=(-?\d+) expected_pos=(-?\d+) reset_required=([01]) bridge_running=([01])")
def require(ok,message):
    if not ok: raise ValueError(message)
def sha(data): return hashlib.sha256(data).hexdigest()
def bytes_for(seed,n): return bytes((seed+17*i)&255 for i in range(n))
def fnv(data,h=SEED):
    for v in data: h=((h^v)*PRIME)&MASK
    return h
def large_digest(seed,blocks=32768):
    # FNV xor only affects the low byte. For fixed low starting byte,
    # a 256-byte periodic block has affine high-word transform a*h+b.
    # When the low byte returns to its start, compose the same transform.
    block=bytes_for(seed,256)
    after=fnv(block)
    require(after%256==SEED%256,"FNV low-byte period changed")
    a=pow(PRIME,256,MOD)
    b=(after-a*SEED)%MOD
    h=SEED
    while blocks:
        if blocks&1: h=(a*h+b)%MOD
        b=b*(a+1)%MOD
        a=a*a%MOD
        blocks//=2
    return f"{h:016x}"
def expected():
    seeds=[bytes_for(0x21,48),bytes_for(0x52,6),b"".join(bytes_for(0x31+y,16) for y in range(4))]
    return [f"{fnv(x):016x}" for x in seeds]+[large_digest(s) for s in range(128,155)]
def sole(paths,why):
    require(len(paths)==1,why+" missing or ambiguous")
    return paths[0]
def audit(path):
    with open(path,"rb") as f: require(sha(f.read())==ARTIFACT_SHA,"not the pinned #49399438839 evidence ZIP")
    report={}
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names)),"duplicate ZIP entries")
        def read(p): return z.read(p).decode("utf-8",errors="replace")
        def receipt(suffix):
            return json.loads(read(sole([p for p in names if p.endswith("/"+suffix)],suffix)))
        outer=receipt("ipc1-s2-outer-abi.json")
        require(outer["restored_original_host_switch_cases"]["original_post_command_reader_credit"]==CREDIT_SHA,"upstream credit closure SHA")
        source=receipt("ipc1-s2-source-receipt.json")
        require(source["source_commit"]=="9aa74f8dfad2188efbd0f717c64d9f8fa909787e" and len(source["ipc_blobs"])==7,"original source provenance")
        pair=receipt("paired-binary-receipt.json")
        require(pair["original_ipc_blobs_verified"]==7,"native pair provenance")
        for label,suffix in (("healthy",""),("delayed","-delayed"),("diagnostic","-delayed-client-credit")):
            r=receipt("real-original-default-96MiB-unpaced"+suffix+"-receipt.json")
            require(r["actual_pristine_x86_Client_DLL_sha256"]==pair["native_binaries"]["client32"]["sha256"] and r["actual_pristine_x64_Host_EXE_sha256"]==pair["native_binaries"]["host64"]["sha256"],"pristine pair receipt mismatch")
            require(r["source_default_channel_bytes"]==96*1024*1024 and r["source_default_command_timeout_ms"]==1000 and r["source_default_command_retries"]==300 and not r["per_round_Host_Reply_Fence"],"original profile mismatch")
            require(r["test_only_x86_Client_credit_observer"]==(label=="diagnostic"),"observer role mismatch")
            require((r["actual_lab_x86_Client_DLL_sha256"]!=r["actual_pristine_x86_Client_DLL_sha256"])==(label=="diagnostic"),"observer identity mismatch")
            c=sole([p for p in names if p.endswith("/bridge-client.log") and sha(z.read(p))==r["actual_x86_Client_log_sha256"]],"client log")
            h=sole([p for p in names if p.endswith("/bridge-host-x64.log") and sha(z.read(p))==r["actual_x64_Host_log_sha256"]],"host log")
            require(c.rsplit("/",1)[0]==h.rsplit("/",1)[0],"mixed sessions")
            guid=c.split("/")[-2]
            require(sha(guid.encode("ascii"))==r["session_guid_sha256"],"GUID digest")
            cl,hl=read(c),read(h)
            require("Launching server with GUID "+guid in cl and "Launched server with GUID "+guid in hl,"native log GUID")
            base=c.split("/L4D2BridgeLogs/")[0]
            for file,key in (("client-probe-stdout.log","raw_client_stdout_file_sha256"),("client-probe-stderr.log","raw_client_stderr_file_sha256"),("native-progress.log","raw_native_progress_file_sha256")):
                require(sha(z.read(base+"/"+file))==r[key],"raw "+file+" digest")
            out=read(base+"/client-probe-stdout.log")
            begins={int(i):int(t) for i,t in re.findall(r"UNLOCK_BEGIN index=(\d+) tick_ms=(\d+)",out)}
            ends={int(i):int(t) for i,t in re.findall(r"UNLOCK index=(\d+) tick_ms=(\d+)",out)}
            require(list(begins)==list(ends)==list(range(27)) and r["client32_exit_code"]==0 and not r["external_watchdog_killed"],"native completion")
            require("IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_END" in out and "IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS" in out,"final ACK/teardown")
            records=RESOURCE.findall(hl)
            require(len(records)==hl.count("IPC1_S2_HOST_RESOURCE_BYTES")==30,"resource count")
            require([x[0] for x in records]==["VB","IB","SURFACE"]+["VB"]*27,"resource types")
            require([int(x[2]) for x in records]==[48,6,64]+[8388608]*27,"resource sizes")
            require([x[3] for x in records]==expected(),"independent CPU-source FNV mismatch")
            uids=[int(x[1]) for x in records]
            require(all(a<b for a,b in zip(uids,uids[1:])),"nonmonotonic resource UID")
            cursors=[int(x[4]) for x in records]
            require({int(x[5]) for x in records}=={25156544},"default capacity words")
            require(all(0<=i<25156544 for i in cursors),"cursor range")
            require(sum(a>b for a,b in zip(cursors,cursors[1:]))==2,"physical wraps")
            exhausted=FAIL_OPEN in cl
            require(exhausted==r["observed_original_retry_exhaustion"]==(label!="healthy"),"retry result mismatch")
            result={"all_30_cpu_source_fnv_match":True,"verified_logical_bytes":226492534,"physical_wraps":2,"resource_uids":uids,"original_retry_exhausted":exhausted,"client_exit":0,"host_exit":r["actual_host64_process_at_end"]["exit_code"],"player_ready":False}
            if exhausted:
                require(not r["unpaced_full_NVIDIA_96MiB_pass"] and r["unpaced_failure_class"]=="ORIGINAL_READER_CREDIT_EXHAUSTED","negative admission classification")
                require(r["actual_host64_process_at_end"]["exit_code"]==0,"host exit not observed")
                require(cl.index("Data Queue overwrite condition triggered")<cl.index(FAIL_OPEN)<cl.index("DataQueue overwrite condition resolved"),"original fail-open chronology")
                require("IPC1_S2_LAB_HOST_STALL_END ms=1500" in hl,"Host resumed")
                rows=[json.loads(line) for line in read(base+"/native-progress.log").splitlines()]
                stable=[q for q in rows if q["client_last_unlock_begin"]==11 and q["client_last_unlock_completed"]==10 and q["host_last_credit"] and q["host_last_credit"]["uid"]==29]
                require(len(stable)>=50,"not sustained native stall")
                for q in stable:
                    hc=q["host_last_credit"]
                    require(q["host_process"]["alive"] is True and q["client_exit_code"] is None and hc["server_pos"]==23068854 and hc["expected_pos"]==23068853 and hc["reset_required"]==1,"same-command stall state")
                require(ends[11]-begins[11]==301937,"actual blocked Unlock timing")
                post29=sole([m for m in HOST_CREDIT.finditer(hl) if m.group(1)=="POST" and int(m.group(3))==29],"Host UID29 post")
                pre30=sole([m for m in HOST_CREDIT.finditer(hl) if m.group(1)=="PRE" and int(m.group(3))==30],"Host UID30 pre")
                require(int(post29.group(2))<ends[11]<int(pre30.group(2)),"Host received UID30 before client returned")
                result.update({"blocked_upload_index":11,"blocked_unlock_ms":ends[11]-begins[11],"stable_native_samples":len(stable),"host_last_uid_during_stall":29,"first_post_stall_uid":30,"host_server_pos":23068854,"client_expected_pos":23068853,"reset_required":1,"original_credit_release_log_count":hl.count("DataQueue overwrite condition resolved")})
                if label=="diagnostic":
                    samples=[m for m in CLIENT_CREDIT.finditer(cl) if int(m.group(3))==30]
                    require([m.group(1) for m in samples]==["BEFORE_CTOR_CANDIDATE","AFTER_CTOR","BEFORE_BLOB","AFTER_BLOB","AFTER_DTOR"],"actual Client UID30 phases")
                    require(int(samples[2].group(2))==begins[11] and int(samples[3].group(2))==ends[11] and int(samples[2].group(5))==23068858 and int(samples[3].group(5))==2097152,"actual blocked blob positions/timing")
                    require(all(q["client_last_credit"]["uid"]==30 and q["client_last_credit"]["phase"]=="BEFORE_BLOB" for q in stable),"same actual Client UID missing")
                    result["actual_client_uid30_before_blob_to_after_blob_ms"]=301937
            report[label]=result
    return {"source_run":49399438839,"evidence_artifact":16815210652,"evidence_zip_sha256":ARTIFACT_SHA,"host_credit_sha256":CREDIT_SHA,"verdict":"ORIGINAL_DEFAULT_PROFILE_CIRCULAR_WAIT_RETRY_EXHAUSTION_NO_CPU_SOURCE_FNV_MISMATCH_IN_THIS_FIXTURE","sessions":report,"release_approved":False,"gpu_pixels_verified":False,"fps_claim":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("zip")
    args=p.parse_args()
    for s in (128,129,154):
        require(large_digest(s,3)==f"{fnv(bytes_for(s,768)):016x}","FNV acceleration selftest")
    print(json.dumps(audit(args.zip),indent=2,sort_keys=True))

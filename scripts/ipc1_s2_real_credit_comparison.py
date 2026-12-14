# SPDX-License-Identifier: MIT
"""Focused real Client32/Host64 source-closure comparison, research only.

One original Client DLL, same default configuration, same 27x8MiB fixture.
A = historical LDB overlay omission; B = exact upstream Host credit block.
External watchdog, original exhaustion, byte/UID mismatch and successful
recovery are separate outcomes. Do not infer safety from a diagnosis.
"""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

import ipc1_s2_real_handshake as handshake
from ipc1_s2_default_unpaced import (
    verify_client_stdout, verify_observed_1500ms_Host_pause, FAIL_OPEN, PREFIX
)
from ipc1_s2_real_d3d9_resource import (
    ROOT,WORK,CLIENT,HOST,CONFIG,sha,assert_original_default_profile,
    verify_default_ring,DEVICE_HOST_MARKER
)
CREDIT = re.compile(
    r"IPC1_S2_CREDIT_SNAPSHOT uid=(\d+) header_end=(\d+) reader_pos=(\d+) "
    r"published_read=(-?\d+) expected=(-?\d+) reset=([01])"
)

def read(path):
    try:return path.read_text(encoding="utf-8",errors="replace")
    except OSError:return ""

def latest(lab,out):
    c=list(lab.rglob("bridge-client.log"))
    h=list(lab.rglob("bridge-host-x64.log"))
    cl=read(c[0]) if len(c)==1 else ""
    hl=read(h[0]) if len(h)==1 else ""
    done=[int(i) for i in re.findall(re.escape(PREFIX)+r"(\d+)",read(out))]
    begun=[int(i) for i in re.findall(r"IPC1_S2_CLIENT_UNLOCK_BEGIN index=(\d+)",read(out))]
    rows=[list(map(int,m.groups())) for m in CREDIT.finditer(hl)]
    last=(dict(zip(("uid","header_end","reader_pos","published_read","expected","reset"),rows[-1])) if rows else None)
    return {
      "client_unlock_begun":begun,
      "client_unlock_completed":done,
      "host_resource_events":hl.count("IPC1_S2_HOST_RESOURCE_BYTES"),
      "host_credit_snapshots":len(rows),
      "host_last_credit":last,
      "client_overwrite_wait_seen":"Waiting on server to process enough data from data queue" in cl,
      "client_original_retry_exhausted":FAIL_OPEN in cl,
      "host_credit_release_log_count":hl.count("DataQueue overwrite condition resolved"),
      "host_pause_end_seen":"IPC1_S2_LAB_HOST_STALL_END ms=1500" in hl,
    }

def classify(watchdog,exhausted,exit_code,complete,parity):
    if exhausted:
        return "ORIGINAL_READER_CREDIT_EXHAUSTED"
    if watchdog:
        return "BOUNDED_LIVENESS_WATCHDOG"
    if exit_code != 0:
        return "NATIVE_CLIENT_API_OR_PROCESS_FAILURE"
    if not complete:
        return "MISSING_CLIENT_FINAL_ACK_OR_TEARDOWN"
    if not parity:
        return "HOST_RESOURCE_BYTE_UID_OR_WRAP_MISMATCH"
    return "FULL_NATIVE_RECOVERY"

def selftest():
    assert classify(True,False,1,False,False)=="BOUNDED_LIVENESS_WATCHDOG"
    assert classify(True,True,1,False,False)=="ORIGINAL_READER_CREDIT_EXHAUSTED"
    assert classify(False,True,0,True,True)=="ORIGINAL_READER_CREDIT_EXHAUSTED"
    assert classify(False,False,9,False,False)=="NATIVE_CLIENT_API_OR_PROCESS_FAILURE"
    assert classify(False,False,0,True,False)=="HOST_RESOURCE_BYTE_UID_OR_WRAP_MISMATCH"
    assert classify(False,False,0,True,True)=="FULL_NATIVE_RECOVERY"
    print("IPC1_S2_FOCUSED_CLASSIFICATION_SELFTEST_PASS",flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--arm",choices=("omitted","restored"),default="restored")
    ap.add_argument("--host",type=Path)
    ap.add_argument("--probe",type=Path)
    ap.add_argument("--healthy",action="store_true")
    ap.add_argument("--timeout",type=int,default=370)
    args=ap.parse_args()
    if args.self_test:selftest();return 0
    if sys.platform!="win32" or not args.host or not args.probe:
        ap.error("real Windows Host and x86 fixture required")
    if not 30<=args.timeout<=420:ap.error("bounded watchdog 30..420 seconds")
    if args.arm=="omitted" and args.healthy:ap.error("reuse historical healthy result")
    pair=json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if pair["original_ipc_blobs_verified"]!=7:
        raise ValueError("original transport source proof missing")
    if sha(CLIENT)!=pair["native_binaries"]["client32"]["sha256"] or sha(HOST)!=pair["native_binaries"]["host64"]["sha256"]:
        raise ValueError("original pristine binaries differ from PE receipt")
    if sha(args.host)==sha(HOST):
        raise ValueError("lab Host must be a separately observed binary")
    assert_original_default_profile()
    source_receipt=WORK/("credit-source-restored.json" if args.arm=="restored" else "credit-source-omitted.json")
    provenance=json.loads(source_receipt.read_text(encoding="utf-8"))
    if provenance["verbatim_original_host_credit_restored"] != (args.arm=="restored"):
        raise ValueError("Host source comparison arm mismatch")
    label=args.arm+("-healthy" if args.healthy else "-delayed")
    lab=WORK/("real-credit-"+label+"-"+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    rt=lab/".l4d2bridge";rt.mkdir()
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    dll=lab/"d3d9.dll"; host=rt/"L4D2Bridge64.exe"
    shutil.copy2(args.probe,exe);shutil.copy2(CLIENT,dll)
    shutil.copy2(args.host,host);shutil.copy2(CONFIG,rt/"bridge.conf")
    with (rt/"bridge.conf").open("a",encoding="utf-8") as file:
        file.write("\nsendCreateFunctionServerResponses = True\n")
    out=lab/"fixture-stdout.log";err=lab/"fixture-stderr.log"
    result={
      "arm":label,"source_credit":provenance,"source_default_96MiB":True,
      "external_watchdog_seconds":args.timeout,"original_nominal_wait_seconds":300,
      "watchdog_killed":False,"host_binary_sha256":sha(host),
      "client_binary_sha256":sha(dll),"config_sha256":sha(rt/"bridge.conf"),
      "fixture_sha256":sha(exe),"samples":[],"player_ready":False,
      "gpu_pixels":False,"performance_claim":False
    }
    proc=None
    start=time.monotonic()
    try:
      with out.open("wb") as o,err.open("wb") as e:
        proc=subprocess.Popen([str(exe),str(dll),"--default-unpaced"],cwd=lab,stdout=o,stderr=e)
        result["client_pid"]=proc.pid
        previous=-5
        while proc.poll() is None:
            elapsed=time.monotonic()-start
            if elapsed-previous>=5:
                sample=latest(lab,out)
                sample["elapsed_seconds"]=round(elapsed,3)
                result["samples"].append(sample)
                previous=elapsed
                print("IPC1_S2_CREDIT_PROGRESS",json.dumps(sample),flush=True)
            if elapsed>=args.timeout:
                result["watchdog_killed"]=True
                kill=subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],capture_output=True,timeout=10,check=False)
                result["watchdog_taskkill_status"]=kill.returncode
                break
            time.sleep(0.25)
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill();proc.wait(timeout=5)
      result["client_exit_code"]=proc.returncode
      result["elapsed_seconds"]=round(time.monotonic()-start,3)
      result["final_progress"]=latest(lab,out)
      result["fixture_stdout_sha256"]=sha(out);result["fixture_stderr_sha256"]=sha(err)
      result["fixture_stderr_tail"]=read(err)[-1000:]
      guid,c,h=handshake.find_fresh_log_pair(lab)
      cl,hl=read(c),read(h)
      result["session_guid_sha256"]=hashlib.sha256(guid.encode("ascii")).hexdigest()
      result["client_log_sha256"]=sha(c);result["host_log_sha256"]=sha(h)
      si=c.parent/"session-info.txt"
      if si.exists():
          result["session_info_sha256"]=sha(si)
          result["session_process_records"]=[line for line in read(si).splitlines() if "event=process-start" in line]
      if not args.healthy:verify_observed_1500ms_Host_pause(hl)
      if DEVICE_HOST_MARKER not in hl:raise ValueError("actual Host device creation missing")
      exhausted=FAIL_OPEN in cl
      complete=False;parity=False
      try:
          verify_client_stdout(read(out));complete=True
      except ValueError as e:result["client_completion_detail"]=str(e)
      if complete and proc.returncode==0:
          try:
              result.update(verify_default_ring(hl));parity=True
          except ValueError as e:result["host_parity_detail"]=str(e)
      result["original_retry_exhausted"]=exhausted
      result["final_ack_and_teardown"]=complete
      result["full_host_parity"]=parity
      result["classification"]=classify(result["watchdog_killed"],exhausted,proc.returncode,complete,parity)
      result["admission_pass"]=result["classification"]=="FULL_NATIVE_RECOVERY"
      print("IPC1_S2_CREDIT_COMPARISON_RESULT arm="+label+" classification="+result["classification"]+
            " player_ready=0 original_algorithm_changed=0",flush=True)
      # Negative diagnosis is evidence, not a successful game gate. Keep
      # comparison workflow running so both A and B receipts are uploaded.
      return 0
    except (ValueError,OSError,subprocess.TimeoutExpired,KeyError) as e:
      result["classification"]="MISSING_OR_INVALID_COMPARISON_EVIDENCE"
      result["failure_detail"]=str(e)
      print("IPC1_S2_CREDIT_COMPARISON_EVIDENCE_FAILURE",str(e),flush=True)
      return 1
    finally:
      if proc is not None and proc.poll() is None:
          subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],capture_output=True,timeout=10,check=False)
      (WORK/("credit-comparison-"+label+".json")).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")

if __name__=="__main__":sys.exit(main())

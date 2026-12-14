# SPDX-License-Identifier: MIT
"""Physical native original Client32 ↔ stalled test-only Host64 negative oracle.

This intentionally exercises original NVIDIA IPC1 in a lab-only *reduced*
1MiB data channel and finite 25ms x2 command wait. It NEVER claims a
failure with the 96MiB / default timeout player configuration.
Expected-negative CI success means original SOURCE-EXACT retry exhaustion
was observed, NOT that silent overwrites are safe or fixed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import uuid

import ipc1_s2_real_handshake as handshake
from ipc1_s2_real_d3d9_resource import sha

ROOT=handshake.ROOT
WORK=handshake.WORK
CLIENT=handshake.CLIENT
HOST_ORIGINAL=handshake.HOST
CONFIG=handshake.CONFIG
PROBE=WORK/"ipc1_s2_real_d3d9_resource.exe"
STALLED_HOST=WORK/"ipc1_s2_INSTRUMENTED_STALLED_NOT_PLAYER_READY_host64.exe"
RECEIPT=WORK/"real-host-stall-expected-negative-receipt.json"
STALL_BEGIN="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
STALL_END="IPC1_S2_LAB_HOST_STALL_END ms=1500"
OVERWRITE="Data Queue overwrite condition triggered"
EXHAUSTED="Max retries reached waiting on the server to process enough data to prevent a overwrite!"
MISCLEARED="DataQueue overwrite condition resolved"

def classify(client_log:str,host_log:str,output:str):
    guid=handshake.verify(client_log,host_log)
    if STALL_BEGIN not in host_log:
        raise ValueError("actual Host instrumented bounded stall not observed")
    if "IPC1_S2_LAB_CLIENT_BURST_BEGIN" not in output:
        raise ValueError("real original Client burst did not begin")
    if OVERWRITE not in client_log or EXHAUSTED not in client_log:
        raise ValueError("original NVIDIA finite-timeout data-writer exhaustion NOT observed")
    if MISCLEARED not in client_log:
        raise ValueError("original source fail-open marker after exhaustion absent")
    if client_log.find(OVERWRITE)>client_log.find(EXHAUSTED):
        raise ValueError("timeout exhausted before original overwrite warning")
    if client_log.find(EXHAUSTED)>client_log.find(MISCLEARED):
        raise ValueError("missing source-exact original post-timeout continuation")
    return {"session_guid_sha256":hashlib.sha256(guid.encode("ascii")).hexdigest(),
            "original_data_queue_overwrite_warn":True,
            "original_writer_finite_retries_exhausted":True,
            "original_source_exhaustion_returns_without_fault":True,
            "inherited_original_fail_open_negative_reproduced":True,
            "test_only_host_stall_started":True,
            "test_only_host_stall_completed":STALL_END in host_log,
            "client_burst_unlock_completed":len(re.findall(
                r"IPC1_S2_LAB_CLIENT_BURST_UNLCK index=\d+",output))}

def selftest():
    guid="12345678-1234-4234-8234-1234567890ab"
    c="Launching server with GUID "+guid+"\n"+"\n".join(handshake.CLIENT_ORDER)+\
       "\n"+OVERWRITE+"\n"+EXHAUSTED+"\n"+MISCLEARED
    h="Launched server with GUID "+guid+"\n"+"\n".join(handshake.HOST_ORDER)+\
       "\n"+STALL_BEGIN+"\n"+STALL_END
    o="IPC1_S2_LAB_CLIENT_BURST_BEGIN rounds=12 bytes_each=262144\n"+\
      "IPC1_S2_LAB_CLIENT_BURST_UNLCK index=0\n"
    assert classify(c,h,o)["inherited_original_fail_open_negative_reproduced"]
    for cc,hh,oo in (
        (c.replace(EXHAUSTED,"FAIL_NEVER_SEEN"),h,o),
        (c.replace(MISCLEARED,"FAIL_NEVER_SEEN"),h,o),
        (c,h.replace(STALL_BEGIN,"NO_STALL"),o),
        (c,h.replace(guid,"11111111-1111-4111-8111-111111111111"),o),
        (c,h,o.replace("IPC1_S2_LAB_CLIENT_BURST_BEGIN","BURST_NOT_RUN")),
        (c.replace(OVERWRITE,"NO_WRITER_WARNING"),h,o),
        (c.replace(OVERWRITE+"\n"+EXHAUSTED,EXHAUSTED+"\n"+OVERWRITE),h,o),
    ):
        try: classify(cc,hh,oo)
        except ValueError: continue
        raise AssertionError("stalled real Host expected-negative oracle accepted forgery")
    print("IPC1_S2_REAL_STALLED_HOST_NEGATIVE_ORACLE_SELFTEST_PASS",flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--timeout",type=int,default=25)
    args=ap.parse_args()
    if args.self_test:
        selftest()
        return 0
    if sys.platform!="win32":
        raise RuntimeError("this is a genuine Windows x86 DLL and x64 Host trial")
    if args.timeout<10 or args.timeout>45:
        raise ValueError("process watchdog must be 10..45 seconds")
    for f in (CLIENT,HOST_ORIGINAL,CONFIG,PROBE,STALLED_HOST):
        if not f.is_file():
            raise FileNotFoundError(str(f))
    src=json.loads((ROOT/"work/ipc1-s2-source-receipt.json").read_text(encoding="utf-8"))
    orig=json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if src.get("source_commit")!="9aa74f8dfad2188efbd0f717c64d9f8fa909787e" or len(src.get("ipc_blobs",{}))!=7:
        raise RuntimeError("not original NVIDIA seven blobs")
    if orig.get("original_ipc_blobs_verified")!=7 or sha(HOST_ORIGINAL)!=orig["native_binaries"]["host64"]["sha256"]:
        raise RuntimeError("stalled Host test may not modify original matched pair")
    lab=WORK/("real-host-stall-"+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    runtime=lab/".l4d2bridge"
    runtime.mkdir()
    dll=lab/"d3d9.dll"
    host=runtime/"L4D2Bridge64.exe"
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    shutil.copy2(CLIENT,dll)
    shutil.copy2(STALLED_HOST,host)
    shutil.copy2(PROBE,exe)
    shutil.copy2(CONFIG,runtime/"bridge.conf")
    with (runtime/"bridge.conf").open("a",encoding="utf-8") as f:
        f.write("\n# IPC1 S2 ADVERSE LAB ONLY — NOT GAME CONFIG\n")
        f.write("clientChannelMemSize = 1048576\n")
        f.write("useSharedHeap = False\n")
        f.write("sendCreateFunctionServerResponses = True\n")
        f.write("disableTimeouts = False\n")
        f.write("infiniteRetries = False\n")
        f.write("commandTimeout = 25\n")
        f.write("commandRetries = 2\n")
    receipt={
      "scenario":"small-ring-finite-retries-stalled-host-EXPECTED-NEGATIVE",
      "original_upstream_transport_files":7,
      "actual_client32_sha256":sha(dll),
      "actual_pristine_host64_sha256":sha(HOST_ORIGINAL),
      "test_only_stalled_host64_sha256":sha(host),
      "lab_config":{"clientChannelMemSize":1048576,
                    "useSharedHeap":False,
                    "disableTimeouts":False,
                    "commandTimeout_ms":25,
                    "commandRetries":2,
                    "stall_ms":1500},
      "expected_negative_proven":False,
      "game_default_config_tested":False,
      "safe_failure_proven":False,
      "player_ready":False,
      "performance_claim_authorized":False
    }
    error=None
    proc=None
    try:
        proc=subprocess.Popen([str(exe),str(dll),"--stall-burst"],cwd=lab,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              text=True,errors="replace")
        try:
            out,err=proc.communicate(timeout=args.timeout)
            receipt["client32_exit_code"]=proc.returncode
            receipt["external_watchdog_terminated_client"]=False
        except subprocess.TimeoutExpired:
            # A timed-out client is not positive proof of failure handling.
            # Kill the entire forked Windows process tree and keep logs.
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
            out,err=proc.communicate(timeout=5)
            receipt["client32_exit_code"]=proc.returncode
            receipt["external_watchdog_terminated_client"]=True
        guid,c,h=handshake.find_fresh_log_pair(lab)
        cl=c.read_text(encoding="utf-8",errors="replace")
        hl=h.read_text(encoding="utf-8",errors="replace")
        evidence=classify(cl,hl,out)
        receipt.update(evidence)
        receipt["original_client_log_sha256"]=sha(c)
        receipt["test_stalled_host_log_sha256"]=sha(h)
        receipt["expected_negative_proven"]=True
        print("IPC1_S2_REAL_ORIGINAL_DLL_HOST_STALL_FAIL_OPEN_EXPECTED_NEGATIVE "
              "physical_client32=1 physical_stalled_host64=1 same_guid=1 "
              "source_exact_original_syncDataQueue=1 real_writer_exhausted=1 "
              "original_fail_open_after_exhaustion=1 "
              "DEFAULT_GAME_CONFIG_NOT_TESTED=1 "
              "original_safety_not_proven=1 release_approved=0",flush=True)
    except (OSError,ValueError,subprocess.TimeoutExpired,KeyError) as exc:
        error=type(exc).__name__+": "+str(exc)[:800]
        receipt["failure_class"]=error
        print("IPC1_S2_REAL_ORIGINAL_DLL_HOST_STALL_NEGATIVE_NOT_PROVEN "+error,flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
        RECEIPT.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",
                           encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

# SPDX-License-Identifier: MIT
"""Real native original Client32 DLL / test-only Host64 wrong UID reply oracle.

The physical original Host reply is sent with incorrect UID using the
unaltered original NVIDIA reverse Command wire. Require actual x86 Client
strict specific-response rejection; a timeout/watchdog alone cannot pass.
No player build, game pixels, or assertion of default ring liveness.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import ipc1_s2_real_handshake as handshake
from ipc1_s2_real_d3d9_resource import (
    HOST, CLIENT, CONFIG, PROBE, WORK, ROOT, sha, assert_original_default_profile
)

WRONG_HOST=WORK/"ipc1_s2_INSTRUMENTED_WRONG_UID_NOT_PLAYER_READY_host64.exe"
RECEIPT=WORK/"real-wrong-uid-response-expected-negative-receipt.json"
WRONG=re.compile(r"IPC1_S2_LAB_WRONG_UID_CREATEVB expected=(\d+) sent=(\d+) bytes=48")
CLIENT_ERR="CreateVertexBuffer() failed with: no response from server."
PROBE_ERR="IPC1_S2_REAL_D3D9_FAIL stage=CreateVertexBuffer"

def classify(client_log:str,host_log:str,out:str,err:str,returncode:int):
    guid=handshake.verify(client_log,host_log)
    matches=WRONG.findall(host_log)
    if len(matches)!=1:
        raise ValueError("exactly one actual original Host64 wrong CreateVB UID publication required")
    expected, sent=map(int,matches[0])
    if not 0<=expected<=0xffffffff or sent!=((expected+1)&0xffffffff):
        raise ValueError("actual sent Host Response UID must differ by exactly one")
    if "Server side D3D9 Device created successfully!" not in host_log:
        raise ValueError("Host did not successfully construct original D3D9 Device")
    if CLIENT_ERR not in client_log:
        raise ValueError("real original x86 Client did not reject wrong UID as no matching response")
    if PROBE_ERR not in err or returncode!=9:
        raise ValueError("real Client D3D9 CreateVB did not fail at exact API boundary")
    if "IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS" not in out:
        raise ValueError("real Client did not achieve Device handshake before wrong UID")
    if "IPC1_S2_REAL_D3D9_RESOURCES_ACK_PASS" in out:
        raise ValueError("original Client incorrectly accepted wrong UID as resource success")
    return {
      "session_guid_sha256":hashlib.sha256(guid.encode("ascii")).hexdigest(),
      "actual_original_Host_response_expected_UID":expected,
      "actual_original_Host_response_mismatched_UID":sent,
      "original_Client_strict_Bridge_Response_UID_rejected":True,
      "wrong_UID_header_accepted_as_success":False,
      "real_Client_CreateVertexBuffer_returncode":returncode,
      "original_d3d9_device_created":True
    }

def selftest():
    guid="12345678-1234-4234-8234-1234567890ab"
    c="Launching server with GUID "+guid+"\n"+"\n".join(handshake.CLIENT_ORDER)+\
      "\n"+CLIENT_ERR
    h="Launched server with GUID "+guid+"\n"+"\n".join(handshake.HOST_ORDER)+\
      "\nServer side D3D9 Device created successfully!\n"+\
      "IPC1_S2_LAB_WRONG_UID_CREATEVB expected=765 sent=766 bytes=48"
    o="IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS real_client32=1"
    e=PROBE_ERR+" hr=0x8876086c"
    assert classify(c,h,o,e,9)["original_Client_strict_Bridge_Response_UID_rejected"]
    for cc,hh,oo,ee,rc in (
      (c,h.replace("sent=766","sent=765"),o,e,9),
      (c,h.replace("bytes=48","bytes=64"),o,e,9),
      (c,h.replace(guid,"11111111-1111-4111-8111-111111111111"),o,e,9),
      (c.replace(CLIENT_ERR,"NOT_A_REJECTION"),h,o,e,9),
      (c,h,o,e,0),
      (c,h,o,e.replace(PROBE_ERR,"WRONG_API_FAILURE"),9),
      (c,h,o+"\nIPC1_S2_REAL_D3D9_RESOURCES_ACK_PASS",e,9),
    ):
        try:classify(cc,hh,oo,ee,rc)
        except ValueError:continue
        raise AssertionError("wrong-UID native strict reply oracle accepted forged evidence")
    print("IPC1_S2_REAL_WRONG_UID_RESPONSE_ORACLE_NEGATIVES_PASS",flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--timeout",type=int,default=20)
    args=ap.parse_args()
    if args.self_test:
        selftest();return 0
    if sys.platform!="win32":
        raise RuntimeError("real Windows x86 Client DLL ↔ x64 Host EXE required")
    if not 8<=args.timeout<=35:
        raise ValueError("strict external process watchdog 8..35s")
    for f in (CLIENT,HOST,CONFIG,PROBE,WRONG_HOST):
        if not f.is_file():
            raise FileNotFoundError(str(f))
    assert_original_default_profile()
    src=json.loads((ROOT/"work/ipc1-s2-source-receipt.json").read_text(encoding="utf-8"))
    pair=json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if src.get("source_commit")!="9aa74f8dfad2188efbd0f717c64d9f8fa909787e" or len(src.get("ipc_blobs",{}))!=7:
        raise RuntimeError("NVIDIA original seven-file provenance missing")
    if pair.get("original_ipc_blobs_verified")!=7 or sha(HOST)!=pair["native_binaries"]["host64"]["sha256"]:
        raise RuntimeError("Host original PE SHA proof missing or binary was mutated")
    lab=WORK/("real-wrong-uid-"+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    runtime=lab/".l4d2bridge"
    runtime.mkdir()
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    dll=lab/"d3d9.dll"
    host=runtime/"L4D2Bridge64.exe"
    shutil.copy2(PROBE,exe)
    shutil.copy2(CLIENT,dll)
    shutil.copy2(WRONG_HOST,host)
    shutil.copy2(CONFIG,runtime/"bridge.conf")
    with (runtime/"bridge.conf").open("a",encoding="utf-8") as f:
        f.write("\n# Original default profile, explicitly require default Create HRESULT reply.\n")
        f.write("sendCreateFunctionServerResponses = True\n")
    receipt={
      "scenario":"actual-original-Host64-wrong-UID-expected-negative",
      "original_transport_source_files":7,
      "original_Client32_sha256":sha(dll),
      "original_Host64_uninstrumented_sha256":sha(HOST),
      "test_only_wrong_UID_Host64_sha256":sha(host),
      "source_default_96MiB_channel_and_wait_parameters":True,
      "original_Client_wrong_UID_rejection_proven":False,
      "player_ready":False,
      "game_pixels":False,
      "performance_claim_authorized":False
    }
    proc=None
    error=None
    try:
        proc=subprocess.Popen([str(exe),str(dll)],cwd=lab,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              text=True,errors="replace")
        out,err=proc.communicate(timeout=args.timeout)
        receipt["original_Client32_exit_code"]=proc.returncode
        guid,c,h=handshake.find_fresh_log_pair(lab)
        evidence=classify(c.read_text(encoding="utf-8",errors="replace"),
                          h.read_text(encoding="utf-8",errors="replace"),
                          out,err,proc.returncode)
        receipt.update(evidence)
        receipt["actual_original_Client_log_sha256"]=sha(c)
        receipt["actual_test_only_wrong_UID_Host_log_sha256"]=sha(h)
        receipt["original_Client_wrong_UID_rejection_proven"]=True
        print("IPC1_S2_REAL_ORIGINAL_CLIENT32_HOST64_WRONG_UID_EXPECTED_NEGATIVE "
              "same_guid=1 actual_host_response_wrong_uid=1 "
              "original_strict_Bridge_Response_wait=1 client_rejected=1 "
              "native_createvb_failure=1 source_default_queue_wait=1 "
              "player_safe_not_proven=1 game=0 player_ready=0",flush=True)
    except (ValueError,OSError,subprocess.TimeoutExpired,KeyError) as exc:
        error=type(exc).__name__+": "+str(exc)[:900]
        receipt["failure_class"]=error
        print("IPC1_S2_REAL_ORIGINAL_WRONG_UID_NEGATIVE_NOT_PROVEN "+error,flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
        RECEIPT.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

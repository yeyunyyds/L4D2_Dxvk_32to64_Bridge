# SPDX-License-Identifier: MIT
"""Real x86 original LDB/NVIDIA Client DLL -> x64 Host D3D9 resource trial.

Fail closed: a real successful Client CreateDevice, native resource HRESULTs,
and fresh same-GUID Host device log are mandatory. The final original
CreateVertexBuffer server response acts as a FIFO ordering fence, NOT a
backend byte-equivalence check. This is a correctness-only laboratory trial.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import uuid
import ipc1_s2_real_handshake as handshake

ROOT = handshake.ROOT
WORK = handshake.WORK
CLIENT = handshake.CLIENT
HOST = handshake.HOST
CONFIG = handshake.CONFIG
PROBE = WORK / "ipc1_s2_real_d3d9_resource.exe"
RECEIPT = WORK / "real-resource-roundtrip-receipt.json"
RESOURCE_MARKER = "IPC1_S2_REAL_D3D9_RESOURCES_ACK_PASS"
DEVICE_HOST_MARKER = "Server side D3D9 Device created successfully!"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def selftest():
    guid="12345678-1234-4234-8234-1234567890ab"
    c="Launching server with GUID "+guid+"\n"+"\n".join(handshake.CLIENT_ORDER)
    h="Launched server with GUID "+guid+"\n"+"\n".join(handshake.HOST_ORDER)
    for bad in (
      ("IPC1_S2_REAL_D3D9_BOOTSTRAP_PASS\n",h+"\n"+DEVICE_HOST_MARKER),
      (RESOURCE_MARKER,h),
      (RESOURCE_MARKER,h.replace(handshake.HOST_ORDER[-1],"NOT_RUNNING")),
      ("IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS\n"+RESOURCE_MARKER,
       h+"\nNOT_DEVICE")):
        try:
            handshake.verify(c,bad[1])
            if RESOURCE_MARKER not in bad[0] or "IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS" not in bad[0] or DEVICE_HOST_MARKER not in bad[1]:
                raise ValueError("required distinct authentic evidence absent")
        except ValueError:
            continue
        raise AssertionError("negative accepted")
    print("IPC1_S2_REAL_RESOURCE_ORACLE_NEGATIVES_PASS",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--timeout",type=int,default=65)
    args=parser.parse_args()
    if args.self_test:
        selftest()
        return 0
    if sys.platform != "win32":
        raise RuntimeError("Windows physical native x86/x64 processes required")
    if not 15 <= args.timeout <= 120:
        raise ValueError("bounded resource timeout must be 15..120 seconds")
    for f in (CLIENT,HOST,CONFIG,PROBE):
        if not f.is_file():
            raise FileNotFoundError(str(f))
    source=json.loads((ROOT/"work/ipc1-s2-source-receipt.json").read_text(encoding="utf-8"))
    pair=json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if source.get("source_commit") != "9aa74f8dfad2188efbd0f717c64d9f8fa909787e" or len(source.get("ipc_blobs",{}))!=7:
        raise RuntimeError("not 7/7 locked original NVIDIA IPC")
    if pair.get("original_ipc_blobs_verified") != 7:
        raise RuntimeError("missing actual matching pair attestation")
    if handshake.digest(CLIENT) != pair["native_binaries"]["client32"]["sha256"] or handshake.digest(HOST) != pair["native_binaries"]["host64"]["sha256"]:
        raise RuntimeError("actual binary hash drift from paired proof")
    lab=WORK/("real-resource-"+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    runtime=lab/".l4d2bridge"
    runtime.mkdir()
    dll=lab/"d3d9.dll"
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    host=runtime/"L4D2Bridge64.exe"
    shutil.copy2(CLIENT,dll)
    shutil.copy2(HOST,host)
    shutil.copy2(PROBE,exe)
    shutil.copy2(CONFIG,runtime/"bridge.conf")
    # Explicitly require original create ACKs for a real FIFO fence.
    with (runtime/"bridge.conf").open("a",encoding="utf-8") as f:
        f.write("\n# Lab-only: require actual x64 resource-create HRESULTs.\n")
        f.write("sendCreateFunctionServerResponses = True\n")
    receipt={
      "original_upstream_transport_files":7,
      "client32_sha256":sha(dll),
      "host64_sha256":sha(host),
      "actual_original_x86_d3d9_device":False,
      "actual_original_native_resource_calls":False,
      "same_guid_syn_ack_continue":False,
      "host_observed_device_created":False,
      "host_payload_byte_equivalence_proven":False,
      "host_original_command_uid_trace_proven":False,
      "game_pixels_verified":False,
      "performance_claim_authorized":False,
      "player_ready":False
    }
    proc=None
    error=None
    try:
        proc=subprocess.Popen([str(exe),str(dll)],cwd=lab,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              text=True,errors="replace")
        out,err=proc.communicate(timeout=args.timeout)
        receipt["client32_exit_code"]=proc.returncode
        if proc.returncode!=0:
            raise ValueError("real Client D3D9 API failed: "+err[-650:])
        if "IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS" not in out or RESOURCE_MARKER not in out or "IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS" not in out:
            raise ValueError("Client did not prove full resource sequence/teardown")
        guid,c,h=handshake.find_fresh_log_pair(lab)
        host_text=h.read_text(encoding="utf-8",errors="replace")
        if DEVICE_HOST_MARKER not in host_text:
            raise ValueError("host original CreateDevice implementation not observed")
        receipt["same_guid_syn_ack_continue"]=True
        receipt["actual_original_x86_d3d9_device"]=True
        receipt["host_observed_device_created"]=True
        receipt["actual_original_native_resource_calls"]=True
        receipt["session_guid_sha256"]=hashlib.sha256(guid.encode("ascii")).hexdigest()
        receipt["original_client_log_sha256"]=sha(c)
        receipt["original_host_log_sha256"]=sha(h)
        print("IPC1_S2_REAL_ORIGINAL_X86_CLIENT64_HOST_RESOURCE_PATH_PASS "
              "same_guid=1 real_host_created_device=1 vb_ib_texture_lock_unlock=1 "
              "create_reply_fence=1 full_host_payload_trace=0 game=0 fps=0 player_ready=0",
              flush=True)
    except (ValueError,subprocess.TimeoutExpired,OSError,KeyError) as exc:
        error=type(exc).__name__+": "+str(exc)[:750]
        receipt["failure_class"]=error
        print("IPC1_S2_REAL_ORIGINAL_RESOURCE_PATH_NOT_PROVEN "+error,flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
        RECEIPT.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",
                           encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

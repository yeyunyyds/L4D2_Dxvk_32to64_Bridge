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
import re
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

TRACE_RECEIPT = WORK / "real-resource-host-byte-trace-receipt.json"
TRACE_PATTERN = re.compile(r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) "
                           r"uid=(\\d+) bytes=(\\d+) fnv64=([0-9a-f]{16})")

def fnv64(data):
    h = 14695981039346656037
    for value in data:
        h = ((h ^ value) * 1099511628211) & 0xffffffffffffffff
    return f"{h:016x}"

def fixture_bytes(seed, size):
    return bytes(((seed + i*17) & 0xff) for i in range(size))

def expected_host_trace():
    return (
      ("VB",48,fnv64(fixture_bytes(0x21,48))),
      ("IB",6,fnv64(fixture_bytes(0x52,6))),
      ("SURFACE",64,fnv64(b"".join(fixture_bytes(0x31+y,16) for y in range(4)))),
    )

def verify_host_trace(host_text):
    observed = [(m.group(1),int(m.group(2)),int(m.group(3)),m.group(4))
                for m in TRACE_PATTERN.finditer(host_text)]
    expected = expected_host_trace()
    if len(observed)!=3:
        raise ValueError(f"required exactly 3 physical Host memcpy traces; got {len(observed)}")
    for event, (kind,size,checksum) in zip(observed, expected):
        if (event[0],event[2],event[3])!=(kind,size,checksum):
            raise ValueError("real Host received bytes hash/size/order mismatch: "+str(event))
    uids=[e[1] for e in observed]
    if any(x<0 or x>0xffffffff for x in uids) or not (uids[0]<uids[1]<uids[2]):
        raise ValueError("Host original command UID order invalid: "+str(uids))
    return {"host_observed_original_uids":uids,
            "host_original_resource_fnv64":{kind:checksum for kind,_,checksum in expected},
            "host_exact_resource_bytes_verified":48+6+64}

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
    examples=expected_host_trace()
    good="\\n".join("IPC1_S2_HOST_RESOURCE_BYTES kind=%s uid=%s bytes=%s fnv64=%s" %
                   (kind,100+i*2,size,digest)
                   for i,(kind,size,digest) in enumerate(examples))
    assert verify_host_trace(good)["host_exact_resource_bytes_verified"] == 118
    lines=good.splitlines()
    for candidate in (
      good.replace("fnv64=", "fnv64=0", 1),
      good.replace("bytes=48", "bytes=49", 1),
      good.replace("uid=102", "uid=100", 1),
      "\\n".join(reversed(lines)),
      "\\n".join(lines[:2]),
      "\\n".join(lines+[lines[2]]),
      good.replace("kind=SURFACE", "kind=VB", 1),
    ):
        try: verify_host_trace(candidate)
        except ValueError: continue
        raise AssertionError("Host trace oracle accepted corrupted/missing data or UID")
    print("IPC1_S2_REAL_RESOURCE_ORACLE_NEGATIVES_PASS",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--timeout",type=int,default=65)
    parser.add_argument("--trace-host",type=Path,default=None,
                        help="test-only recompiled Host observer executable; NEVER a pristine build")
    args=parser.parse_args()
    if args.self_test:
        selftest()
        return 0
    if sys.platform != "win32":
        raise RuntimeError("Windows physical native x86/x64 processes required")
    if not 15 <= args.timeout <= 120:
        raise ValueError("bounded resource timeout must be 15..120 seconds")
    for f in (CLIENT,HOST,CONFIG,PROBE,*([args.trace_host] if args.trace_host else [])):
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
    trace_mode=args.trace_host is not None
    lab=WORK/(("real-resource-trace-" if trace_mode else "real-resource-")+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    runtime=lab/".l4d2bridge"
    runtime.mkdir()
    dll=lab/"d3d9.dll"
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    host=runtime/"L4D2Bridge64.exe"
    shutil.copy2(CLIENT,dll)
    shutil.copy2(args.trace_host if trace_mode else HOST,host)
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
      "original_uninstrumented_host64_sha256":sha(HOST),
      "test_only_host_resource_observer":trace_mode,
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
        if trace_mode:
            evidence=verify_host_trace(host_text)
            receipt.update(evidence)
            receipt["host_payload_byte_equivalence_proven"]=True
            receipt["host_original_command_uid_trace_proven"]=True
            print("IPC1_S2_REAL_HOST64_RESOURCE_BYTE_PARITY_PASS "
                  "VB_bytes=48 IB_bytes=6 Surface_bytes=64 bytes_exact=118 "
                  "original_host_uid_monotonic=1 observed_after_original_memcpy=1 "
                  "instrumented_host=1 pristine_host=0 game=0 player_ready=0",flush=True)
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
        (TRACE_RECEIPT if trace_mode else RECEIPT).write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",
                           encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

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
STRESS_RECEIPT = WORK / "real-resource-ring-wrap-receipt.json"
DEFAULT_RECEIPT = WORK / "real-resource-original-default-96MiB-receipt.json"
DELAYED_RECEIPT = WORK / "real-resource-original-default-reader-recovery-receipt.json"
TRACE_PATTERN = re.compile(r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) "
                           r"uid=(\d+) bytes=(\d+) fnv64=([0-9a-f]{16})")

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

STRESS_PATTERN = re.compile(
  r"IPC1_S2_HOST_RESOURCE_BYTES kind=(VB|IB|SURFACE) "
  r"uid=(\d+) bytes=(\d+) fnv64=([0-9a-f]{16}) "
  r"data_pos=(\d+) data_total=(\d+)"
)

def verify_ring_stress(host_text):
    observations = [
        (m.group(1),int(m.group(2)),int(m.group(3)),m.group(4),
         int(m.group(5)),int(m.group(6)))
        for m in STRESS_PATTERN.finditer(host_text)
    ]
    expected = list(expected_host_trace()) + [
        ("VB",262144,fnv64(fixture_bytes(0x60+i,262144)))
        for i in range(12)
    ]
    if len(observations)!=len(expected):
        raise ValueError("required 15 physical Host consumption events, got "+str(len(observations)))
    for i,(observed,(kind,size,digest)) in enumerate(zip(observations,expected)):
        if observed[0]!=kind or observed[2]!=size or observed[3]!=digest:
            raise ValueError("physical Host large-upload mismatch at event "+str(i))
    uids=[o[1] for o in observations]
    if any(uids[i]>=uids[i+1] for i in range(len(uids)-1)):
        raise ValueError("real original Host upload UIDs not increasing")
    cursor=[o[4] for o in observations]
    capacities=[o[5] for o in observations]
    if len(set(capacities))!=1 or not 0<capacities[0]<262144:
        raise ValueError("Host original data ring is not a reduced 1MiB laboratory ring")
    if any(x<0 or x>=capacities[0] for x in cursor):
        raise ValueError("Host data cursor outside original data ring")
    wraps=sum(a>b for a,b in zip(cursor,cursor[1:]))
    if wraps<2:
        raise ValueError("fewer than two real original Host data reader cursor wraps: "+str(cursor))
    if "Max retries reached waiting on the server" in host_text:
        raise ValueError("original queue reports no-reader overwrite retry exhaustion")
    return {"real_host_ring_wraps":wraps,
            "host_original_ring_capacity_words":capacities[0],
            "host_resource_data_positions_words":cursor,
            "host_observed_original_upload_uids":uids,
            "host_verified_exact_bytes":118+12*262144,
            "original_real_source_reader_cursor_observed":True}

def assert_original_default_profile():
    source=ROOT/".deps/ipc1-nvidia-original/bridge/src/util/config/global_options.h"
    raw=source.read_text(encoding="utf-8")
    patterns=(
      r"kDefaultClientChannelMemSize\s*=\s*96\s*<<\s*20",
      r"kDefaultClientCmdQueueSize\s*=\s*3\s*<<\s*10",
      r'"commandTimeout",\s*1[\x27_]000',
      r'"commandRetries",\s*300',
      r'"disableTimeouts",\s*true',
      r'"infiniteRetries",\s*false',
      r'"useSharedHeap",\s*false',
    )
    for pat in patterns:
        if not re.search(pat,raw):
            raise ValueError("staged original default profile unexpectedly changed: "+pat)
    config=CONFIG.read_text(encoding="utf-8")
    keys=("clientChannelMemSize","clientCmdQueueSize","clientDataQueueSize",
          "commandTimeout","commandRetries","infiniteRetries",
          "disableTimeouts","useSharedHeap")
    for line in config.splitlines():
        clean=line.split("#",1)[0].strip()
        if "=" in clean and clean.split("=",1)[0].strip() in keys:
            raise ValueError("source bridge.conf overrides original default ring/wait: "+clean)
    return True

def verify_default_ring(host_text, expected_override=None):
    records=[(m.group(1),int(m.group(2)),int(m.group(3)),m.group(4),
              int(m.group(5)),int(m.group(6)))
             for m in STRESS_PATTERN.finditer(host_text)]
    expected=expected_override
    if expected is None:
        expected=list(expected_host_trace())+[
          ("VB",8*1024*1024,fnv64(fixture_bytes(0x80+i,8*1024*1024)))
          for i in range(27)
        ]
    if len(records)!=len(expected):
        raise ValueError("default Host must consume exactly %d events; observed %d"%
                         (len(expected),len(records)))
    if host_text.count("IPC1_S2_HOST_RESOURCE_BYTES")!=len(records):
        raise ValueError("malformed/unparsed default Host trace event")
    for idx,(got,(kind,size,digest)) in enumerate(zip(records,expected)):
        if (got[0],got[2],got[3])!=(kind,size,digest):
            raise ValueError("default original Host byte parity/order failed index="+str(idx))
    uids=[row[1] for row in records]
    if any(a>=b for a,b in zip(uids,uids[1:])):
        raise ValueError("default original Host upload UIDs not strictly increasing")
    caps=[row[5] for row in records]
    # Default upstream 96MiB channel includes an original 3072-slot command
    # queue, leaving ~96MiB minus header/cmd metadata in data words.
    if len(set(caps))!=1 or not 24_000_000<caps[0]<25_165_824:
        raise ValueError("NOT the original default 96MiB shared channel: "+str(set(caps)))
    cursor=[row[4] for row in records]
    if any(x<0 or x>=caps[0] for x in cursor):
        raise ValueError("default original Host cursor is out of ring bounds")
    wraps=sum(a>b for a,b in zip(cursor,cursor[1:]))
    if wraps<2:
        raise ValueError("default original Host must physically wrap twice; observed="+str(wraps))
    return {"real_default_host_reader_wraps":wraps,
            "actual_default_host_data_ring_words":caps[0],
            "real_default_host_reader_positions":cursor,
            "observed_default_host_upload_uids":uids,
            "default_complete_resource_bytes_checked":
              sum(item[1] for item in expected),
            "original_default_bridge_parameters_source_attested":True}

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
    good="\n".join("IPC1_S2_HOST_RESOURCE_BYTES kind=%s uid=%s bytes=%s fnv64=%s" %
                   (kind,100+i*2,size,digest)
                   for i,(kind,size,digest) in enumerate(examples))
    assert verify_host_trace(good)["host_exact_resource_bytes_verified"] == 118
    lines=good.splitlines()
    for candidate in (
      good.replace("fnv64=", "fnv64=0", 1),
      good.replace("bytes=48", "bytes=49", 1),
      good.replace("uid=102", "uid=100", 1),
      "\n".join(reversed(lines)),
      "\n".join(lines[:2]),
      "\n".join(lines+[lines[2]]),
      good.replace("kind=SURFACE", "kind=VB", 1),
    ):
        try: verify_host_trace(candidate)
        except ValueError: continue
        raise AssertionError("Host trace oracle accepted corrupted/missing data or UID")
    # Adversarial ring oracle: absent cursor, duplicated UID, no physical
    # wraps and altered actual large-upload digest all fail closed.
    ex=list(expected_host_trace())+[
      ("VB",262144,fnv64(fixture_bytes(0x60+i,262144))) for i in range(12)
    ]
    def synthetic(cursor):
      return "\n".join(
        "IPC1_S2_HOST_RESOURCE_BYTES kind=%s uid=%d bytes=%d fnv64=%s data_pos=%d data_total=240000" %
        (kind,100+2*i,size,digest,cursor[i])
        for i,(kind,size,digest) in enumerate(ex)
      )
    cursor=[1000,1010,1020]+[40000,100000,170000,230000,40000,100000,170000,230000,40000,100000,170000,230000]
    good_ring=synthetic(cursor)
    assert verify_ring_stress(good_ring)["real_host_ring_wraps"]>=2
    for corrupted in (
      synthetic(sorted(cursor)),
      good_ring.replace(" data_pos="," no_data_pos=",1),
      good_ring.replace("fnv64=", "fnv64=0",1),
      good_ring.replace("uid=102","uid=100",1),
      "\n".join(good_ring.splitlines()[:-1]),
    ):
      try: verify_ring_stress(corrupted)
      except ValueError: continue
      raise AssertionError("ring oracle accepted missing cursor/UID/payload/wrap")
    sample=list(expected_host_trace())+[
      ("VB",16,fnv64(fixture_bytes(0x90+i,16))) for i in range(3)
    ]
    positions=[100,24000000,200,23000000,400,22000000]
    def synthetic_default(pos):
        return "\n".join(
          "IPC1_S2_HOST_RESOURCE_BYTES kind=%s uid=%d bytes=%d fnv64=%s data_pos=%d data_total=25150000" %
          (kind,100+2*i,size,digest,pos[i]) for i,(kind,size,digest) in enumerate(sample)
        )
    valid=synthetic_default(positions)
    assert verify_default_ring(valid,expected_override=sample)["real_default_host_reader_wraps"]==2
    for bad in (
      synthetic_default(sorted(positions)),
      valid.replace("data_total=25150000","data_total=240000",1),
      valid.replace("uid=102","uid=100",1),
      valid.replace("bytes=48","bytes=49",1),
      "\\n".join(valid.splitlines()[:-1]),
    ):
        try:verify_default_ring(bad,expected_override=sample)
        except ValueError:continue
        raise AssertionError("original 96MiB default oracle accepted forged data")
    print("IPC1_S2_REAL_RESOURCE_ORACLE_NEGATIVES_PASS",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--timeout",type=int,default=65)
    parser.add_argument("--delayed-recovery",action="store_true",
                        help="require real 1500ms first 8MiB Host pause+resume under default config")
    parser.add_argument("--default-ring",action="store_true",
                        help="genuine upstream 96MiB channel, 27x8MiB ACK-fenced upload")
    parser.add_argument("--stress",action="store_true",
                        help="twelve 256KiB Host-ACK-fenced uploads with 1MiB lab data ring")
    parser.add_argument("--trace-host",type=Path,default=None,
                        help="test-only recompiled Host observer executable; NEVER a pristine build")
    args=parser.parse_args()
    if args.self_test:
        selftest()
        return 0
    if (args.stress or args.default_ring) and not args.trace_host:
        raise ValueError("ring stress requires real observed Host64 binary")
    if args.delayed_recovery and not args.default_ring:
        raise ValueError("actual delayed recovery requires default 96MiB channel test")
    if args.stress and args.default_ring:
        raise ValueError("laboratory small ring and original default ring are separate tests")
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
    if args.default_ring:
        assert_original_default_profile()
    if pair.get("original_ipc_blobs_verified") != 7:
        raise RuntimeError("missing actual matching pair attestation")
    if handshake.digest(CLIENT) != pair["native_binaries"]["client32"]["sha256"] or handshake.digest(HOST) != pair["native_binaries"]["host64"]["sha256"]:
        raise RuntimeError("actual binary hash drift from paired proof")
    trace_mode=args.trace_host is not None
    lab=WORK/(("real-resource-default-recovery-" if args.delayed_recovery else "real-resource-default-" if args.default_ring else "real-resource-stress-" if args.stress else "real-resource-trace-" if trace_mode else "real-resource-")+str(uuid.uuid4()))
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
        if args.stress:
            f.write("# Research-only: force repeated genuine data ring wraps.\n")
            f.write("clientChannelMemSize = 1048576\n")
            f.write("useSharedHeap = False\n")
    receipt={
      "original_upstream_transport_files":7,
      "client32_sha256":sha(dll),
      "host64_sha256":sha(host),
      "original_uninstrumented_host64_sha256":sha(HOST),
      "test_only_host_resource_observer":trace_mode,
      "real_original_data_ring_wrap_stress":args.stress,
      "source_default_96MiB_mode":args.default_ring,
      "real_default_1500ms_reader_recovery_test":args.delayed_recovery,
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
        proc=subprocess.Popen([str(exe),str(dll)]+(["--default-ring"] if args.default_ring else ["--stress"] if args.stress else []),cwd=lab,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              text=True,errors="replace")
        out,err=proc.communicate(timeout=args.timeout)
        receipt["client32_exit_code"]=proc.returncode
        if proc.returncode!=0:
            raise ValueError("real Client D3D9 API failed: "+err[-650:])
        if "IPC1_S2_REAL_D3D9_CREATEDEVICE_PASS" not in out or RESOURCE_MARKER not in out or "IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS" not in out:
            raise ValueError("Client did not prove full resource sequence/teardown")
        if args.default_ring and "IPC1_S2_REAL_D3D9_DEFAULT_RING_WRITES_PASS" not in out:
            raise ValueError("native x86 Client did not finish 27x8MiB Host-ACK-fenced sends")
        if args.stress and "IPC1_S2_REAL_D3D9_STRESS_WRITES_PASS" not in out:
            raise ValueError("original Client did not complete all 12 ACK-fenced large uploads")
        guid,c,h=handshake.find_fresh_log_pair(lab)
        host_text=h.read_text(encoding="utf-8",errors="replace")
        if (args.stress or args.default_ring) and "Max retries reached waiting on the server" in c.read_text(encoding="utf-8",errors="replace"):
            raise ValueError("real original Client reported reader-credit timeout exhaustion")
        if args.delayed_recovery:
            begin="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
            end="IPC1_S2_LAB_HOST_STALL_END ms=1500"
            if host_text.count(begin)!=1 or host_text.count(end)!=1 or host_text.find(begin)>=host_text.find(end):
                raise ValueError("real original Host64 1500ms reader delay+resume logs not proven")
            receipt["instrumented_host_real_delay_begin_end_proven"]=True
            receipt["host_delay_ms_from_instrumentation"]=1500
        if DEVICE_HOST_MARKER not in host_text:
            raise ValueError("host original CreateDevice implementation not observed")
        if trace_mode:
            evidence=verify_default_ring(host_text) if args.default_ring else verify_ring_stress(host_text) if args.stress else verify_host_trace(host_text)
            receipt.update(evidence)
            receipt["host_payload_byte_equivalence_proven"]=True
            receipt["host_original_command_uid_trace_proven"]=False
            receipt["observed_resource_upload_UID_order_proven"]=True
            if not args.default_ring and not args.stress:
                print("IPC1_S2_REAL_HOST64_RESOURCE_BYTE_PARITY_PASS "
                      "VB_bytes=48 IB_bytes=6 Surface_bytes=64 bytes_exact=118 "
                      "original_host_uid_monotonic=1 observed_after_original_memcpy=1 "
                      "instrumented_host=1 pristine_host=0 game=0 player_ready=0",flush=True)
        if args.delayed_recovery:
            print("IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_DELAYED_HOST_RECOVERY_PASS "
                  "original_default_channel=1 native_host_stalled_1500ms=1 "
                  "source_exact_original_transport=1 real_host_resumed=1 "
                  "client32_exit0=1 all_27_host_replies=1 host_wraps=%d "
                  "exact_bytes=%d UID_order_verified=1 game=0 player_ready=0" %
                  (receipt["real_default_host_reader_wraps"],
                   receipt["default_complete_resource_bytes_checked"]),flush=True)
        if args.default_ring:
            print("IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_NATIVE_RING_PASS "
                  "original_default_channel=1 original_default_wait_parameters=1 "
                  "client32_host64_same_guid=1 original_host_reader_wraps=%d "
                  "client_uploads=27 bytes_verified=%d actual_host_uid_monotonic=1 "
                  "health_reader_only=1 original_fail_open_stall_hazard_retained=1 "
                  "game=0 player_ready=0" %
                  (receipt["real_default_host_reader_wraps"],
                   receipt["default_complete_resource_bytes_checked"]),flush=True)
        if args.stress:
            receipt["healthy_original_host_ring_wraps_verified"]=receipt["real_host_ring_wraps"]
            print("IPC1_S2_REAL_ORIGINAL_CLIENT32_HOST64_DATA_RING_WRAP_PASS "
                  "source_exact_original_transport=1 physical_native_two_pid=1 "
                  "original_real_host_reader_cursor_wraps=%d "
                  "large_vb_uploads=12 bytes_verified=3145846 "
                  "inherited_no_reader_fail_open_risk_remains=1 game=0 fps=0 player_ready=0" %
                  receipt["real_host_ring_wraps"],flush=True)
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
        (DELAYED_RECEIPT if args.delayed_recovery else DEFAULT_RECEIPT if args.default_ring else STRESS_RECEIPT if args.stress else TRACE_RECEIPT if trace_mode else RECEIPT).write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",
                           encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

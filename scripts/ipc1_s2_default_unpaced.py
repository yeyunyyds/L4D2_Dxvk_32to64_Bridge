# SPDX-License-Identifier: MIT
"""Native NVIDIA-original 96MiB UNPACED D3D9 transport gate.

This trial deliberately omits per-upload Host Create HRESULT replies in the
actual original x86 Client32 D3D9 DLL. Only an original final Create reply
orders the genuine 27 x 8MiB uploads on the full x64 Host. Results are
classified fail-closed: PASS requires every Host byte, UID, two ring wraps
and final Client ACK. An external watchdog kill is a bounded failure only,
NOT proof of original 300x1000ms retries exhausting or permanent deadlock.
"""
from pathlib import Path
import argparse
import ctypes
from ctypes import wintypes
import time
import hashlib
import json
import re
import shutil
import subprocess
import sys
import uuid

import ipc1_s2_real_handshake as handshake
from ipc1_s2_real_d3d9_resource import (
    ROOT, WORK, CLIENT, HOST, CONFIG, PROBE, DEVICE_HOST_MARKER,
    sha, assert_original_default_profile, verify_default_ring
)

OBSERVER=WORK/"ipc1_s2_INSTRUMENTED_NOT_PLAYER_READY_host64.exe"
STALLED_HOST=WORK/"ipc1_s2_INSTRUMENTED_STALLED_NOT_PLAYER_READY_host64.exe"
DELAYED_RECEIPT=WORK/"real-original-default-96MiB-unpaced-delayed-receipt.json"
DIAGNOSTIC_RECEIPT=WORK/"real-original-default-96MiB-unpaced-delayed-client-credit-receipt.json"
RECEIPT=WORK/"real-original-default-96MiB-unpaced-receipt.json"
START="IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_BEGIN"
END="IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_END"
PREFIX="IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK index="
FAIL_OPEN="Max retries reached waiting on the server to process enough data to prevent a overwrite!"

def verify_client_stdout(out):
    if out.count(START)!=1 or out.count(END)!=1:
        raise ValueError("unpaced Client Start/End not both physically observed")
    order=[int(i) for i in re.findall(
        r"IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK index=(\d+)",out)]
    if order!=list(range(27)):
        raise ValueError("not 27 consecutive original Client Unlock completions: "+str(order))
    if out.find(START)>=out.find(PREFIX) or out.find(PREFIX)>=out.find(END):
        raise ValueError("unpaced x86 Client original upload lifecycle is disordered")
    if "IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS" not in out:
        raise ValueError("real original x86 Client teardown never completed")
    return order

def verify_observed_1500ms_Host_pause(host_log):
    begin="IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500"
    end="IPC1_S2_LAB_HOST_STALL_END ms=1500"
    if host_log.count(begin)!=1 or host_log.count(end)!=1 or host_log.index(begin)>=host_log.index(end):
        raise ValueError("real native x64 Host delayed-reader begin/end markers not both valid")
    return True

def selftest():
    out=(START+" rounds=27 bytes_each=8388608 no_internal_host_ack_fence=1\n"+
         "".join(PREFIX+str(i)+"\n" for i in range(27))+
         END+" rounds=27 only_final_host_create_reply=1\n"+
         "IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS no_game=1\n")
    assert len(verify_client_stdout(out))==27
    for bad in (
        out.replace(PREFIX+"0", "BAD index=0",1),
        out.replace(PREFIX+"0",PREFIX+"1",1),
        out.replace(PREFIX+"26","DONE_NOT_OBSERVED",1),
        out.replace(END,"NO_FINAL_HOST_RESPONSE"),
        out.replace("IPC1_S2_REAL_D3D9_CLIENT_RELEASE_PASS","NO_RELEASE"),
        out.replace(START,"NO_START"),
    ):
        try: verify_client_stdout(bad)
        except ValueError: continue
        raise AssertionError("original unpaced gate accepted false x86 completion")
    assert verify_observed_1500ms_Host_pause(
        "IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500\\n"
        "IPC1_S2_LAB_HOST_STALL_END ms=1500")
    for corrupted in (
      "IPC1_S2_LAB_HOST_STALL_BEGIN ms=1500",
      "IPC1_S2_LAB_HOST_STALL_END ms=1500",
      "IPC1_S2_LAB_HOST_STALL_END ms=1500\\nIPC1_S2_LAB_HOST_STALL_BEGIN ms=1500",
    ):
        try: verify_observed_1500ms_Host_pause(corrupted)
        except ValueError: continue
        raise AssertionError("unpaced delayed Host marker oracle accepted forgery")
    print("IPC1_S2_DEFAULT_UNPACED_ORACLE_NEGATIVE_TESTS_PASS",flush=True)

CREDIT_TRACE = re.compile(
    r"IPC1_S2_HOST_CREDIT phase=(PRE|POST) tick_ms=(\d+) uid=(\d+) command=(\d+) "
    r"header_end=(\d+) reader_pos=(\d+) server_pos=(-?\d+) "
    r"expected_pos=(-?\d+) reset_required=([01])"
)
CLIENT_CREDIT_TRACE = re.compile(
    r"IPC1_S2_CLIENT_CREDIT phase=([A-Z_]+) tick_ms=(\d+) uid=(\d+) command=(\d+) "
    r"writer_pos=(\d+) server_pos=(-?\d+) expected_pos=(-?\d+) reset_required=([01]) bridge_running=([01])"
)
PROCESS_START = re.compile(
    r"event=process-start [^\r\n]*?role=(client|host-x64) pid=(\d+) bits=(32|64)"
)

def read_log(path):
    try:
        return path.read_text(encoding="utf-8",errors="replace")
    except OSError:
        return ""

def last_credit(text):
    matches=list(CREDIT_TRACE.finditer(text))
    if not matches:
        return None
    return dict(zip(
        ("phase","tick_ms","uid","command","header_end","reader_pos",
         "server_pos","expected_pos","reset_required"),
        (matches[-1].group(1),)+tuple(map(int,matches[-1].groups()[1:]))
    ))

def last_client_credit(text):
    matches=list(CLIENT_CREDIT_TRACE.finditer(text))
    if not matches:
        return None
    return dict(zip(
        ("phase","tick_ms","uid","command","writer_pos","server_pos",
         "expected_pos","reset_required","bridge_running"),
        (matches[-1].group(1),)+tuple(map(int,matches[-1].groups()[1:]))
    ))

class NativeHostProcess:
    """Retain a read-only handle to the actual Host from this fresh session."""
    def __init__(self):
        self.kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        self.kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        self.kernel.OpenProcess.restype=wintypes.HANDLE
        self.kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        self.kernel.GetExitCodeProcess.restype=wintypes.BOOL
        self.kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        self.kernel.WaitForSingleObject.restype=wintypes.DWORD
        self.kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        self.kernel.CloseHandle.restype=wintypes.BOOL
        self.handle=None
        self.pid=None
    def discover(self,lab,client_pid):
        if self.handle:
            return
        for path in lab.rglob("session-info.txt"):
            rows=PROCESS_START.findall(read_log(path))
            if ("client",str(client_pid),"32") not in rows:
                continue
            candidates={int(pid) for role,pid,bits in rows if role=="host-x64" and bits=="64"}
            if len(candidates)!=1:
                continue
            self.pid=next(iter(candidates))
            self.handle=self.kernel.OpenProcess(0x100000|0x1000,False,self.pid)
            if self.handle:
                return
    def status(self,wait_ms=0):
        result={"pid":self.pid,"native_handle_acquired":bool(self.handle),
                "alive":None,"exit_code":None}
        if self.handle:
            wait=self.kernel.WaitForSingleObject(self.handle,wait_ms)
            if wait==0x102:
                result["alive"]=True
            elif wait==0:
                result["alive"]=False
                code=wintypes.DWORD()
                if self.kernel.GetExitCodeProcess(self.handle,ctypes.byref(code)):
                    result["exit_code"]=int(code.value)
        return result
    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle=None

def progress_sample(lab,proc,host,start,stdout_path):
    host.discover(lab,proc.pid)
    cl="\n".join(read_log(p) for p in lab.rglob("bridge-client.log"))
    hl="\n".join(read_log(p) for p in lab.rglob("bridge-host-x64.log"))
    out=read_log(stdout_path)
    completed=[int(i) for i in re.findall(r"IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK index=(\d+)",out)]
    began=[int(i) for i in re.findall(r"IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK_BEGIN index=(\d+)",out)]
    return {
        "elapsed_ms":round((time.monotonic()-start)*1000),
        "client_pid":proc.pid,"client_exit_code":proc.poll(),
        "host_process":host.status(),
        "client_last_unlock_begin":began[-1] if began else None,
        "client_last_unlock_completed":completed[-1] if completed else None,
        "host_resource_records":hl.count("IPC1_S2_HOST_RESOURCE_BYTES"),
        "host_last_credit":last_credit(hl),
        "client_last_credit":last_client_credit(cl),
        "original_overwrite_warning_count":cl.count("Data Queue overwrite condition triggered"),
        "original_retry_exhausted":FAIL_OPEN in cl,
        "original_credit_resolved_count":cl.count("DataQueue overwrite condition resolved"),
        "host_original_credit_resolved_count":hl.count("DataQueue overwrite condition resolved"),
        "host_pause_ended":"IPC1_S2_LAB_HOST_STALL_END ms=1500" in hl
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--timeout",type=int,default=105)
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--delayed-host",action="store_true",
                    help="run exactly one real test-only 1500ms Host reader pause during unpaced 96MiB uploads")
    ap.add_argument("--trace-client",type=Path,default=None,
                    help="separate diagnostic x86 Client DLL only, never baseline or player pair")
    args=ap.parse_args()
    if args.self_test:
        selftest()
        return 0
    if sys.platform!="win32":
        raise RuntimeError("Windows real native x86 DLL / x64 exe processes required")
    if not 30<=args.timeout<=(420 if args.delayed_host else 120):
        raise ValueError("bounded watchdog must be 30..120s healthy or 30..420s delayed")
    if args.trace_client and not args.delayed_host:
        raise ValueError("client outer diagnostic is reserved for delayed-reader reproduction")
    test_client=args.trace_client if args.trace_client else CLIENT
    test_host=STALLED_HOST if args.delayed_host else OBSERVER
    for path in (CLIENT,HOST,CONFIG,PROBE,test_host,test_client):
        if not path.is_file():
            raise FileNotFoundError(str(path))
    source=json.loads((ROOT/"work/ipc1-s2-source-receipt.json").read_text(encoding="utf-8"))
    pair=json.loads((WORK/"paired-binary-receipt.json").read_text(encoding="utf-8"))
    if source.get("source_commit")!="9aa74f8dfad2188efbd0f717c64d9f8fa909787e" or len(source.get("ipc_blobs",{}))!=7:
        raise RuntimeError("seven-file original pinned NVIDIA IPC provenance missing")
    if pair.get("original_ipc_blobs_verified")!=7:
        raise RuntimeError("original 7 source blobs not validated")
    if sha(CLIENT)!=pair["native_binaries"]["client32"]["sha256"] or sha(HOST)!=pair["native_binaries"]["host64"]["sha256"]:
        raise RuntimeError("original actual DLL and EXE differ from PE hash receipt")
    if sha(HOST)==sha(test_host):
        raise RuntimeError("not a separate test-only observed Host x64 binary")
    if args.trace_client and sha(test_client)==sha(CLIENT):
        raise RuntimeError("diagnostic Client must differ from pristine Client")
    assert_original_default_profile()
    prefix=("real-resource-unpaced-delayed-client-credit-" if args.trace_client else
            "real-resource-unpaced-delayed-" if args.delayed_host else "real-resource-unpaced-")
    lab=WORK/(prefix+str(uuid.uuid4()))
    lab.mkdir(parents=True,exist_ok=False)
    rt=lab/".l4d2bridge"
    rt.mkdir()
    exe=lab/"ipc1_s2_real_d3d9_resource.exe"
    dll=lab/"d3d9.dll"
    host=rt/"L4D2Bridge64.exe"
    shutil.copy2(PROBE,exe)
    shutil.copy2(test_client,dll)
    shutil.copy2(test_host,host)
    shutil.copy2(CONFIG,rt/"bridge.conf")
    with (rt/"bridge.conf").open("a",encoding="utf-8") as file:
        file.write("\n# Native source-default UNPACED pressure lab ONLY.\n")
        file.write("sendCreateFunctionServerResponses = True\n")
    receipt={
      "experiment":"original-ipc1-default-96MiB-unpaced-full-native",
      "original_transport_blobs_sha_locked":7,
      "source_default_channel_bytes":96*1024*1024,
      "deliberate_1500ms_original_Host_reader_pause":args.delayed_host,
      "source_default_command_timeout_ms":1000,
      "source_default_command_retries":300,
      "source_default_disable_timeouts":True,
      "source_default_use_shared_heap":False,
      "actual_pristine_x86_Client_DLL_sha256":sha(CLIENT),
      "actual_lab_x86_Client_DLL_sha256":sha(dll),
      "test_only_x86_Client_credit_observer":bool(args.trace_client),
      "actual_pristine_x64_Host_EXE_sha256":sha(HOST),
      "actual_lab_only_observed_Host_EXE_sha256":sha(host),
      "unpaced_x86_Client_Upload_rounds":27,
      "per_round_Host_Reply_Fence":False,
      "external_watchdog_seconds":args.timeout,
      "external_watchdog_killed":False,
      "observed_original_retry_exhaustion":False,
      "unpaced_full_NVIDIA_96MiB_pass":False,
      "player_ready":False,
      "game_pixels":False,
      "fps_claim_authorized":False,
      "unpaced_failure_class":"unclassified"
    }
    error=None
    proc=None
    host_process=NativeHostProcess()
    stdout_path=lab/"client-probe-stdout.log"
    stderr_path=lab/"client-probe-stderr.log"
    timeline_path=lab/"native-progress.log"
    try:
        start=time.monotonic()
        with stdout_path.open("wb") as out_file, stderr_path.open("wb") as err_file, timeline_path.open("w",encoding="utf-8") as timeline:
            proc=subprocess.Popen([str(exe),str(dll),"--default-unpaced"],
                                  cwd=lab,stdout=out_file,stderr=err_file)
            next_sample=0.0
            while proc.poll() is None:
                elapsed=time.monotonic()-start
                if elapsed>=next_sample or elapsed>=args.timeout:
                    sample=progress_sample(lab,proc,host_process,start,stdout_path)
                    timeline.write(json.dumps(sample,sort_keys=True)+"\n")
                    timeline.flush()
                    receipt["last_live_progress"]=sample
                    next_sample=elapsed+5.0
                if elapsed>=args.timeout:
                    receipt["external_watchdog_killed"]=True
                    receipt["watchdog_pre_kill_process_state"]=sample
                    subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                                   capture_output=True,timeout=10,check=False)
                    proc.wait(timeout=5)
                    receipt["unpaced_failure_class"]="BOUNDED_LIVENESS_WATCHDOG"
                    break
                time.sleep(0.20)
            host_process.discover(lab,proc.pid)
            receipt["client32_exit_code"]=proc.returncode
            receipt["actual_host64_process_at_end"]=host_process.status(wait_ms=3000)
            sample=progress_sample(lab,proc,host_process,start,stdout_path)
            timeline.write(json.dumps(sample,sort_keys=True)+"\n")
            timeline.flush()
            receipt["final_native_progress"]=sample
        out=read_log(stdout_path)
        err=read_log(stderr_path)
        receipt["raw_client_stdout_file_sha256"]=sha(stdout_path)
        receipt["raw_client_stderr_file_sha256"]=sha(stderr_path)
        receipt["raw_native_progress_file_sha256"]=sha(timeline_path)
        print("IPC1_S2_DEFAULT_UNPACED_PHYSICAL_PROGRESS "+json.dumps(receipt["final_native_progress"],sort_keys=True),flush=True)
        receipt["client_completed_upload_indexes"]=[
          int(i) for i in re.findall(r"IPC1_S2_REAL_D3D9_DEFAULT_UNPACED_UNLOCK index=(\d+)",out)]
        receipt["client_stdout_sha256"]=hashlib.sha256(out.encode()).hexdigest()
        receipt["client_stderr_tail"]=err[-700:]
        try:
            guid,c,h=handshake.find_fresh_log_pair(lab)
            cl=c.read_text(encoding="utf-8",errors="replace")
            hl=h.read_text(encoding="utf-8",errors="replace")
            receipt["session_guid_sha256"]=hashlib.sha256(guid.encode("ascii")).hexdigest()
            receipt["actual_x86_Client_log_sha256"]=sha(c)
            receipt["actual_x64_Host_log_sha256"]=sha(h)
            receipt["observed_original_retry_exhaustion"]=FAIL_OPEN in cl
            receipt["host_log_consumer_events"]=hl.count("IPC1_S2_HOST_RESOURCE_BYTES")
            if args.delayed_host:
                verify_observed_1500ms_Host_pause(hl)
                receipt["actual_host_1500ms_reader_delay_and_resume_proven"]=True
            if DEVICE_HOST_MARKER not in hl:
                raise ValueError("original Host D3D9 Device never actually created")
            receipt["last_original_host_credit"]=last_credit(hl)
            receipt["last_original_client_credit"]=last_client_credit(cl)
            if receipt["external_watchdog_killed"]:
                if receipt["observed_original_retry_exhaustion"]:
                    receipt["unpaced_failure_class"]="ORIGINAL_READER_CREDIT_EXHAUSTED_THEN_WATCHDOG"
                raise ValueError("bounded original unpaced Client lacked completion before watchdog; inspect native credit/UID progress, no permanent deadlock claimed")
            if proc.returncode!=0:
                receipt["unpaced_failure_class"]="NATIVE_CLIENT_API_OR_PROCESS_FAILURE"
                raise ValueError("real x86 Client failed in unpaced default scenario exit="+str(proc.returncode))
            verify_client_stdout(out)
            if receipt["observed_original_retry_exhaustion"]:
                receipt["unpaced_failure_class"]="ORIGINAL_READER_CREDIT_EXHAUSTED"
                raise ValueError("native original Client continued after reader credit retry exhausted")
            independent=verify_default_ring(hl)
            receipt.update(independent)
            receipt["unpaced_full_NVIDIA_96MiB_pass"]=True
            receipt["unpaced_failure_class"]="NONE"
            if args.delayed_host:
                print("IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_UNPACED_LATE_HOST_PASS "
                      "original_default_channel=1 unpaced_client_uploads=27 "
                      "real_Host_stall_1500ms_and_resume=1 "
                      "real_client32_exit0=1 final_original_Host_ACK=1 "
                      "host_reader_wraps=%d bytes_exact=%d "
                      "original_Host_UID_monotonic=1 game=0 player_ready=0" %
                      (independent["real_default_host_reader_wraps"],
                       independent["default_complete_resource_bytes_checked"]),flush=True)
            print("IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_UNPACED_NATIVE_PASS "
                  "real_client32=1 real_host64=1 same_guid=1 "
                  "unpaced_uploads=27 only_final_original_Host_ACK=1 "
                  "host_real_reader_wraps=%d bytes_exact=%d Host_UID_monotonic=1 "
                  "reader_retry_exhausted=0 no_player_game=1 fps_claim=0"%
                  (independent["real_default_host_reader_wraps"],
                   independent["default_complete_resource_bytes_checked"]),flush=True)
        except ValueError:
            if receipt["unpaced_failure_class"]=="unclassified":
                receipt["unpaced_failure_class"]="MISSING_OR_MISMATCHED_PHYSICAL_NATIVE_EVIDENCE"
            raise
    except (ValueError,OSError,subprocess.TimeoutExpired,KeyError) as exc:
        error=type(exc).__name__+": "+str(exc)[:950]
        receipt["failure_detail"]=error
        print("IPC1_S2_REAL_ORIGINAL_DEFAULT_96MIB_UNPACED_NOT_PROVEN "+
              receipt["unpaced_failure_class"]+" "+error,flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            subprocess.run(["taskkill","/F","/T","/PID",str(proc.pid)],
                           capture_output=True,timeout=10,check=False)
        host_process.close()
        (DIAGNOSTIC_RECEIPT if args.trace_client else DELAYED_RECEIPT if args.delayed_host else RECEIPT).write_text(
            json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return int(error is not None)

if __name__=="__main__":
    sys.exit(main())

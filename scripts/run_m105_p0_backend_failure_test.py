#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Two REAL x86 Client32/x64 Host64 original C53 processes.
Host uses real official DXVK261 Reset with invalid SwapEffect=0 (non-null parameters), never a forged HRESULT.
This is a native research-negative, not an actual game reset or display test.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid
from prepare_m105_p0_backend_failure_fixture import OUT,SCHEMA

CLIENT="M105_P0_REAL_BACKEND_RESET_FAILURE_CLIENT32_PASS"
HOST="M105_P0_REAL_BACKEND_RESET_FAILURE_HOST64_PASS"
CLEAN="M105_P0_BACKEND_FAILED_HOST64_COM_CLEANUP_PASS"
EXIT="M105_P0_BACKEND_FAILED_HOST64_FINAL_EXIT_PASS"
FORBIDDEN=(
 "M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
 "M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS",
 "M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS",
 "M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS",
 "writer_reopened=1",
 "backend_reset_real=1",
 "native_after_reset_uid=1",
 "actual_dxvk_reset=1",
 "test_only_ack=1",
 "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",
)

def one_pair(hostexe,clientexe,first):
    unique=str(uuid.uuid4())
    args=[unique]+(["first"] if first else [])
    processes=[]
    texts=[]
    try:
        for exe in (hostexe,clientexe):
            processes.append(subprocess.Popen([str(exe),*args],
                 stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for process in processes:
            texts.append(process.communicate(timeout=75)[0])
        host,client=texts
        for label,p,t in zip(("Host64","Client32"),processes,texts):
            print("M105_P0_RESET_FAIL_NATIVE_PROCESS role="+label+
                  " exit="+str(p.returncode),flush=True)
            print(t,flush=True)
            if p.returncode!=0:
                raise RuntimeError(label+" failed native exit "+str(p.returncode))
        for label,s,required in (
          ("Host64",host,(HOST,CLEAN,EXIT,
             "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
             "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS")),
          ("Client32",client,(CLIENT,
             "M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",
             "M105_ORIGINAL_RESET_POSTACK_SOURCE_SEALED_CLIENT32_PASS"))):
            for marker in required:
                if s.count(marker)!=1:
                    raise RuntimeError(label+" missing or duplicate: "+marker)
        for bad in FORBIDDEN:
            if bad in (host+client):
                raise RuntimeError("forbidden old success evidence "+bad)
        if ("backend_reset_real=0" not in host or
            "native_after_reset_uid=0" not in host or
            "actual_dxvk261_failed_reset=1" not in host or
            "no_resumed_native_expected=1" not in host or
            "real_backend_failure=1 writer_reopened=0" not in client or
            "receipt_disarm_called=0 postreset_command_published=0" not in client or
            "original_uid_begin="+str(0 if first else 1) not in client):
            raise RuntimeError("true backend failure/writer poisoning not proven")
        return {"mode":"first_uid0" if first else "native_prestart_first_uid1",
                "source_client32":True,"source_host64":True,
                "original_hostowner_s3_retired":True,
                "actual_backend_reset_failed":True,
                "client_writer_remained_sealed":True,
                "os_process_exit0":True}
    finally:
        for p in processes:
            if p.poll() is None:p.kill()
            p.wait(timeout=10)

def main():
    m=json.loads((OUT/"m105-original-production-fixture.json").read_text("utf-8"))
    if m.get("schema")!=SCHEMA:
        raise RuntimeError("wrong source-staged original reset failure fixture")
    if not m.get("failed_backend_must_never_reopen_source") or m.get("player_package"):
        raise RuntimeError("false native isolation or source poison contract")
    fixture=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(fixture.read_bytes()).hexdigest()!=m["native_fixture_sha256"]:
        raise RuntimeError("native compiled test source differs from staged manifest")
    dll=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    if not dll.is_file() or not host.is_file() or not client.is_file():
        raise RuntimeError("real official261 and paired x86/x64 binaries required")
    modes=[one_pair(host,client,first) for first in (False,True)]
    result={"schema":"ldb.m105.p0.real-backend-failed-source-stayed-sealed.v1",
            "tested_modes":modes,
            "actual_two_pid_original_bridge":True,
            "dxvk261_real_backend_failure":True,
            "original_client_no_reopen":True,
            "stable_v138_untouched":True,
            "game_session":False,
            "displayed_pixels":False,
            "native_fixture_sha256":m["native_fixture_sha256"]}
    out=OUT/"m105-p0-original-backend-failed-result.json"
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_TWO_PROCESS_BACKEND_RESET_FAILURE_NO_WRITER_REOPEN_PASS"
       " two_original_fifo_orders=1 actual_backend_error=1"
       " no_legacy_replay=1 game=0",flush=True)

if __name__=="__main__":
    main()

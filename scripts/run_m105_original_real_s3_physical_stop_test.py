#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual x86 C53 -> original FIFO -> x64 Host real official261 S3/Reset.

The original HostOwner / game CreateDevice handshake is NOT installed here,
even though Source FIFO STOP, COM registry retire and backend Reset are real.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid
from run_m105_original_pscs_process_fixture import OUT

def physical_pair_with_exit_diagnostics(paths,first):
    # Identical actual source-pinned Client32/Host64 binaries and original
    # GUID-named physical queues as the established C53 native fixture.
    guid=str(uuid.uuid4())
    args=[guid]+(["first"] if first else [])
    tasks=[]
    streams=[]
    try:
        for exe in paths:
            tasks.append(subprocess.Popen([str(exe),*args],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True))
        for task in tasks:
            streams.append(task.communicate(timeout=70)[0])
        for role,proc,out in zip(("Host64","Client32"),tasks,streams):
            print("M105_REAL_PHYSICAL_PROCESS_STATUS"
                  " role="+role+" exit_decimal="+str(proc.returncode)
                  +" exit_hex="+hex(proc.returncode & 0xffffffff),
                  flush=True)
            print(out,flush=True)
        if any(task.returncode!=0 for task in tasks):
            raise RuntimeError("real original Host64/Client32 process failure "
                               "before successful physical STOP+S3 positive result")
        index=0 if first else 1
        expected=f"first_queue={1 if first else 0}"
        if (f"original_uid_begin={index}" not in streams[1] or
            "M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS" not in streams[1] or
            "M105_ACTUAL_HOST64_ORIGINAL_QUEUE_M101_UID_PROOF_PASS" not in streams[0] or
            expected not in streams[0] or expected not in streams[1]):
            raise RuntimeError("original FIFO UID/order baseline no longer true")
        for marker in ("M105_C53_REAL_HOST_OFFICIAL261_S3_VB_REGISTER_BEFORE_STOP_PASS",
                       "M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS",
                       "M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"):
            if streams[0].count(marker)!=1:
                raise RuntimeError("Host original actual S3/DXVK result absent "+marker)
        if streams[1].count("M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS")!=1:
            raise RuntimeError("Client original Writer post ACK evidence absent")
        return {"mode":"first_seq0" if first else "native_barrier_then_m100",
                "original_first_uid":index,"original_first_block_sequence":index,
                "original_fifo":True,"actual_dxvk261_native_s3_com":True,
                "actual_backend_reset":True,"original_hostowner_installed":False}
    finally:
        for task in tasks:
            if task.poll() is None:task.kill()
            task.wait(timeout=10)

def main():
    manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text())
    if manifest.get("schema")!="ldb.ipc3.m105.physical-client-host-real-dxvk261-s3-reset-test.v1":
        raise RuntimeError("wrong test artifact / untrusted source manifest")
    for f in ("real_original_client32_to_host64_fifo",
              "real_original_source_stop_and_pool",
              "official_dxvk261_host_com_required",
              "native_S3_verified_registry_live_com_required",
              "native_S3_strict_epoch_revoke_required",
              "official_dxvk261_backend_device_reset_required"):
        if manifest.get(f) is not True:raise RuntimeError("missing physical condition: "+f)
    for f in ("original_hostowner_session_installed",
              "game_session_reset_positive_enabled","gameplay_tested","real_game_pixels"):
        if manifest.get(f) is not False:raise RuntimeError("unsupported positive claim "+f)
    originalFixture=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(originalFixture.read_bytes()).hexdigest()!=manifest["native_fixture_sha256"]:
        raise RuntimeError("extracted REAL S3 fixture source drift")
    dll=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    if not dll.is_file():
        raise RuntimeError("missing exact matched official261 x64 DLL artifact")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    if not host.is_file() or not client.is_file():
        raise RuntimeError("actual x86/x64 C53 process roles absent")
    rows=[physical_pair_with_exit_diagnostics([host,client],first) for first in (False,True)]
    result={
        "schema":"ldb.ipc3.m105.same-process-real-s3-physical-stop-dxvk261.v1",
        "client_role":"x86","host_role":"x64","real_original_fifo":True,
        "physical_stop_double_frontier":True,
        "real_official_dxvk261_s3_com_required":True,
        "real_official_dxvk261_backend_reset_required":True,
        "game_hostowner_session_installed":False,
        "gameplay_tested":False,"pixels_updated_proven":False,
        "tested_modes":rows,
        "client_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),
        "host_sha256":hashlib.sha256(host.read_bytes()).hexdigest(),
        "official261_sha256":hashlib.sha256(dll.read_bytes()).hexdigest(),
    }
    (OUT/"m105-real-s3-physical-stop-result.json").write_text(
        json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("M105_C53_REAL_PHYSICAL_STOP_AND_OFFICIAL261_S3_BACKEND_TWO_MODES_PASS"
          " original_client32=1 original_host64=1 live_s3_com=1"
          " true_dxvk261_backend_reset=1 hostowner_installed=0"
          " original_game=0 pixels=0",flush=True)

if __name__=="__main__":
    main()

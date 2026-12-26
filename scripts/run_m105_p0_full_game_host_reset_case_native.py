#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-exact full original Host 0xfffc switch text executed in physical native x86/x64 pair, NOT the game program."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import uuid
from run_m105_original_real_s3_physical_stop_test import OUT
import prepare_m105_p0_full_game_host_reset_case_native as fullcase

def physical_full_owner_pair(paths,first):
    """Use genuine original C53 x86/x64 processes; NO predecessor marker checks."""
    guid=str(uuid.uuid4())
    args=[guid]+(["first"] if first else [])
    children=[]
    outputs=[]
    try:
        for executable in paths:
            children.append(subprocess.Popen(
                [str(executable),*args],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
        for child in children:
            outputs.append(child.communicate(timeout=70)[0])
        for role,child,output in zip(("Host64","Client32"),children,outputs):
            print("M105_REAL_PHYSICAL_PROCESS_STATUS"
                  " role="+role+" exit_decimal="+str(child.returncode)
                  +" exit_hex="+hex(child.returncode&0xffffffff),flush=True)
            print(output,flush=True)
        if len(children)!=2 or any(p.returncode!=0 for p in children):
            raise RuntimeError("full installed HostOwner real x86/x64 process failure")
        host,client=outputs
        index=0 if first else 1
        expected=f"first_queue={1 if first else 0}"
        if (f"original_uid_begin={index}" not in client or
            expected not in host or expected not in client or
            "M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS" not in client or
            "M105_ACTUAL_HOST64_ORIGINAL_QUEUE_M101_UID_PROOF_PASS" not in host):
            raise RuntimeError("genuine original FIFO first-UID and queue ordering absent")
        host_required=(
            "M105_C53_REAL_HOST_OFFICIAL261_S3_VB_REGISTER_BEFORE_STOP_PASS",
            "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
            "M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS",
            "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
            "M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS",
            "M105_FULL_HOSTOWNER_INDEPENDENT_S3_AFTER_PHYSICAL_STOP_PASS",
            "M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
            "M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_HOST64_ACCEPT_PASS",
            "M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS",
            "M105_REAL_HOST_STAGE_9_AFTER_MODULE_UNLOAD",
        )
        client_required=(
            "M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",
            "M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS",
            "M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_CLIENT32_ACCEPT_PASS",
            "M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS",
            "M105_ORIGINAL_RESET_POSTACK_SOURCE_SEALED_CLIENT32_PASS",
        )
        for role,stream,markers in (("Host64",host,host_required),
                                    ("Client32",client,client_required)):
            for marker in markers:
                if stream.count(marker)!=1:
                    raise RuntimeError("full original "+role+" proof not exactly once: "+marker)
        forbidden=(
            "M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS",
            "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",
            "M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS",
            "test_only_ack=1",
        )
        if any(marker in (host+client) for marker in forbidden):
            raise RuntimeError("predecessor's synthetic or refused owner wrongly claimed")
        if ("owner_ack_verified=1" not in host or
            "hostowner_session=1 game_pixels=0" not in host or
            "hostowner_session=1 game_reset=0" not in client or
            "writer_reopened=1" not in client or
            "real_0xfffd=1" not in host or
            "real_72byte_uid_ack=1" not in host or
            "backend_reset_real=1" not in host):
            raise RuntimeError("physical HostOwner native stage evidence inconsistent")
        return {"mode":"first_seq0" if first else "native_barrier_then_m100",
                "original_first_uid":index,
                "original_first_block_sequence":index,
                "original_fifo":True,
                "actual_full_hostowner_session_0xfffd":True,
                "actual_hostowner_s3_vb_live":True,
                "actual_hostowner_revocation_0xfffc":True,
                "actual_dxvk261_backend_reset":True,
                "host64_and_client32_exit0":True,
                "real_game":False}
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)

def main():
    manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text("utf-8"))
    if manifest.get("schema")!=fullcase.SCHEMA:
        raise RuntimeError("wrong original native C53 fixture")
    checks={
        "full_original_hostowner_installed":True,
        "original_hostowner_session_installed":True,
        "original_0xfffd_uid80_handshake":True,
        "real_full_hostowner_S3_VB_lifecycle_64byte_receipt":True,
        "real_original_physical_STOP_and_Pool":True,
        "real_original_0xfffc_uid72_hostowner_detach":True,
        "real_original_backend_dxvk261_Reset":True,
        "real_game_reset":False,
        "full_case_unchanged_except_separate_adapter":True,
        "actual_original_host_full_case_executed_in_real_native_host64":True,
        "native_lab_canary_oneway_host_gate":True,
        "actual_production_server_main_program_executed":False,
        "gameplay_reset_enabled":False,
        "player_binary_built":False,
        "game_pixels_changed_proven":False,
        "game_session_reset_positive_enabled":False,
        "real_game_pixels":False,
        "gameplay_tested":False
    }
    for k,v in checks.items():
        if manifest.get(k) is not v:
            raise RuntimeError("Missing actual HostOwner or unsafe game claim "+k)
    header=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(header.read_bytes()).hexdigest()!=manifest["native_fixture_sha256"]:
        raise RuntimeError("native x86/x64 original FIFO HostOwner source changed")
    dll=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    if not dll.is_file():
        raise RuntimeError("matched official261 native DLL artifact absent")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    if not host.is_file() or not client.is_file():
        raise RuntimeError("both actual PE process roles required")
    results=[]
    for first in (False,True):
        sink=io.StringIO()
        try:
            with contextlib.redirect_stdout(sink):
                one=physical_full_owner_pair([host,client],first)
        finally:
            print(sink.getvalue(),flush=True)
        results.append(one)
        raw=sink.getvalue()
        required=(
            "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
            "M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS",
            "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
            "M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS",
            "M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
            "M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",
            "M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS",
            "M105_REAL_HOST_STAGE_9_AFTER_MODULE_UNLOAD",
        )
        for marker in required:
            if raw.count(marker)!=1:
                raise RuntimeError("Missing actual native HostOwner evidence "+marker)
        for mark in ("role=Host64 exit_decimal=0 exit_hex=0x0",
                     "role=Client32 exit_decimal=0 exit_hex=0x0"):
            if raw.count(mark)!=1:
                raise RuntimeError("full original role did not exit cleanly "+mark)
    report={
        "schema":"ldb.m105.physical-full-hostowner-two-os-process-modes.v1",
        "real_client32_original_bridge":True,
        "real_host64_original_bridge":True,
        "real_original_0xfffd_hostowner_uid80_accept":True,
        "real_hostowner_lifecycle_s3_com_uid64_receipt":True,
        "real_original_0xfffc_physical_stop_pool_uid72_revoke":True,
        "actual_official_dxvk261_backend_reset":True,
        "source_writer_reopened_only_after_backend_sok":True,
        "host_and_source_both_exit0":True,
        "tested_modes":results,
        "real_game_reset":False,"moving_pixels_proven":False,
        "positive_game_reset_gate_enabled":False,
        "official261_sha256":hashlib.sha256(dll.read_bytes()).hexdigest(),
        "host_sha256":hashlib.sha256(host.read_bytes()).hexdigest(),
        "client_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),
    }
    (OUT/"m105-full-hostowner-physical-result.json").write_text(
         json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("M105_P0_FULL_REAL_ORIGINAL_HOST64_FFFC_SWITCH_BODY_TWO_PID_PASS game_program=0 game_pixels=0")
    print("M105_FULL_HOSTOWNER_REAL_ORIGINAL_0XFFFD_TO_0XFFFC_TWO_MODES_PASS"
       " source_x86=1 host_x64=1 real_s3_com=1 true_dxvk261_reset=1"
       " hostowner_detach=1 physical_stop=1 UID72=1 UID80=1"
       " game_positive_reset=0 game_pixels=0",flush=True)

if __name__=="__main__":
    main()

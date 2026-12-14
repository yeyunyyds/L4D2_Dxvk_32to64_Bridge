#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original Client32/Host64 full HostOwner integrated test, not game test."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
from run_m105_original_real_s3_physical_stop_test import (
   OUT,physical_pair_with_exit_diagnostics)

def main():
    manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text("utf-8"))
    if manifest.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1":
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
                one=physical_pair_with_exit_diagnostics([host,client],first)
        finally:
            print(sink.getvalue(),flush=True)
        results.append(one)
        raw=sink.getvalue()
        required=(
            "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
            "M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS",
            "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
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
    print("M105_FULL_HOSTOWNER_REAL_ORIGINAL_0XFFFD_TO_0XFFFC_TWO_MODES_PASS"
       " source_x86=1 host_x64=1 real_s3_com=1 true_dxvk261_reset=1"
       " hostowner_detach=1 physical_stop=1 UID72=1 UID80=1"
       " game_positive_reset=0 game_pixels=0",flush=True)

if __name__=="__main__":
    main()

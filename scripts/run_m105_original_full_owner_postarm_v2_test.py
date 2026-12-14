#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""ONE true post-arm source M100 record through full actual HostOwner LoanFence."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
from run_m105_original_physical_full_hostowner_test import (
    OUT,physical_full_owner_pair)

def main():
    m=json.loads((OUT/"m105-original-production-fixture.json").read_text("utf-8"))
    if m.get("schema")!="ldb.ipc3.m105.full-owner-postarm-v2-original-loan.v1":
        raise RuntimeError("source-pinned full-owner postarm FIFO experiment absent")
    mandatory=(
        "full_original_hostowner_installed",
        "original_hostowner_session_installed",
        "original_0xfffd_uid80_handshake",
        "real_full_hostowner_S3_VB_lifecycle_64byte_receipt",
        "real_original_physical_STOP_and_Pool",
        "real_original_0xfffc_uid72_hostowner_detach",
        "real_original_backend_dxvk261_Reset",
        "real_postarm_owner_m100_vs_float",
        "real_hostowner_loan_fence_ticket_and_actual_pool_credit",
        "source_writer_no_legacy_replay",
    )
    for name in mandatory:
        if m.get(name) is not True:raise RuntimeError("post-arm proof manifest missing "+name)
    for name in ("real_game_reset","game_session_reset_positive_enabled",
                 "gameplay_tested","real_game_pixels"):
        if m.get(name) is not False:raise RuntimeError("unsafe gameplay claim "+name)
    source=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(source.read_bytes()).hexdigest()!=m["native_fixture_sha256"]:
        raise RuntimeError("source-pinned full-owner postarm x86/x64 fixture SHA drift")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    official=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    if not host.is_file() or not client.is_file() or not official.is_file():
        raise RuntimeError("real client32 host64 official261 module missing")
    runs=[]
    for first in (False,True):
        log=io.StringIO()
        try:
            with contextlib.redirect_stdout(log):
                result=physical_full_owner_pair([host,client],first)
        finally:
            print(log.getvalue(),flush=True)
        data=log.getvalue()
        for marker in (
            "M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS",
            "M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS",
            "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
            "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
        ):
            if data.count(marker)!=1:
                raise RuntimeError("actual native owner/V2/loan marker absent "+marker)
        runs.append(result)
    report={
       "schema":"ldb.m105.full-hostowner-postarm-native-v2-two-modes.v1",
       "actual_x86_client32":True,
       "actual_x64_host64":True,
       "real_0xfffd_uid80_hostowner_accepted":True,
       "postarm_real_m100_public_vs_float":True,
       "real_owner_loan_fence_ticket_consumed":True,
       "original_uploadpool_credit_returned":True,
       "full_original_s3_com_and_0xfffc_reset":True,
       "official261_actual_d3d9_reset":True,
       "gameplay_tested":False,
       "game_positive_reset_gate":False,
       "real_game_pixels":False,
       "test_modes":runs,
       "official261_sha256":hashlib.sha256(official.read_bytes()).hexdigest(),
       "host64_sha256":hashlib.sha256(host.read_bytes()).hexdigest(),
       "client32_sha256":hashlib.sha256(client.read_bytes()).hexdigest()
    }
    (OUT/"m105-postarm-owner-v2-loanfence-result.json").write_text(
        json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_TWO_MODES_PASS"
          " client32_to_host64_original_fifo=1"
          " owner_loan_fence_credit=1 true_official261_v2=1"
          " full_hostowner_s3=1 true_backend_reset=1"
          " game_pixels=0 game_reset=0",flush=True)

if __name__=="__main__":
    main()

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
from run_m105_original_pscs_process_fixture import pair, OUT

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
    rows=[pair([host,client],first,False) for first in (False,True)]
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

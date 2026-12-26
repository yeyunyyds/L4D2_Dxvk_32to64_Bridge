#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed original C53 generic Present controls + real DXVK Backbuffer readbacks."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
from run_m105_original_physical_full_hostowner_test import (
    OUT,physical_full_owner_pair)

def main():
    mf=OUT/"m105-original-production-fixture.json"
    m=json.loads(mf.read_text("utf-8"))
    if m.get("schema")!="ldb.ipc3.m105.full-owner-postarm-two-generic-present-backbuffer.v1":
        raise RuntimeError("generic C53 two-frame HostOwner fixture was not staged")
    truth=(
       "full_original_hostowner_installed",
       "original_hostowner_session_installed",
       "original_0xfffd_uid80_handshake",
       "real_full_hostowner_S3_VB_lifecycle_64byte_receipt",
       "real_original_physical_STOP_and_Pool",
       "real_original_0xfffc_uid72_hostowner_detach",
       "real_original_backend_dxvk261_Reset",
       "real_postarm_owner_m100_vs_float",
       "real_hostowner_loan_fence_ticket_and_actual_pool_credit",
       "test_only_gpu_backbuffer_two_distinct_readbacks_required",
    )
    falsehoods=(
       "production_game_present_dispatch_exercised",
       "actual_windows_compositor_displayed_pixels_observed",
       "in_game_main_menu_motion_proven",
       "game_session_reset_positive_enabled",
       "real_game_reset","real_game_pixels","gameplay_tested",
    )
    for field in truth:
        if m.get(field) is not True:
            raise RuntimeError("required original HostOwner/P0 native proof field absent "+field)
    for field in falsehoods:
        if m.get(field) is not False:
            raise RuntimeError("cannot claim game/compositor proof "+field)
    if (m.get("test_only_original_generic_present_commands")!=2 or
        m.get("test_only_host_dxvk261_backend_present_calls")!=2):
        raise RuntimeError("two original generic Present commands not pinned")
    src=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(src.read_bytes()).hexdigest()!=m["native_fixture_sha256"]:
        raise RuntimeError("pinned native original C53 source changed")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    official=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    if not host.is_file() or not client.is_file() or not official.is_file():
        raise RuntimeError("real x86/x64 processes and official261 matched DLL needed")
    samples=[]
    for first in (False,True):
        output=io.StringIO()
        try:
            with contextlib.redirect_stdout(output):
                result=physical_full_owner_pair([host,client],first)
        finally:
            print(output.getvalue(),flush=True)
        data=output.getvalue()
        required=(
            "M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS",
            "M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS",
            "M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS",
            "M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS",
            "M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS",
            "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
            "M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
        )
        for token in required:
            if data.count(token)!=1:
                raise RuntimeError("Original generic FIFO actual Present proof missing "+token)
        if ("real_backend_present_sok=2 real_gpu_backbuffer_readback_changed=1" not in data or
            "main_menu_pixels_observed=0 windows_compositor_observed=0" not in data or
            "hostowner_session=1 game_reset=0" not in data or
            "hostowner_session=1 game_pixels=0" not in data):
            raise RuntimeError("incorrect implicit Backbuffer vs window compositor provenance")
        samples.append(result)
    result={
      "schema":"ldb.m105.p0.two-original-generic-present-backbuffer-readback.v1",
      "real_32bit_client":True,"real_64bit_host":True,
      "same_original_c53_fifo":True,
      "original_generic_present_uid_sequence_after_real_owner_v2":True,
      "real_hostowner_still_installed_during_both_backend_presents":True,
      "two_actual_dxvk261_backend_device_presents_sok":True,
      "two_distinct_official261_implicit_swapchain_backbuffer_readbacks":True,
      "physical_stop_and_owner_reset_after_presents":True,
      "production_game_present_dispatch_exercised":False,
      "in_game_main_menu_motion_proven":False,
      "windows_compositor_frame_change_proven":False,
      "positive_game_reset":False,
      "gameplay_tested":False,
      "tested_modes":samples,
      "official261_sha256":hashlib.sha256(official.read_bytes()).hexdigest(),
      "host64_sha256":hashlib.sha256(host.read_bytes()).hexdigest(),
      "client32_sha256":hashlib.sha256(client.read_bytes()).hexdigest()
    }
    (OUT/"m105-p0-postarm-two-generic-present-result.json").write_text(
        json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("M105_P0_TWO_GENERIC_PRESENT_GPU_BACKBUFFER_TWO_MODES_PASS"
      " real_x86_generic_present_uid=2 original_fifo=1"
      " real_dxvk261_backend_present_sok=2"
      " actual_gpu_present_backbuffer_changed=1 physical_screen_proof=0"
      " original_hostowner_v2=1 reset_gate_game=0",flush=True)

if __name__=="__main__":
    main()

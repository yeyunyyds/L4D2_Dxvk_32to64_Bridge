#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Two original LinkSwapchain→SwapChain9 Presents on TRUE C53 x86→x64 FIFO.

TWO separately linked native OS processes in each of two original FIFO
order modes; never infer game's actual Present dispatch or compositor.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
from run_m105_original_physical_full_hostowner_test import (
    OUT,physical_full_owner_pair)

def main():
    manifest=OUT/"m105-original-production-fixture.json"
    data=json.loads(manifest.read_text("utf-8"))
    if data.get("schema")!="ldb.ipc3.m105.original-link-swapchain-two-present.v1":
        raise RuntimeError("source-locked real SwapChain test fixture unavailable")
    required=(
       "full_original_hostowner_installed",
       "original_hostowner_session_installed",
       "original_0xfffd_uid80_handshake",
       "real_full_hostowner_S3_VB_lifecycle_64byte_receipt",
       "real_original_physical_STOP_and_Pool",
       "real_original_0xfffc_uid72_hostowner_detach",
       "real_original_backend_dxvk261_Reset",
       "real_postarm_owner_m100_vs_float",
       "real_hostowner_loan_fence_ticket_and_actual_pool_credit",
       "real_original_link_swapchain_uid",
       "two_original_swapchain_present_uid",
       "real_com_same_owner_swapchain_mapped_for_x86_handle",
    )
    for field in required:
        if data.get(field) is not True:
            raise RuntimeError("missing verified original Source/Host chain "+field)
    for field in ("original_device9_present_test_reused",
       "actual_game_host_swapchain_switch_executed",
       "windows_compositor_game_pixels_proven",
       "real_game_reset","game_session_reset_positive_enabled",
       "gameplay_tested","real_game_pixels"):
        if data.get(field) is not False:
            raise RuntimeError("incorrect in-game or surrogate Present proof "+field)
    if data.get("test_only_original_generic_present_commands")!=2:
        raise RuntimeError("exactly two original C53 SwapChain Present required")
    source=OUT/"m105_original_reply_reset_fenced_x86_x64_queue.h"
    if hashlib.sha256(source.read_bytes()).hexdigest()!=data["native_fixture_sha256"]:
        raise RuntimeError("original x86/x64 source-pinned fixture hash mismatch")
    host=OUT/"transport-host64.exe"
    client=OUT/"transport-client32.exe"
    official=Path(os.environ.get("LDB_M105_TEST_OFFICIAL261_DLL",""))
    if not all(x.is_file() for x in (host,client,official)):
        raise RuntimeError("actual PE32, PE32+ and official261 module required")
    cases=[]
    for first in (False,True):
        stdout=io.StringIO()
        try:
            with contextlib.redirect_stdout(stdout):
                result=physical_full_owner_pair([host,client],first)
        finally:
            print(stdout.getvalue(),flush=True)
        logs=stdout.getvalue()
        for token in (
          "M105_P0_TWO_SWAPCHAIN_PRESENT_CLIENT32_PASS",
          "M105_P0_TWO_REAL_SWAPCHAIN_PRESENT_HOST64_PASS",
          "M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",
          "M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS",
          "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
          "M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
          "M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS",
        ):
            if logs.count(token)!=1:
                raise RuntimeError("real C53 original SwapChain native proof missing "+token)
        if ("actual_dxvk261_swapchain_present_sok=2" not in logs or
            "distinct_presentable_gpu_backbuffer=1" not in logs or
            "true_client_link_swapchain=1" not in logs or
            "game_window_pixels=0 compositor_frames=0" not in logs or
            "hostowner_session=1 game_pixels=0" not in logs or
            "hostowner_session=1 game_reset=0" not in logs):
            raise RuntimeError("actual swapchain target or honest provenance missing")
        if ("M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS" in logs or
            "M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS" in logs):
            raise RuntimeError("inherited Device9 Present witness cannot pass")
        cases.append(result)
    report={
        "schema":"ldb.m105.p0.auth-original-x86-link-swapchain-two-present.v1",
        "actual_x86_client":True,
        "actual_x64_host":True,
        "original_link_swapchain_generic_uid_before_present":True,
        "two_original_swapchain_generic_present_uid":True,
        "actual_x64_implicit_swapchain_device_owner_matched":True,
        "actual_host_window_alive":True,
        "actual_swapchain_present_sok_twice":True,
        "two_distinct_presentable_gpu_backbuffer_reads":True,
        "real_postarm_m100_v2_and_loan_fence":True,
        "real_0xfffc_stop_s3_detach_backend_reset":True,
        "production_game_host_map_used":False,
        "production_game_present_dispatch_exercised":False,
        "windows_compositor_frames_proven":False,
        "gameplay_pixels_moving_proven":False,
        "positive_game_reset":False,
        "runs":cases,
        "official261_sha256":hashlib.sha256(official.read_bytes()).hexdigest(),
        "host64_sha256":hashlib.sha256(host.read_bytes()).hexdigest(),
        "client32_sha256":hashlib.sha256(client.read_bytes()).hexdigest(),
    }
    (OUT/"m105-p0-original-swapchain-two-present-result.json").write_text(
        json.dumps(report,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_P0_REAL_ORIGINAL_X86_LINK_SWAPCHAIN_TWO_PRESENT_TWO_MODES_PASS"
      " real_client32_fifo=1 real_host64_swapchain_com=1"
      " exact_link_uid=1 real_swapchain_present_sok=2"
      " gpu_implicit_backbuffer_changed=1 physical_display_proof=0"
      " production_host_dispatch=0 game_reset=0",flush=True)

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed review of S1 P0 *native* DXVK261 Present and frame variation.

Does NOT prove an in-game Present, desktop compositor update or game frame.
Must not be used as an in-game performance/FPS or P99 estimator.
"""
import argparse
import json
import math
import re
from pathlib import Path

ROW = re.compile(
    r"^S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN "
    r"frame=(\d+) route=(legacy|single_v2) bind_policy=(full_legacy|v2_setup|no_setter|texture_only) v2_blocks=(\d+) "
    r"completed_presents=(\d+) backbuffer_fnv=([0-9a-fA-F]{8}) "
    r"changed_pixels=(\d+) colored=(\d+) "
    r"present_hr=([0-9a-fA-F]{8}) present_qpc_us=(\d+(?:\.\d+)?) "
    r"displayed_pixels_proven=0 game_process=0\s*$",
    re.M,
)
TARGET = re.compile(
    r"^S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS "
    r"same_d3d9_device=1 swap_chain=1 "
    r"authenticated_session_device=1 wrong_session_refused=1 "
    r"unknown_session_not_inferred=1 "
    r"offscreen_rt_detected=1 restored_implicit_backbuffer=1 "
    r"live_dest_hwnd=1 client_area_nonzero=1 "
    r"backbuffer_width=(\d+) backbuffer_height=(\d+) "
    r"no_extra_present=1 no_gpu_readback=1 "
    r"displayed_pixels_proven=0 game_process=0\s*$", re.M
)
MARKER = (
    "S1_M105_P0_NATIVE_V2_TO_LEGACY_NO_REBIND_PASS "
    "frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 "
    "first_legacy_zero_setters=1 later_legacy_texture_only=5 "
    "same_d3d9_device=1 device_present_return=1 "
    "swapchain_present_return=1 observed_unchanged_frame3=1 "
    "observed_alternating_after4=1 "
    "displayed_pixels_proven=0 game_process=0"
)
REQUIRED = (
    "S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS ",
    "S1_M105_HOST261_ACTUAL_MODULE_OWNERSHIP_PASS ",
    "S1_M105_HOST261_STRICT_OWNER_LIVE_SLOT_RETIRED_PIN_DRAIN_PASS ",
    "S1_M105_HOST261_ORIGINAL_S3_RACE_SOURCE_FULL_PIXEL_RESET_PASS ",
    "S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS ",
    "S1_M103_S3_PUBLIC_V2_SAME_DEVICE_RESET_REPLACE_PASS ",
)

def review(content: str) -> dict:
    if content.count(MARKER) != 1:
        raise ValueError("P0 native continuity summary missing or duplicate")
    for receipt in REQUIRED:
        if content.count(receipt) != 1:
            raise ValueError("native M/S3 regression receipt missing or duplicate: " + receipt)
    target = list(TARGET.finditer(content))
    if len(target) != 1 or len(re.findall(
            r"^S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS ",content,re.M)) != 1:
        raise ValueError("P0 actual-present-target/HWND receipt malformed or duplicate")
    if tuple(map(int,target[0].groups())) != (128,128):
        raise ValueError("native source-locked implicit swapchain dimensions changed")
    rows = [m.groups() for m in ROW.finditer(content)]
    if len(rows) != 9 or len(re.findall(
            r"^S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN ", content, re.M)) != 9:
        raise ValueError("expected exactly 9 properly shaped P0 frame rows")
    hashes = []
    present_us = []
    for i, row in enumerate(rows):
        frame, route, bind_policy, typed, count, pixel_hash, changed, colored, hresult, wall = row
        expected = "single_v2" if i == 2 else "legacy"
        expected_bind = ("v2_setup" if i == 2 else
                         "full_legacy" if i < 2 else
                         "no_setter" if i == 3 else "texture_only")
        if (int(frame) != i or route != expected or bind_policy != expected_bind or
                int(typed) != (i == 2) or int(count) != i + 1 or
                int(hresult, 16) != 0):
            raise ValueError("frame/bind-policy/unique V2/Present HRESULT failed")
        if int(colored) <= 500:
            raise ValueError("native frame lacks colored geometry")
        if i == 3 and int(changed) != 0:
            raise ValueError("first zero-setter legacy Draw changed V2 frame")
        if i > 0 and i != 3 and int(changed) <= 500:
            raise ValueError("subsequent texture-only native frame not changing")
        value = float(wall)
        if not math.isfinite(value) or value < 0:
            raise ValueError("native Present QPC invalid")
        hashes.append(pixel_hash.lower())
        present_us.append(value)
        if i == 3 and hashes[i] != hashes[2]:
            raise ValueError("zero-setter first legacy Draw did not preserve V2 output")
        if i > 0 and i != 3 and hashes[i] == hashes[i - 1]:
            raise ValueError("unexpected repeated texture-only backbuffer hash")
    def reference(i: int) -> int:
        # 0/1 original references: even texture source0; odd source1.
        if i < 3:
            return i % 2
        return 0 if i == 3 else 1 if i % 2 == 0 else 0
    if len(set(hashes)) != 2 or any(hashes[i] != hashes[reference(i)] for i in range(9)):
        raise ValueError("native zero-setter V2 continuation/texture-only parity lost")
    return {
        "schema": "ldb.s1.m105.p0.native-261-no-rebind-present.v1",
        "state": "NATIVE_FIXTURE_ONLY",
        "native_dxvk261_same_device": True,
        "native_implicit_swapchain": True,
        "actual_host_present_target_audited": True,
        "separate_offscreen_v2_rt_detected": True,
        "present_destination_window_alive": True,
        "authentic_original_session_present_device_matched": True,
        "foreign_host_present_not_attributed_to_original_game": True,
        "missing_expected_session_device_not_inferred": True,
        "live_game_window_identified": False,
        "native_presents_returned": 9,
        "original_legacy_draws_before": 2,
        "unique_original_uid_v2_blocks": 1,
        "new_original_legacy_draws_after": 6,
        "distinct_backbuffer_hashes": 2,
        "first_post_v2_legacy_set_calls": 0,
        "later_post_v2_legacy_only_texture_calls": 5,
        "first_post_v2_legacy_matches_exact_v2": True,
        "all_expected_texture_change_frames_updated": True,
        "native_present_qpc_us": present_us,
        "game_client_present": None,
        "game_host_present": None,
        "game_present_p99": None,
        "game_displayed_pixels_changed": None,
        "gameplay_freeze_fixed": False,
        "performance_admission": False
    }

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = args.input.read_text(encoding="utf-8-sig")
    result = review(data)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("S1_M105_P0_PRESENT_NATIVE_EVIDENCE_REVIEW_PASS "
          "native_presents=9 one_v2=1 zero_setter_old=1 texture_only_old=5 display_proven=0")
if __name__ == "__main__":
    main()

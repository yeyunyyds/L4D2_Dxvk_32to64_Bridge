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
    r"frame=(\d+) route=(legacy|single_v2) v2_blocks=(\d+) "
    r"completed_presents=(\d+) backbuffer_fnv=([0-9a-fA-F]{8}) "
    r"changed_pixels=(\d+) colored=(\d+) "
    r"present_hr=([0-9a-fA-F]{8}) present_qpc_us=(\d+(?:\.\d+)?) "
    r"displayed_pixels_proven=0 game_process=0\s*$",
    re.M,
)
MARKER = (
    "S1_M105_P0_NATIVE_V2_TO_LEGACY_PRESENT_CONTINUITY_PASS "
    "frames=9 pre_legacy=2 unique_v2=1 post_legacy=6 "
    "same_d3d9_device=1 device_present_return=1 "
    "swapchain_present_return=1 moving_backbuffer=1 "
    "displayed_pixels_proven=0 game_process=0"
)
REQUIRED = (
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
    rows = [m.groups() for m in ROW.finditer(content)]
    if len(rows) != 9 or len(re.findall(
            r"^S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN ", content, re.M)) != 9:
        raise ValueError("expected exactly 9 properly shaped P0 frame rows")
    hashes = []
    present_us = []
    for i, row in enumerate(rows):
        frame, route, typed, count, pixel_hash, changed, colored, hresult, wall = row
        expected = "single_v2" if i == 2 else "legacy"
        if (int(frame) != i or route != expected or int(typed) != (i == 2) or
                int(count) != i + 1 or int(hresult, 16) != 0):
            raise ValueError("frame order/one-V2/Present HRESULT failed")
        if int(colored) <= 500 or (i > 0 and int(changed) <= 500):
            raise ValueError("static/uncolored render target: native frame not advancing")
        value = float(wall)
        if not math.isfinite(value) or value < 0:
            raise ValueError("native Present QPC invalid")
        hashes.append(pixel_hash.lower())
        present_us.append(value)
        if i and hashes[i] == hashes[i - 1]:
            raise ValueError("success marker contradicted: same consecutive backbuffer hash")
    if len(set(hashes)) != 2 or any(hashes[i] != hashes[i % 2] for i in range(9)):
        raise ValueError("native legacy/V2 pixel alternation lost exact parity")
    return {
        "schema": "ldb.s1.m105.p0.native-261-present-continuity.v1",
        "state": "NATIVE_FIXTURE_ONLY",
        "native_dxvk261_same_device": True,
        "native_implicit_swapchain": True,
        "native_presents_returned": 9,
        "original_legacy_draws_before": 2,
        "unique_original_uid_v2_blocks": 1,
        "new_original_legacy_draws_after": 6,
        "distinct_backbuffer_hashes": 2,
        "all_adjacent_backbuffer_frames_changed": True,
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
          "native_presents=9 one_v2=1 legacy_post=6 display_proven=0")
if __name__ == "__main__":
    main()

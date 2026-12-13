#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pure source-level contract tests for P0 native-only continuity reviewer."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from s1_m105_p0_present_continuity import MARKER, REQUIRED, review

def sample():
    lines = [*REQUIRED]
    for i in range(9):
        route = "single_v2" if i == 2 else "legacy"
        h = "fedcba98" if i & 1 else "12345678"
        lines.append(
            "S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN "
            f"frame={i} route={route} v2_blocks={1 if i == 2 else 0} "
            f"completed_presents={i+1} backbuffer_fnv={h} "
            f"changed_pixels={1000 if i else 0} colored=2500 "
            "present_hr=00000000 present_qpc_us=10.250 "
            "displayed_pixels_proven=0 game_process=0")
    lines.append(MARKER)
    return "\n".join(lines) + "\n"

class S1P0ContinuityReviewTest(unittest.TestCase):
    def test_genuine_native_only(self):
        result = review(sample())
        self.assertEqual(result["native_presents_returned"], 9)
        self.assertEqual(result["new_original_legacy_draws_after"], 6)
        self.assertIsNone(result["game_displayed_pixels_changed"])
        self.assertFalse(result["gameplay_freeze_fixed"])

    def test_no_after_v2_legacy(self):
        text = sample().replace("frame=3 route=legacy", "frame=3 route=single_v2")
        with self.assertRaises(ValueError):
            review(text)

    def test_no_stale_picture_claim(self):
        text = sample().replace("frame=3 route=legacy v2_blocks=0 completed_presents=4 "
             "backbuffer_fnv=fedcba98",
             "frame=3 route=legacy v2_blocks=0 completed_presents=4 "
             "backbuffer_fnv=12345678")
        with self.assertRaises(ValueError):
            review(text)

    def test_no_duplicate_success_marker(self):
        with self.assertRaises(ValueError):
            review(sample() + MARKER + "\n")

    def test_no_missing_render_regression(self):
        with self.assertRaises(ValueError):
            review(sample().replace(REQUIRED[0], ""))

    def test_no_fake_present_or_game_claim(self):
        with self.assertRaises(ValueError):
            review(sample().replace("present_hr=00000000", "present_hr=88760868"))
        with self.assertRaises(ValueError):
            review(sample().replace("displayed_pixels_proven=0",
                                    "displayed_pixels_proven=1"))

if __name__ == "__main__":
    unittest.main()

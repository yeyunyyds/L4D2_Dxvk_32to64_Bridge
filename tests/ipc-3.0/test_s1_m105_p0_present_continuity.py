#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Adversarial exact original-V2 -> no-setter native continuation evidence."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / "scripts"))
from s1_m105_p0_present_continuity import MARKER, REQUIRED, review

def sample():
    lines=[*REQUIRED]
    lines[0]=(
        "S1_M105_P0_PRESENT_TARGET_IDENTITY_PASS "
        "same_d3d9_device=1 swap_chain=1 "
        "authenticated_session_device=1 wrong_session_refused=1 "
        "unknown_session_not_inferred=1 "
        "offscreen_rt_detected=1 restored_implicit_backbuffer=1 "
        "live_dest_hwnd=1 client_area_nonzero=1 "
        "backbuffer_width=128 backbuffer_height=128 "
        "no_extra_present=1 no_gpu_readback=1 "
        "displayed_pixels_proven=0 game_process=0"
    )
    for i in range(9):
        route="single_v2" if i==2 else "legacy"
        bind=("v2_setup" if i==2 else "full_legacy" if i<2
              else "no_setter" if i==3 else "texture_only")
        is_alt=i%2==1 if i<3 else (i>=4 and i%2==0)
        h="fedcba98" if is_alt else "12345678"
        changed=0 if i in (0,3) else 1000
        lines.append(
            "S1_M105_P0_NATIVE_FRAME_PRESENT_RETURN "
            f"frame={i} route={route} bind_policy={bind} "
            f"v2_blocks={1 if i==2 else 0} "
            f"completed_presents={i+1} backbuffer_fnv={h} "
            f"changed_pixels={changed} colored=2500 "
            "present_hr=00000000 present_qpc_us=10.250 "
            "displayed_pixels_proven=0 game_process=0")
    lines.append(MARKER)
    return "\n".join(lines)+"\n"

class S1P0NoRebindTest(unittest.TestCase):
    def test_valid_native_only(self):
        result=review(sample())
        self.assertEqual(result["native_presents_returned"],9)
        self.assertEqual(result["first_post_v2_legacy_set_calls"],0)
        self.assertEqual(result["later_post_v2_legacy_only_texture_calls"],5)
        self.assertFalse(result["gameplay_freeze_fixed"])
        self.assertIsNone(result["game_displayed_pixels_changed"])

    def test_no_second_typed_draw(self):
        with self.assertRaises(ValueError):
            review(sample().replace("frame=3 route=legacy",
                                    "frame=3 route=single_v2"))
    def test_no_early_rebind(self):
        with self.assertRaises(ValueError):
            review(sample().replace("frame=3 route=legacy bind_policy=no_setter",
                                    "frame=3 route=legacy bind_policy=full_legacy"))
    def test_no_post_v2_stale_state(self):
        with self.assertRaises(ValueError):
            review(sample().replace(
                "frame=3 route=legacy bind_policy=no_setter v2_blocks=0 "
                "completed_presents=4 backbuffer_fnv=12345678",
                "frame=3 route=legacy bind_policy=no_setter v2_blocks=0 "
                "completed_presents=4 backbuffer_fnv=fedcba98"))
    def test_zero_setter_requires_zero_changed_pixels(self):
        with self.assertRaises(ValueError):
            review(sample().replace(
                "frame=3 route=legacy bind_policy=no_setter v2_blocks=0 "
                "completed_presents=4 backbuffer_fnv=12345678 changed_pixels=0",
                "frame=3 route=legacy bind_policy=no_setter v2_blocks=0 "
                "completed_presents=4 backbuffer_fnv=12345678 changed_pixels=1000"))
    def test_no_missing_render_coverage(self):
        with self.assertRaises(ValueError):
            review(sample().replace(REQUIRED[0],""))
    def test_no_fake_present_target_binding(self):
        with self.assertRaises(ValueError):
            review(sample().replace("backbuffer_width=128", "backbuffer_width=0"))
        with self.assertRaises(ValueError):
            review(sample().replace("live_dest_hwnd=1","live_dest_hwnd=0"))
        with self.assertRaises(ValueError):
            review(sample().replace("offscreen_rt_detected=1",
                                    "offscreen_rt_detected=0"))
        with self.assertRaises(ValueError):
            review(sample().replace("no_gpu_readback=1","no_gpu_readback=0"))
    def test_no_misattributed_global_active_present(self):
        with self.assertRaises(ValueError):
            review(sample().replace("wrong_session_refused=1",
                                    "wrong_session_refused=0"))
        with self.assertRaises(ValueError):
            review(sample().replace("unknown_session_not_inferred=1",
                                    "unknown_session_not_inferred=0"))
        with self.assertRaises(ValueError):
            review(sample().replace("authenticated_session_device=1",
                                    "authenticated_session_device=0"))
    def test_no_duplicate_receipt(self):
        with self.assertRaises(ValueError):
            review(sample()+"\n"+MARKER+"\n")
    def test_no_fake_present_or_visual_promotion(self):
        with self.assertRaises(ValueError):
            review(sample().replace("present_hr=00000000",
                                    "present_hr=88760868"))
        with self.assertRaises(ValueError):
            review(sample().replace("displayed_pixels_proven=0",
                                    "displayed_pixels_proven=1"))
    def test_later_texture_only_must_update(self):
        with self.assertRaises(ValueError):
            review(sample().replace(
                "frame=4 route=legacy bind_policy=texture_only v2_blocks=0 "
                "completed_presents=5 backbuffer_fnv=fedcba98",
                "frame=4 route=legacy bind_policy=texture_only v2_blocks=0 "
                "completed_presents=5 backbuffer_fnv=12345678"))
if __name__=="__main__":
    unittest.main()

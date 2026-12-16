# SPDX-License-Identifier: MIT
import unittest
from scripts.analyze_m105_display_freeze import draw_evidence

C = """M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED
M105_GAME_CLIENT_DIRECT_DRAW_MODE=1
M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method=Reset verified=1 next_epoch=0
M105_GAME_CLIENT_DRAW_ROUTE=1 mode=1 replies=0 epoch=2 published_uid=301
"""
H = """M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED
M105_M_GAME_HOST_POSTRESET_BACKEND_EPOCH api=Reset actual_backend_s_ok=1 gate_ok=1 next_epoch=2
M105_HOST_V2_PROGRESS epoch=2 first_uid=301 accepted_blocks=1
M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=3 hr=0 original_uid=302
"""
MORE = 'M105_HOST_V2_PROGRESS epoch=2 first_uid=301 accepted_blocks=64\n'


class DrawEvidence(unittest.TestCase):
    def test_one(self):
        r=draw_evidence(C,H)
        self.assertEqual(r["status"],"first_sample_matched")
        self.assertTrue(r["matched_epochs"][0]["later_swap_present_observed"])
        self.assertFalse(r["pixels_proven"])

    def test_disagreement(self):
        for h in [H.replace("301","503"),H.replace(" epoch=2"," epoch=3"),H+H.splitlines()[2]]:
            self.assertEqual(draw_evidence(C,h)["status"],"sample_mismatch")
        self.assertEqual(draw_evidence(C,H+MORE)["status"],"path_conflict")

    def test_insufficient(self):
        for c in [C.replace("verified=1","verified=0"), C+C, C.split("M105_GAME_CLIENT_DRAW_ROUTE")[0]]:
            self.assertEqual(draw_evidence(c,H)["status"],"incomplete")
        self.assertFalse(draw_evidence(C,H.replace("SWAPCHAIN","DEVICE"))["matched_epochs"][0]["later_swap_present_observed"])

    def test_continuous(self):
        c=C.replace("MODE=1","MODE=2").replace("mode=1","mode=2")
        self.assertEqual(draw_evidence(c,H)["status"],"first_sample_matched")
        r=draw_evidence(c,H+MORE)
        self.assertEqual(r["status"],"continuous_sample_matched")
        self.assertFalse(r["matched_epochs"][0]["later_swap_present_observed"])

    def test_pre_reset_only(self):
        c=C.splitlines()
        c[2],c[3]=c[3],c[2]
        self.assertEqual(draw_evidence("\n".join(c),H)["status"],"incomplete")

    def test_legacy(self):
        c=C.replace("MODE=1","MODE=0").split("M105_GAME_CLIENT_DRAW_ROUTE")[0]
        self.assertEqual(draw_evidence(c,H)["status"],"mode0_conflict")
        self.assertEqual(draw_evidence(c,H.split("M105_HOST_V2_PROGRESS")[0])["status"],"legacy_baseline")

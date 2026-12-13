# SPDX-License-Identifier: MIT
"""Synthetic M105 real-game freeze evidence tests; no game files needed."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

SCRIPT=Path(__file__).resolve().parents[2]/"scripts"/"analyze_m105_display_freeze.py"
spec=importlib.util.spec_from_file_location("m105_freeze_analysis",SCRIPT)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
CLIENT="client.m105OriginalGameSession = True\nM105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\n"
HOST="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\nM105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED\n"

class FreezeTests(unittest.TestCase):
    def test_old_logs_cannot_prove_present_or_live_pixels(self):
        r=m.summarize_session(CLIENT,HOST,True)
        self.assertEqual(r["evidence_stage"],"FIRST_BLOCK_ACCEPTED_BUT_PRESENT_UNINSTRUMENTED")
        self.assertTrue(r["display_frozen_user_report"])
        self.assertFalse(r["pixels_updated_proven"])
    def test_off_is_not_m105_evidence(self):
        r=m.summarize_session("client.m105OriginalGameSession = False",HOST)
        self.assertEqual(r["evidence_stage"],"M105_NOT_CONFIRMED_ENABLED")
    def test_mode0_no_direct_mup1_is_expected_and_violation_is_flagged(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        h="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        r=m.summarize_session(c,h)
        self.assertEqual(r["evidence_stage"],"CLIENT_PRESENT_NOT_OBSERVED_IN_DIAGNOSTIC_LOG")
        self.assertTrue(r["mode0_requires_no_direct_v2"])
        self.assertEqual(m.summarize_session(c,HOST)["evidence_stage"],"MODE0_UNEXPECTED_DIRECT_V2_BLOCK")
    def test_present_enter_without_return_and_backend_return(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        c+="M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
        self.assertEqual(m.summarize_session(c,host)["evidence_stage"],
                         "CLIENT_PRESENT_ENTER_WITHOUT_MATCHING_RETURN")
        c+="M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n"
        h=host+"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
        self.assertEqual(m.summarize_session(c,h)["evidence_stage"],
                         "HOST_PRESENT_ENTER_WITHOUT_MATCHING_RETURN")
        h+="M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
        r=m.summarize_session(c,h,True)
        self.assertEqual(r["evidence_stage"],"CLIENT_AND_HOST_PRESENT_RETURN_OBSERVED_PIXELS_UNPROVEN")
        self.assertFalse(r["pixels_updated_proven"])
    def test_two_sessions_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/"bridge.zip"
            with zipfile.ZipFile(dest,"w") as z:
                for label in ("one","two"):
                    z.writestr(f"{label}/bridge-client.log",CLIENT)
                    z.writestr(f"{label}/bridge-host-x64.log",HOST)
            result=m.analyze_zip(dest,True)
            self.assertEqual(len(result["sessions"]),2)
            self.assertFalse(result["real_game_rendering_verified"])

if __name__=="__main__":unittest.main()

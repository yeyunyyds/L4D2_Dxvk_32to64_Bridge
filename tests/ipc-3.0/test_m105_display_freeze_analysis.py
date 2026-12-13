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
        self.assertEqual(r["evidence_stage"],"CLIENT_SWAP_PRESENT_NOT_OBSERVED_IN_DIAGNOSTIC_LOG")
        self.assertTrue(r["mode0_requires_no_direct_v2"])
        self.assertEqual(m.summarize_session(c,HOST)["evidence_stage"],"MODE0_UNEXPECTED_DIRECT_V2_BLOCK")
    def test_present_enter_without_return_and_backend_return(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        c+="M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
        self.assertEqual(m.summarize_session(c,host)["evidence_stage"],
                         "CLIENT_DEVICE_PRESENT_ENTER_WITHOUT_RETURN")
        c+="M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n"
        h=host+"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
        self.assertEqual(m.summarize_session(c,h)["evidence_stage"],
                         "HOST_PRESENT_ENTER_WITHOUT_MATCHING_RETURN")
        h+="M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
        r=m.summarize_session(c,h,True)
        self.assertEqual(r["evidence_stage"],"CLIENT_DEVICE_PRESENT_RETURN_SWAP_NOT_OBSERVED")
        self.assertFalse(r["pixels_updated_proven"])
    def test_true_swapchain_present_progress_and_host_backend(self):
        client=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        row=m.summarize_session(client,host)
        self.assertEqual(row["evidence_stage"],"CLIENT_SWAP_PRESENT_ENQUEUE_NOT_OBSERVED")
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        row=m.summarize_session(client,host)
        self.assertEqual(row["evidence_stage"],"CLIENT_SWAP_PRESENT_ENQUEUED_WITHOUT_RETURN")
        client+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
        row=m.summarize_session(client,host)
        self.assertEqual(row["evidence_stage"],"CLIENT_SWAP_PRESENT_RETURN_HOST_NOT_OBSERVED")
        host+="M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
        row=m.summarize_session(client,host)
        self.assertEqual(row["evidence_stage"],"HOST_PRESENT_ENTER_WITHOUT_MATCHING_RETURN")
        host+="M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
        row=m.summarize_session(client,host,True)
        self.assertEqual(row["evidence_stage"],"CLIENT_SWAP_AND_HOST_PRESENT_RETURN_PIXELS_UNPROVEN")
        self.assertEqual(row["sampled_actual_swapchain_present"]["enqueued"],[1])
        self.assertFalse(row["pixels_updated_proven"])
        self.assertTrue(row["display_frozen_user_report"])
    def test_direct_swapchain_without_device_level_present(self):
        client=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        host+="M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
        host+="M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
        r=m.summarize_session(client,host)
        self.assertEqual(r["sampled_present"]["client"]["enter"],[])
        self.assertEqual(r["evidence_stage"],"CLIENT_SWAP_AND_HOST_PRESENT_RETURN_PIXELS_UNPROVEN")
    def test_host_device_return_cannot_mask_swapchain_present_stall(self):
        client=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        host+="M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
        host+="M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=1 hr=0\n"
        result=m.summarize_session(client,host)
        self.assertEqual(result["evidence_stage"],"HOST_PRESENT_ENTER_WITHOUT_MATCHING_RETURN")
        self.assertEqual(result["sampled_host_present_by_path"]["swapchain"]["enter"],[1])
        self.assertEqual(result["sampled_host_present_by_path"]["swapchain"]["return"],[])
        self.assertEqual(result["sampled_host_present_by_path"]["device"]["return"],[1])
    def test_swapchain_sync_timeout_is_not_gpu_output_proof(self):
        client=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        client+="M105_GAME_CLIENT_SWAP_PRESENT_SYNC_TIMEOUT count=1\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        self.assertEqual(m.summarize_session(client,host)["evidence_stage"],
                         "CLIENT_SWAP_PRESENT_SYNC_TIMEOUT")
    def test_mode0_real_reset_fail_closed_is_not_present_hang(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
        c+="M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0\n"
        h="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        r=m.summarize_session(c,h,True)
        self.assertEqual(r["evidence_stage"],"M105_CLIENT_RESET_BLOCKED_DEVICELOST")
        self.assertEqual(r["client_reset_block_events"],[{"method":"Reset","draw_mode":0}])
        self.assertFalse(r["pixels_updated_proven"])
    def test_unrelated_old_reset_log_does_not_prove_m105_device_lost(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        c+="Reset() returned 0x88760868\n"
        h="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        r=m.summarize_session(c,h)
        self.assertEqual(r["client_reset_block_events"],[])
        self.assertNotEqual(r["evidence_stage"],"M105_CLIENT_RESET_BLOCKED_DEVICELOST")
    def test_real_draw_route_mode0_must_remain_legacy(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        h="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        c+="M105_GAME_CLIENT_DRAW_ROUTE=0 mode=0 replies=0\n"
        r=m.summarize_session(c,h)
        self.assertEqual(r["client_draw_indexed_route_first_seen"],
                         [{"route":0,"mode":0,"all_replies":False}])
        self.assertEqual(r["evidence_stage"],"CLIENT_SWAP_PRESENT_NOT_OBSERVED_IN_DIAGNOSTIC_LOG")
        c+="M105_GAME_CLIENT_DRAW_ROUTE=1 mode=0 replies=0\n"
        r=m.summarize_session(c,h)
        self.assertEqual(r["evidence_stage"],"MODE0_UNEXPECTED_NONLEGACY_DRAW_ROUTE")
    def test_mode1_all_replies_can_keep_indexed_draw_legacy(self):
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=1\n"
        c+="M105_GAME_CLIENT_DRAW_ROUTE=0 mode=1 replies=1\n"
        h="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        r=m.summarize_session(c,h)
        self.assertEqual(r["client_draw_indexed_route_first_seen"][0]["all_replies"],True)
        self.assertFalse(r["markers"]["first_v2_accepted"])
        self.assertFalse(r["pixels_updated_proven"])
    def test_mode0_real_menu_reset_blocked_while_host_keeps_presenting(self):
        # The real user observed frozen pixels and working audio in menu.
        # Host S_OK from Present proves only a backend COM return; it cannot
        # cancel out the Client's earlier fail-closed Reset.
        c=CLIENT+"M105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=2\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=2\n"
        c+="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2 hr=0\n"
        c+="M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0\n"
        host="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"
        for n in [1,2,3,16,60,120,600]:
            host+=f"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count={n}\n"
            host+=f"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count={n} hr=0\n"
        result=m.summarize_session(c,host,True)
        self.assertEqual(result["configured_draw_mode_logged"],0)
        self.assertFalse(result["markers"]["first_v2_accepted"])
        self.assertEqual(result["evidence_stage"],"M105_CLIENT_RESET_BLOCKED_DEVICELOST")
        self.assertEqual(result["sampled_host_present_by_path"]["swapchain"]["return"][-1],600)
        self.assertTrue(result["display_frozen_user_report"])
        self.assertFalse(result["pixels_updated_proven"])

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

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Mode0 freeze / Mode1 post-one-shot original timeline conservative negatives."""
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import s2_m105_display_timeline as t
import s2_m105_one_run_evidence as analyzer


def archive(entries):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for name,raw in entries.items():
            z.writestr(name,raw)
    return b.getvalue()


def client(mode,sequence=""):
    return (f"22:23:19.957 client.m105OriginalGameSession = True\n"
            f"22:23:19.957 M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\n"
            f"22:23:19.958 M105_GAME_CLIENT_DIRECT_DRAW_MODE={mode}\n"
            +sequence)


def host(sequence="",first=False):
    return ("22:23:19.957 M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"+
            ("22:23:20.741 M105_GAME_HOST_FIRST_UID_V2_BLOCK_ACCEPTED\n" if first else "")+
            sequence)


def run_zip(contents, frozen=True):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"captured.zip"
        p.write_bytes(archive(contents))
        return analyzer.classify(list(analyzer._iter_input([p])),
                                 observed_frozen=frozen)


class S2M105P0FreezeTests(unittest.TestCase):
    def test_mode0_without_v2_both_present_return_still_pixels_unproven(self):
        c=client(0,
                 "22:23:20.015 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                 "22:23:20.034 M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n"
                 "22:23:24.115 M105_GAME_CLIENT_PRESENT_ENTER count=120\n"
                 "22:23:24.119 M105_GAME_CLIENT_PRESENT_RETURN count=120 hr=0\n")
        h=host("22:23:20.024 M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
               "22:23:20.031 M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
               "22:23:24.110 M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=120\n"
               "22:23:24.117 M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=120 hr=0\n")
        r=run_zip({"sessionA/bridge-client.log":c,
                   "sessionA/bridge-host-x64.log":h})
        self.assertEqual(len(r["per_original_session"]),1)
        row=r["per_original_session"][0]
        self.assertEqual(row["draw_mode_logged"],0)
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "client_host_present_returns_seen_pixels_not_verified")
        self.assertEqual(row["client_present"]["paths"]["CLIENT"][
                         "sampled_enter_counts"],[1,120])
        self.assertEqual(row["host_present"]["paths"]["SWAPCHAIN"][
                         "sampled_return_counts"],[1,120])
        self.assertEqual(row["client_present"]["paths"]["CLIENT"][
                         "paired_same_log_durations_ms"][0]["duration_ms_logged"],19)
        self.assertEqual(row["host_present"]["paths"]["SWAPCHAIN"][
                         "paired_same_log_durations_ms"][0]["duration_ms_logged"],7)
        self.assertFalse(row["visible_frame_updates_proven"])
        self.assertFalse(row["present_continuity_proven"])
        self.assertTrue(row["gameplay_freeze_user_report"])

    def test_mode0_direct_v2_is_violation_not_success(self):
        r=run_zip({"one/bridge-client.log":client(0),
                   "one/bridge-host-x64.log":host(first=True)})
        self.assertEqual(r["evidence_tier"],"mode0_unexpected_v2_accept_marker")
        self.assertIn("mode0_must_not_have_real_v2_block",
                      r["per_original_session"][0]["review_flags"])
        self.assertFalse(r["gameplay_proof"])

    def test_client_present_enter_no_return_only_observed_missing(self):
        c=client(0,"22:23:20 M105_GAME_CLIENT_PRESENT_ENTER count=1\n")
        r=run_zip({"one/bridge-client.log":c,
                   "one/bridge-host-x64.log":host()})
        row=r["per_original_session"][0]
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "client_present_return_not_observed_at_sampled_count")
        self.assertEqual(row["client_present"]["paths"]["CLIENT"][
                         "enter_without_observed_return"],[1])
        self.assertFalse(row["present_continuity_proven"])

    def test_host_present_enter_no_return_without_client_stall_claim(self):
        c=client(0,
                 "22:23:20 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                 "22:23:20 M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n")
        h=host("22:23:20 M105_GAME_HOST_PRESENT_ENTER path=DEVICE count=1\n")
        row=run_zip({"two/bridge-client.log":c,
                     "two/bridge-host-x64.log":h})["per_original_session"][0]
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "host_present_return_not_observed_at_sampled_count")
        self.assertFalse(row["visible_frame_updates_proven"])

    def test_uninstrumented_old_two_frozen_sessions_never_implies_continuity(self):
        r=run_zip({"run_one/bridge-client.log":client(2),
                   "run_one/bridge-host-x64.log":host(first=True),
                   "run_two/bridge-client.log":client(2),
                   "run_two/bridge-host-x64.log":host(first=True)})
        self.assertEqual(len(r["per_original_session"]),2)
        self.assertEqual(r["evidence_tier"],
                         "three_markers_present_not_proven_pixels")
        for row in r["per_original_session"]:
            self.assertEqual(row["draw_mode_logged"],2)
            self.assertEqual(row["first_missing_or_divergent_observation"],
                             "client_present_enter_not_observed")
            self.assertFalse(row["visible_frame_updates_proven"])

    def test_mode1_first_block_does_not_prove_new_native_uid_reply_credit(self):
        c=client(1,
                 "22:23:20.100 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                 "22:23:20.120 M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n")
        r=run_zip({"session/bridge-client.log":c,
                   "session/bridge-host-x64.log":host(first=True)})
        row=r["per_original_session"][0]
        self.assertIsNone(row["mode1_first_typed_uid"])
        self.assertIsNone(row["mode1_next_new_native_uid"])
        self.assertIsNone(row["mode1_original_reply_credit_return"])
        self.assertFalse(row["mode1_order_and_credit_verified"])

    def test_different_original_folders_not_spliced_into_one_session(self):
        r=run_zip({"a/bridge-client.log":client(2),
                   "b/bridge-host-x64.log":host(first=True)})
        self.assertEqual(r["evidence_tier"],
                         "three_markers_across_capture_session_unlinked")
        self.assertEqual(len(r["per_original_session"]),2)
        for row in r["per_original_session"]:
            self.assertEqual(row["first_missing_or_divergent_observation"],
                             "unpaired_or_duplicate_original_log")

    def test_two_host_present_paths_have_independent_count_namespaces(self):
        c=client(0,
                 "22:23:20.000 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                 "22:23:20.010 M105_GAME_CLIENT_PRESENT_RETURN count=1 hr=0\n")
        h=host("22:23:20.001 M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
               "22:23:20.004 M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n"
               "22:23:20.002 M105_GAME_HOST_PRESENT_ENTER path=DEVICE count=1\n"
               "22:23:20.006 M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=1 hr=0\n")
        row=run_zip({"s/bridge-client.log":c,
                     "s/bridge-host-x64.log":h})["per_original_session"][0]
        self.assertEqual(set(row["host_present"]["paths"]),{"SWAPCHAIN","DEVICE"})
        self.assertFalse(row["visible_frame_updates_proven"])

    def test_duplicate_mode_and_present_count_returns_uncertain(self):
        c=client(0,"22:23:20.000 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                   "22:23:20.001 M105_GAME_CLIENT_PRESENT_ENTER count=1\n"
                   "M105_GAME_CLIENT_DIRECT_DRAW_MODE=2\n")
        r=run_zip({"one/bridge-client.log":c,
                   "one/bridge-host-x64.log":host()})
        row=r["per_original_session"][0]
        self.assertIn("more_than_one_mode_logged_in_session",
                      row["review_flags"])
        self.assertIn("client_duplicate_present_client",
                      row["review_flags"])
        self.assertEqual(row["client_present"]["paths"]["CLIENT"][
                          "paired_same_log_durations_ms"],[])

    def test_private_paths_and_arbitrary_hostname_not_exported(self):
        r=run_zip({"Zijin-secret/folder/bridge-client.log":
                       client(0)+"C:\\Users\\myname\\private\\secret.txt\n",
                   "Zijin-secret/folder/bridge-host-x64.log":host()})
        raw=str(r)
        for token in ["Zijin-secret","myname","private","secret.txt"]:
            self.assertNotIn(token,raw)


    def test_actual_original_swapchain_enqueue_before_host_present_unknown(self):
        # Device::Present wrapper may never run. The original SwapChain
        # marker is AFTER the existing original ClientMessage publishes.
        c=client(0,
            "22:23:20.000 M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
            "22:23:20.002 M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
            "22:23:20.010 M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0\n"
            "22:23:23.000 M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=120\n"
            "22:23:23.002 M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=120\n"
            "22:23:23.011 M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=120 hr=0\n")
        h=host(
            "22:23:20.004 M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1\n"
            "22:23:20.008 M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0\n")
        r=run_zip({"capture/bridge-client.log":c,
                   "capture/bridge-host-x64.log":h})
        row=r["per_original_session"][0]
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "client_host_present_returns_seen_pixels_not_verified")
        swap=row["client_original_swap_present"]
        self.assertEqual(swap["enqueued"],[1,120])
        self.assertEqual(swap["return"],[1,120])
        self.assertEqual(swap["same_log_entry_to_enqueue_ms"][0]["duration_ms_logged"],2)
        self.assertEqual(swap["same_log_enqueue_to_return_ms"][0]["duration_ms_logged"],8)
        self.assertFalse(row["visible_frame_updates_proven"])
        self.assertFalse(row["mode1_order_and_credit_verified"])

    def test_actual_swapchain_sync_timeout_is_explicit_not_imputed(self):
        c=client(0,
            "22:23:20.000 M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n"
            "22:23:20.003 M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count=1\n"
            "22:23:21.003 M105_GAME_CLIENT_SWAP_PRESENT_SYNC_TIMEOUT count=1\n")
        r=run_zip({"repro/bridge-client.log":c,
                   "repro/bridge-host-x64.log":host()})
        row=r["per_original_session"][0]
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "client_original_swap_sync_timeout_observed")
        self.assertEqual(row["client_original_swap_present"]["sync_timeout"],[1])
        self.assertEqual(row["client_original_swap_present"]["enqueue_without_observed_return"],[1])

    def test_actual_swap_enter_without_queue_enqueue_is_not_host_stall_proof(self):
        c=client(0,"22:23:20 M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1\n")
        row=run_zip({"repro/bridge-client.log":c,
                     "repro/bridge-host-x64.log":host()})["per_original_session"][0]
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "client_swap_fifo_enqueue_not_observed_at_sampled_count")
        self.assertFalse(row["visible_frame_updates_proven"])

    def test_swap_samples_1_2_3_16_60_120_600_not_continuous_frames(self):
        c=client(0,"".join(
            f"22:23:20 M105_GAME_CLIENT_SWAP_PRESENT_ENTER count={k}\n"
            f"22:23:20 M105_GAME_CLIENT_SWAP_PRESENT_ENQUEUED count={k}\n"
            f"22:23:20 M105_GAME_CLIENT_SWAP_PRESENT_RETURN count={k} hr=0\n"
            for k in [1,2,3,16,60,120,600]))
        row=run_zip({"run/bridge-client.log":c,
                     "run/bridge-host-x64.log":host()})["per_original_session"][0]
        swap=row["client_original_swap_present"]
        self.assertEqual(swap["enqueued"],[1,2,3,16,60,120,600])
        self.assertEqual(swap["duplicate_marker_counts"],[])
        self.assertFalse(row["present_continuity_proven"])
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "host_present_enter_not_observed")


    def test_repeated_same_folder_old_sessions_are_ambiguous(self):
        c=(client(0)+"22:25:37 M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\n")
        h=(host()+"22:25:37 M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n")
        row=run_zip({"one/bridge-client.log":c,
                     "one/bridge-host-x64.log":h})["per_original_session"][0]
        self.assertIn("multiple_game_sessions_or_duplicate_markers_in_same_log",
                      row["review_flags"])
        self.assertEqual(row["first_missing_or_divergent_observation"],
                         "multiple_session_markers_unpaired_by_uid")
        self.assertFalse(row["session_uid_or_original_stream_proven"])


if __name__=="__main__":
    unittest.main(verbosity=2)

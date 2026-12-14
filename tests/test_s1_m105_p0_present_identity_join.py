# SPDX-License-Identifier: MIT
"""S1 P0 source-neutral log identity join: synthetic ONLY, never game logs."""
import importlib.util
import json
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

PATH=Path(__file__).resolve().parents[1]/"scripts"/"s1_m105_p0_present_identity_join.py"
spec=importlib.util.spec_from_file_location("s1_owner_timeline",PATH)
s1=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s1)

def line(second,message):
    return f"[2026-12-13 21:01:{second}] [info] {message}\n"
def present(path,count,session=12,epoch=1,chain=22,window=33,auth=1):
    root=f"path={path} count={count}"
    return (
        line("00.001",f"M105_GAME_HOST_PRESENT_ENTER {root}")+
        line("00.002",f"S1_M105_GAME_HOST_PRESENT_OWNER {root} "
             f"authenticated={auth} backbuffer=1 rt0_is_backbuffer=0 "
             f"hwnd_alive={int(window>0)} window_client_area=1 "
             f"session_tag={session} stream=3 epoch={epoch} "
             f"swapchain_tag={chain} window_tag={window} "
             "phase=BEFORE_PRESENT_ON_BACKEND")+
        line("00.003",f"M105_GAME_HOST_PRESENT_RETURN {root} hr=0")
    )

class TestOriginalOwnerLogJoin(unittest.TestCase):
    def test_authenticated_owner_between_exact_host_enter_return_not_pixels(self):
        r=s1.analyze("",present("DEVICE",1))
        row=r["host"]["sampled_original_host_paths"][0]
        self.assertEqual(row["stage"],
                         "S1_ORIGINAL_HOST_DEVICE_TARGET_AUTHENTICATED_METADATA_ONLY")
        self.assertTrue(row["original_device_owner_authenticated"])
        self.assertTrue(row["has_return"])
        self.assertEqual(row["backend_present_return_hr"],"0")
        self.assertFalse(row["physical_display_changed_proven"])
        self.assertFalse(r["moving_pixels_independently_proven"])
        self.assertFalse(r["same_game_session_independently_proven"])
        serialized=json.dumps(r)
        for raw in ("session_tag=12","window_tag=33","swapchain_tag=22"):
            self.assertNotIn(raw,serialized)

    def test_owner_device_and_swapchain_counter_one_do_not_cross_join(self):
        h=(line("00.001","M105_GAME_HOST_PRESENT_ENTER path=DEVICE count=1")+
           line("00.002","S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count=1 "
                "authenticated=1 session_tag=8 stream=1 epoch=1 swapchain_tag=19 "
                "window_tag=20 phase=BEFORE_PRESENT_ON_BACKEND")+
           line("00.003","M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=1 hr=0"))
        rows=s1.host_witness(h)["sampled_original_host_paths"]
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["stage"],"S1_OWNER_AUDIT_MISSING_OR_OFF")
        self.assertEqual(rows[1]["stage"],"HOST_PRESENT_ENTER_RETURN_PAIR_INCOMPLETE")
        self.assertFalse(any(x["original_device_owner_authenticated"] for x in rows))

    def test_two_host_paths_independently_positive(self):
        h=present("DEVICE",1)+present("SWAPCHAIN",1)
        r=s1.host_witness(h)
        self.assertEqual(r["authenticated_metadata_samples"],2)
        self.assertFalse(r["raw_session_window_com_tokens_emitted"])

    def test_owner_absent_probe_off_is_not_negative_device_proof(self):
        h=(line("00.001","M105_GAME_HOST_PRESENT_ENTER path=DEVICE count=2")+
           line("00.005","M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=2 hr=0"))
        r=s1.host_witness(h)
        self.assertEqual(r["sampled_original_host_paths"][0]["stage"],
                         "S1_OWNER_AUDIT_MISSING_OR_OFF")
        self.assertEqual(r["authenticated_metadata_samples"],0)
        self.assertFalse(r["original_com_d3d9_owner_proven_in_game"])

    def test_unknown_owner_and_fake_nonzero_session_fail_closed(self):
        # A true un-attributed S1 Snapshot has zero on ALL identity
        # fields, including stream. Nonzero stream with auth=0 is suspect.
        unknown=present("DEVICE",2,session=0,epoch=0,chain=0,window=0,auth=0).replace(
            "stream=3","stream=0")
        self.assertEqual(s1.host_witness(unknown)["sampled_original_host_paths"][0]["stage"],
                         "S1_PRESENT_ORIGINAL_OWNER_UNKNOWN")
        invalid=present("DEVICE",2,auth=0)
        self.assertEqual(s1.host_witness(invalid)["sampled_original_host_paths"][0]["stage"],
                         "UNAUTHENTICATED_OWNER_HAS_NONZERO_TAGS")
        auth_missing_chain=present("DEVICE",2,chain=0)
        self.assertEqual(s1.host_witness(auth_missing_chain)["sampled_original_host_paths"][0]["stage"],
                         "S1_AUTHENTICATED_OWNER_METADATA_INCOMPLETE")

    def test_bogus_comparison_window_handle_not_logged(self):
        r=s1.host_witness(present("SWAPCHAIN",120,window=0))
        self.assertEqual(r["authenticated_metadata_samples"],1)
        self.assertFalse(r["sampled_original_host_paths"][0]["physical_display_changed_proven"])
        mismatch=present("SWAPCHAIN",120).replace(
            "window_tag=33","window_tag=0")
        self.assertEqual(s1.host_witness(mismatch)["sampled_original_host_paths"][0]["stage"],
                         "S1_WINDOW_RESOLVED_BUT_WINDOW_TAG_MISSING")

    def test_missing_host_return_duplicate_counter_wrong_phase_and_reorder_fail(self):
        a=present("DEVICE",3)
        missing=a.replace("M105_GAME_HOST_PRESENT_RETURN","MISSING_HOST_RETURN")
        self.assertEqual(s1.host_witness(missing)["sampled_original_host_paths"][0]["stage"],
                         "HOST_PRESENT_ENTER_RETURN_PAIR_INCOMPLETE")
        duplicate=a+line("00.004","M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=3 hr=0")
        self.assertEqual(s1.host_witness(duplicate)["sampled_original_host_paths"][0]["stage"],
                         "AMBIGUOUS_REUSED_HOST_PATH_COUNTER")
        phase=a.replace("BEFORE_PRESENT_ON_BACKEND","PRE_BACKEND_READER")
        self.assertEqual(s1.host_witness(phase)["sampled_original_host_paths"][0]["stage"],
                         "S1_OWNER_EXECUTION_PHASE_UNKNOWN")
        parts=a.splitlines(keepends=True)
        reorder="".join([parts[1],parts[0],parts[2]])
        self.assertEqual(s1.host_witness(reorder)["sampled_original_host_paths"][0]["stage"],
                         "S1_OWNER_PROBE_OUTSIDE_MATCHED_PRESENT")

    def test_same_host_window_tag_across_reauthenticated_epoch_is_candidate_only(self):
        h=(present("DEVICE",1,session=57,epoch=1,chain=71,window=101)+
           present("DEVICE",2,session=58,epoch=2,chain=72,window=101))
        r=s1.host_witness(h)
        self.assertEqual(r["authenticated_metadata_samples"],2)
        self.assertEqual(len(r["candidate_session_epoch_transitions"]),1)
        t=r["candidate_session_epoch_transitions"][0]
        self.assertTrue(t["same_window_token_nonzero"])
        self.assertFalse(t["same_swapchain_token_nonzero"])
        self.assertFalse(t["genuine_reset_event_proven"])
        self.assertFalse(t["on_screen_continuity_proven"])
        self.assertNotIn("101",json.dumps(t))

    def test_9point7_s_pre_reset_client_gap_is_not_host_time_or_cause(self):
        c=(line("00.000","M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1")+
           line("00.010","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1 hr=0")+
           line("09.700","M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=2")+
           line("09.705","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2 hr=0")+
           line("09.900","M105_GAME_CLIENT_RESET_BLOCKED method=Reset draw_mode=0"))
        r=s1.analyze(c,present("SWAPCHAIN",1))
        self.assertEqual(r["client"]["return1_to_return2_ms"],9695)
        self.assertEqual(r["client"]["return1_to_enter2_ms"],9690)
        self.assertEqual(r["client"]["present1_enter_to_return_ms"],10)
        self.assertEqual(r["client"]["present2_enter_to_return_ms"],5)
        self.assertTrue(r["client"]["reset_blocked_after_return2"])
        self.assertFalse(r["client"]["delay_root_cause_proven"])
        self.assertFalse(r["client_host_clock_subtraction_allowed"])

    def test_slow_present_inside_and_midnight_unsigned_fail_closed(self):
        c=(line("00.000","M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=1")+
           line("09.700","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")+
           line("09.701","M105_GAME_CLIENT_SWAP_PRESENT_ENTER count=2")+
           line("09.705","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2"))
        r=s1.client_witness(c)
        self.assertEqual(r["present1_enter_to_return_ms"],9700)
        self.assertEqual(r["return1_to_enter2_ms"],1)
        undated=("[23:59:59.900] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\n"+
                 "[00:00:00.100] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n")
        self.assertIsNone(s1.client_witness(undated)["return1_to_return2_ms"])
        dated=("[2026-12-13 23:59:59.900] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\n"+
               "[2026-12-14 00:00:00.100] M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n")
        self.assertEqual(s1.client_witness(dated)["return1_to_return2_ms"],200)

    def test_duplicate_client_counter_and_missing_clock_rejected(self):
        c=(line("00.000","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")+
           line("00.200","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")+
           line("09.700","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2"))
        r=s1.client_witness(c)
        self.assertEqual(r["stage"],"DUPLICATE_CLIENT_PRESENT_COUNTER_AMBIGUOUS")
        self.assertIsNone(r["return1_to_return2_ms"])
        bare="M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1\nM105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2\n"
        self.assertIsNone(s1.client_witness(bare)["return1_to_return2_ms"])

    def test_zip_two_session_isolation_missing_and_no_private_paths(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"private_bundle.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("a-sensitive/bridge-client.log",
                           line("00.000","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")+
                           line("09.700","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2"))
                z.writestr("a-sensitive/bridge-host-x64.log",present("DEVICE",1))
                z.writestr("b-sensitive/bridge-client.log",
                           line("00.000","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")+
                           line("00.005","M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=2"))
                z.writestr("b-sensitive/bridge-host-x64.log",present("SWAPCHAIN",1))
            r=s1.analyze_zip(p)
            self.assertEqual(r["session_count"],2)
            self.assertEqual([e["client"]["return1_to_return2_ms"]
                              for e in r["sessions"]],[9700,5])
            self.assertFalse(r["cross_session_events_joined"])
            self.assertFalse(r["moving_pixels_independently_proven"])
            self.assertFalse(r["player_logs_or_private_paths_in_output"])
            self.assertNotIn("sensitive",json.dumps(r))
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("a/bridge-client.log","empty")
                z.writestr("b/bridge-host-x64.log",present("DEVICE",1))
            row=s1.analyze_zip(p)["sessions"]
            self.assertEqual(len(row),2)
            self.assertTrue(all(x["status"]=="MISSING_PAIRED_ORIGINAL_LOG" for x in row))

    def test_ninth_session_rejected_without_cross_pairing(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"many.zip"
            with zipfile.ZipFile(p,"w") as z:
                for n in range(9):
                    z.writestr(f"session_{n}/bridge-client.log",
                               "M105_GAME_CLIENT_SWAP_PRESENT_RETURN count=1")
            with self.assertRaisesRegex(ValueError,"too many original sessions"):
                s1.analyze_zip(p)

    def test_zip_traversal_duplicate_and_oversize_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"logs.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("../bridge-client.log","bad")
            with self.assertRaisesRegex(ValueError,"noncanonical"):
                s1.analyze_zip(p)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",UserWarning)
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("a/bridge-client.log","a")
                    z.writestr("a/bridge-client.log","b")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                s1.analyze_zip(p)
            with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
                z.writestr("a/bridge-client.log","a"*(s1.LIMIT+1))
            with self.assertRaisesRegex(ValueError,"oversized"):
                s1.analyze_zip(p)

if __name__=="__main__":
    unittest.main()

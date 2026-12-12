#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M91 fail-closed evidence tests: real M #53 reports, not fabricated logs."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"scripts/s4_m91_field_evidence.py"
INDEX=ROOT/"docs/IPC-3.0-S4-M91-EXISTING-EVIDENCE.json"
spec=importlib.util.spec_from_file_location("s4_m91_field_evidence",SOURCE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class OriginalM91FieldIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=m.parse_index(INDEX.read_bytes())

    def altered(self,action):
        d=copy.deepcopy(self.doc)
        action(d)
        return m.parse_index(m.dumped(d))

    def test_valid_exact_M_real_original_log_report_index(self):
        self.assertEqual(2,len(self.doc["observations"]))
        self.assertFalse(self.doc["extra_original_data_available_to_S4"])

    def test_matrix_C_and_C_v5_keeps_distinct_M90_sessions(self):
        result=m.matrix(self.doc)
        a,v=result["rows"]
        self.assertEqual("ldb-pscs-c53-host+1f5d9b3893edf05b",
                         a["build_id"])
        self.assertEqual(a["build_id"],v["build_id"])
        self.assertNotEqual(a["session_id"],v["session_id"])
        self.assertEqual(28590632,a["M75_Direct_total"])
        self.assertEqual(20198034,v["M75_Direct_total"])
        self.assertEqual(11194597,v["M80_v5_Host_session_direct_draws"])
        self.assertEqual(9003437,v["remaining_Direct_not_subtype_attributed"])
        self.assertEqual(28590632,a["remaining_Direct_not_subtype_attributed"])
        self.assertIsNone(a["confirmed_typed_v4_game_draws"])
        self.assertIsNone(v["confirmed_typed_v4_game_draws"])
        self.assertFalse(result["valid_A_C_Cv5_paired_performance_claim"])

    def test_historical_A_stays_unpaired_and_P99_null(self):
        d=m.matrix(self.doc)
        self.assertFalse(d["historical_reference"]["legal_to_pair_with_M90_C_or_v5"])
        self.assertIsNone(d["historical_reference"]["build_id"])
        self.assertFalse(d["M90_A_valid_raw_perf_record_available"])
        for row in d["rows"]:
            self.assertIsNone(row["real_display_P99_ms"])
            self.assertIsNone(row["real_display_1pct_low_fps"])
            self.assertIsNone(row["real_display_long_frames_per_min"])
            self.assertFalse(row["timing_eligible"])
            self.assertFalse(row["original_M91_perf_claim_admissible"])

    def test_M91_compatibility_risks_not_attributed_to_Direct(self):
        c,v=m.matrix(self.doc)["rows"]
        self.assertEqual("0xc0000005",
                         c["stability"]["game_C_exit_execute_AV"])
        self.assertIsNone(v["stability"]["game_C_exit_execute_AV"])
        self.assertEqual("0x8876086c",c["stability"]["game_DXT1_hresult"])
        self.assertEqual("0x8876086c",v["stability"]["game_DXT1_hresult"])
        self.assertIsNone(c["stability"]["AV_root_cause"])

    def test_pre_registration_A_A_then_ABBA_then_v5_increment(self):
        p=m.preregister(self.doc)
        self.assertEqual("ldb.s4.m97.pre-registered-same-source-game-protocol.v1",p["schema"])
        self.assertEqual(["noise","main","separate-v5-increment"],
                         [x["phase"] for x in p["order"]])
        self.assertEqual(["A","A"],p["order"][0]["positions"])
        self.assertEqual(["A","C+Shader-v5"],p["order"][1]["positions"])
        self.assertEqual(["C","C+Shader-v5"],p["order"][2]["positions"])
        self.assertFalse(p["original_presented_frame_data_exists_for_current_M90_pilot"])
        self.assertTrue(p["no_extra_independent_S4_install_or_game_test"])

    def test_route_total_corruption_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"route values"):
            self.altered(lambda d:d["observations"][0]["m75"].__setitem__(
                "executed_draws",12))

    def test_game_session_pid_collision_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"PID/GUID"):
            self.altered(lambda d:d["observations"][1].__setitem__(
                "client_pid",24888))

    def test_stealth_v5_enabled_on_C_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"profile"):
            self.altered(lambda d:d["observations"][0].__setitem__(
                "shader_v5",True))

    def test_v5_aggregate_beyond_true_host_direct_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"cannot exceed"):
            self.altered(lambda d:d["observations"][1]["m80_v5"].__setitem__(
                "direct_draws",30000000))

    def test_historical_A_improperly_rebranded_as_M90_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"historical A"):
            self.altered(lambda d:d["reference"].__setitem__(
                "build_id","ldb-pscs-c53-host+1f5d9b3893edf05b"))

    def test_M89_performance_not_included_in_M90_receipt(self):
        p=m.preregister(self.doc)
        self.assertTrue(p["do_not_build_or_test_M89_M93_M94_in_current_M97"])
        self.assertNotIn("single-variable-M92",[x["phase"] for x in p["order"]])
        self.assertNotIn("M89",p["already_observed_M90_pilots"])
        self.assertEqual("insufficient_evidence",p["current_user_game_perf_verdict"])

    def test_on_screen_FPS_rebranded_as_original_displayed_CSV_rejected(self):
        with self.assertRaisesRegex(m.InvalidM91,"on-screen approximate"):
            self.altered(lambda d:d["observations"][0].__setitem__(
                "actual_presented_csv","fabricated.csv"))

    def test_m85_diagnostic_turned_on_in_timed_source_refused(self):
        with self.assertRaisesRegex(m.InvalidM91,"profile"):
            self.altered(lambda d:d["observations"][0].__setitem__(
                "m85_typed",True))

    def test_corroborate_M88_fixture_cannot_masquerade_as_M90_game(self):
        with self.assertRaisesRegex(m.InvalidM91,"unknown original"):
            m.corroborate(self.doc,"00000000-0000-0000-0000-000000000000",b"M75_ROUTE_SESSION {}","C")

    def test_matrix_and_preregister_cli_safely_write_no_game_claim(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for command in ("matrix","preregister"):
                out=root/(command+".json")
                p=subprocess.run([sys.executable,str(SOURCE),command,
                    "--index",str(INDEX),"--out",str(out)],
                    capture_output=True,text=True,timeout=10)
                self.assertEqual(0,p.returncode,p.stderr)
                result=json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(m.RESULT if command=="matrix" else
                    "ldb.s4.m97.pre-registered-same-source-game-protocol.v1",
                    result["schema"])
                fail=subprocess.run([sys.executable,str(SOURCE),command,
                    "--index",str(INDEX),"--out",str(out)],
                    capture_output=True,text=True,timeout=10)
                self.assertEqual(2,fail.returncode)
                self.assertIn("overwrite",fail.stderr)

if __name__=="__main__":unittest.main()

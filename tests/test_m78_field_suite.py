#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 source-only ZIP and malformed-measurement negative fixture suite."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import m78_field_suite as m

class FieldSuiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.zip = self.root / "candidate.zip"
        self.files = {x: (x+"-frozen").encode() for x in m.REQUIRED}
        common = {"LDB_M75_SUMMARY":"1","LDB_M73_ROUTE_PROOF":"0",
                  "LDB_M74_TEXTURE_V4":"0"}
        profiles = {}
        for letter, name in m.MODES.items():
            profiles[name] = {"environment": {
                "LDB_C51_DXVK_RESOURCES":"0" if letter=="A" else "1",
                "LDB_C63_BUFFER_UPLOAD_V5":"1",
                "LDB_M74_TEXTURE_V4":"1" if letter=="C" else "0"
            }}
        self.modes = {"same_binaries_and_config_all_modes":True,
                      "common_environment":common,"profiles":profiles}
        self.build = {
            "milestone":"M77","source_sha":"f"*40,"gameplay_validated":False,
            "fps_gain_claim":False,"m75_bounded_host_route_attested_in_real_paired_fixture":True,
            "dxvk_sha256":m.digest(self.files["bin/.l4d2bridge/d3d9vk_x64.dll"]),
            "files_sha256":{x:m.digest(y) for x,y in self.files.items()}
        }
        self.mkzip()

    def mkzip(self):
        with zipfile.ZipFile(self.zip,"w") as z:
            for name,data in self.files.items():z.writestr(name,data)
            z.writestr("BUILD-INFO.json",json.dumps(self.build))
            z.writestr("M76-MODES.json",json.dumps(self.modes))
            z.writestr("M77-ROUTE-ATTESTATION.json",'{"fixture":true}')

    def prepare(self):
        suite = self.root / "suite"
        m.prepare(self.zip,suite)
        return suite

    def test_matched_three_modes_same_binaries_offline(self):
        suite=self.prepare()
        manifest=m.load_suite(suite)
        self.assertEqual({"A","B","C"},set(manifest["modes"]))
        self.assertEqual("not_integrated_in_M77",manifest["s2"]["actual_client_fr3"])
        self.assertIsNone(manifest["actual_scene_capture"])

    def test_reject_modified_binary(self):
        self.files[m.REQUIRED[0]]=b"modified"
        self.mkzip()
        with self.assertRaisesRegex(m.InvalidSuite,"mutated"):m.prepare(self.zip,self.root/"suite")

    def test_reject_missing_real_m75_provenance(self):
        self.build["m75_bounded_host_route_attested_in_real_paired_fixture"]=False
        self.mkzip()
        with self.assertRaisesRegex(m.InvalidSuite,"provenance"):m.prepare(self.zip,self.root/"suite")

    def test_reject_mode_drift_and_per_draw_text(self):
        self.modes["common_environment"]["LDB_M73_ROUTE_PROOF"]="1"
        self.mkzip()
        with self.assertRaisesRegex(m.InvalidSuite,"timing instrumentation"):m.prepare(self.zip,self.root/"suite")

    def test_reject_reused_suite_and_unsafe_run_id(self):
        suite=self.prepare()
        with self.assertRaisesRegex(m.InvalidSuite,"overwrite"):m.prepare(self.zip,suite)
        with self.assertRaisesRegex(m.InvalidSuite,"unsafe"):m.session_path(suite,"../escaped")

    def test_refuse_modified_candidate_after_plan(self):
        suite=self.prepare()
        with (suite/"candidate-m77.zip").open("ab") as f:f.write(b"changed")
        with self.assertRaisesRegex(m.InvalidSuite,"changed"):m.load_suite(suite)

    def test_no_archive_without_actual_host_and_display_capture(self):
        suite=self.prepare()
        with self.assertRaisesRegex(m.InvalidSuite,"no complete"):m.archive(suite,self.root/"evidence.zip")

    def test_non_windows_cannot_claim_real_game_launch(self):
        if sys.platform=="win32":self.skipTest("genuine Windows launch requires actual installed L4D2")
        suite=self.prepare()
        with self.assertRaisesRegex(m.InvalidSuite,"Windows"):m.launch(suite,"trial-a","A",self.root/"left4dead2.exe")

    def test_wrong_game_pid_and_absent_raw_evidence_fail_closed(self):
        suite=self.prepare()
        with self.assertRaisesRegex(m.InvalidSuite,"PID"):m.ingest(
            suite,"run-a","A",self.root/"missing.log",self.root/"missing.csv",self.root/"missing.json",0)
        with self.assertRaisesRegex(m.InvalidSuite,"original field evidence"):m.ingest(
            suite,"run-b","B",self.root/"missing.log",self.root/"missing.csv",self.root/"missing.json",123)

    def test_reject_forged_host_receipt_before_saving_any_original(self):
        suite=self.prepare()
        host=self.root/"fake.log";host.write_text("M75_ROUTE_SESSION {}")
        raw=self.root/"game.csv";raw.write_text("raw")
        marks=self.root/"marks.json";marks.write_text("{}")
        with self.assertRaises(Exception):
            m.ingest(suite,"run-c","C",host,raw,marks,123)
        self.assertFalse((suite/"runs"/"run-c"/"capture.json").exists())
        self.assertFalse((suite/"runs"/"run-c"/"host.log").exists())


    def test_invalid_display_retries_without_corrupting_original_field_run(self):
        suite=self.prepare()
        host=self.root/"host-real-format-fixture.log"
        receipt={
            "schema":"ldb.m75.host-route.v1",
            "source":"bounded_session_summary",
            "observer_mode":"summary","session_id":"fixture-session-01",
            "host_pid":777,"device_id":"0x44",
            "direct":0,"native_scalar":2,"generic_scalar":0,
            "executed_draws":2,"duplicate_uid_count":0,
            "different_device_draws":0,"reset_count":0,
            "reset_epochs":[0],"reset_overflow":False,
            "first_draw_uid":12,"last_draw_uid":13
        }
        host.write_text("M75_ROUTE_SESSION "+json.dumps(receipt))
        marks=self.root/"markers.json"
        marks.write_text(json.dumps({"empty_start_s":0,"off_start_s":70,
                                    "on_start_s":140,"end_s":210}))
        raw=self.root/"presentmon-source.csv"
        rows=[["left4dead2.exe","555","0xabc",t,"16.667","Application"]
              for t in ("1","71","141")]
        def save(metric):
            with raw.open("w",newline="") as fh:
                w=csv.writer(fh)
                w.writerow(["Application","ProcessID","SwapChainAddress",
                            "TimeInSeconds",metric,"FrameType"])
                w.writerows(rows)
        save("MsBetweenPresents")
        with self.assertRaisesRegex(ValueError,"displayed interval"):
            m.ingest(suite,"A1","A",host,raw,marks,555)
        evidence_dir=suite/"runs"/"A1"
        self.assertFalse((evidence_dir/"host.log").exists())
        self.assertFalse((evidence_dir/"capture.json").exists())
        save("DisplayedTime")
        captured=m.ingest(suite,"A1","A",host,raw,marks,555)
        self.assertFalse(captured["s1_route_and_v4_observed"])
        self.assertTrue(captured["s1_route_receipt_present_but_game_session_link_unverified"])
        self.assertTrue(captured["s4_original_display_imported"])
        archived=m.archive(suite,self.root/"real-format-only-evidence.zip")
        self.assertEqual(1,archived["s4_original_display_capture_count"])
        self.assertEqual(0,archived["s1_draw_route_capture_count"])
        self.assertEqual(1,archived["s1_unlinked_host_receipt_count"])
        self.assertEqual(0,archived["s2_fr3_instrumented_capture_count"])
        self.assertEqual(0,archived["s3_real_dxvk_stage_capture_count"])
        self.assertIsNone(captured["game_performance_improvement_percent"])

if __name__=="__main__":
    unittest.main()

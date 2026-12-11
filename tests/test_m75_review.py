#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75 pure-file refusal tests. Fake frames are never actual L4D2 evidence."""
import copy
import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

S=Path(__file__).resolve().parents[1]/"scripts"/"m75_review.py"
spec=importlib.util.spec_from_file_location("m75_review",S)
m75=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m75)

class ReviewCases(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.manifest={"schema":"ldb.m75.input.v1","plan_version":"2.0",
           "plan_sha":m75.PLAN_SHA,
           "primary_metric":"displayed_p99_and_gt50ms_per_minute",
           "expected_route_class":{"A":"scalar","B":"direct"},"runs":[]}
        for p in range(5):
            order=("A","B") if p%2==0 else ("B","A")
            for index,variant in enumerate(order,1):
                self.make_run(f"p{p+1}",index,variant,"treatment")
        for p in range(3):
            self.make_run(f"cal{p}",1,"A","calibration","off")
            self.make_run(f"cal{p}",2,"A","calibration","summary")
            self.make_run(f"noise{p}",1,"A","noise")
            self.make_run(f"noise{p}",2,"A","noise")

    def make_run(self,pair,pos,variant,purpose,observer="summary"):
        ident=f"{pair}_{pos}_{variant}_{purpose}"
        path=self.root/(ident+".csv")
        # Artificial 1.28 sec/phase test rows; always too short for confirmatory evidence.
        with path.open("w",newline="",encoding="utf-8") as f:
            writer=csv.writer(f)
            writer.writerow(["frame_id","section","frame_us"])
            n=0
            for scene in m75.SECTIONS:
                for i in range(16):
                    us=80000 if variant=="A" else 60000
                    writer.writerow([n,scene,us]); n+=1
        route={"source":"bounded_session_summary","direct":48 if variant=="B" else 0,
            "native_scalar":0 if variant=="B" else 48,"generic_scalar":0,
            "executed_draws":48,"duplicate_uid_count":0,"reset_epochs":[0,1]}
        self.manifest["runs"].append({
            "id":ident,"pair":pair,"position":pos,"variant":variant,
            "purpose":purpose,"capture_source":"presented_frame",
            "capture_tool":"TEST_FAKE_COLLECTOR","collector_version":"mock",
            "build_sha":("b"*40 if variant=="B" else "a"*40),
            "package_sha256":"a"*64,"conditions_sha256":"b"*64,
            "dxvk_sha256":"c"*64,"session_id":ident,"client_pid":111,
            "host_pid":222,"device_id":"mock-device","observer_mode":observer,
            "samples_csv":path.name,"sample_loss_reported":0,
            "api_wait":False,"per_draw_text_log":False,
            "same_scene_and_graphics":True,"route":route})

    def report(self):
        return m75.analyze(self.manifest,self.root)

    def test_5_pairs_3_observer_3_noise_cannot_be_fake_gameplay_proof(self):
        r=self.report()
        self.assertEqual(5,r["pair_count"])
        self.assertEqual("insufficient_evidence",r["verdict"])
        self.assertEqual(3,len(r["observer_overhead"]))
        self.assertEqual(3,len(r["same_version_noise"]))
        self.assertTrue(any("60 seconds" in why for why in r["reasons"]))
        self.assertTrue(r["run_receipts"][0]["sha256"])
        self.assertIn("independent measurement adjudication",m75.one_page(r))

    def test_reject_api_wait_and_per_draw_logging(self):
        for flag in ("api_wait","per_draw_text_log"):
            with self.subTest(flag=flag):
                self.manifest["runs"][0][flag]=True
                with self.assertRaisesRegex(m75.InvalidEvidence,"API Wait"):
                    self.report()
                self.manifest["runs"][0][flag]=False

    def test_capture_present_api_is_not_physical_presented_frames(self):
        self.manifest["runs"][0]["capture_source"]="present_api"
        r=self.report()
        self.assertTrue(any("Present API" in x for x in r["reasons"]))
        self.assertEqual("insufficient_evidence",r["verdict"])

    def test_real_route_must_match_mode_claim(self):
        self.manifest["runs"][1]["route"]["direct"]=0
        self.manifest["runs"][1]["route"]["native_scalar"]=48
        with self.assertRaisesRegex(m75.InvalidEvidence,"route"):
            self.report()

    def test_different_dxvk_invalidates_comparison(self):
        self.manifest["runs"][0]["dxvk_sha256"]="d"*64
        with self.assertRaisesRegex(m75.InvalidEvidence,"different workload"):
            self.report()

    def test_repeated_or_incomplete_uid_accounting_fails(self):
        self.manifest["runs"][0]["route"]["duplicate_uid_count"]=1
        with self.assertRaisesRegex(m75.InvalidEvidence,"Draws"):
            self.report()
        self.manifest["runs"][0]["route"]["duplicate_uid_count"]=0
        self.manifest["runs"][0]["route"]["executed_draws"]=49
        with self.assertRaisesRegex(m75.InvalidEvidence,"Draws"):
            self.report()

    def test_launch_order_violation_fails(self):
        self.manifest["runs"][0]["position"]=2
        with self.assertRaisesRegex(m75.InvalidEvidence,"positions"):
            self.report()

    def test_sample_gap_counts_loss(self):
        path=self.root/self.manifest["runs"][0]["samples_csv"]
        raw=path.read_text(encoding="utf-8")
        path.write_text(raw.replace("1,empty,", "3,empty,",1),
                        encoding="utf-8")
        with self.assertRaisesRegex(m75.InvalidEvidence,"out-of-order"):
            self.report()

    def test_ignored_collector_drop_is_rejected(self):
        self.manifest["runs"][0]["sample_loss_reported"]=15
        r=self.report()
        self.assertTrue(any("sample loss" in x for x in r["reasons"]))

    def test_invalid_plan_and_missing_observer_controls(self):
        self.manifest["plan_sha"]="0"*40
        with self.assertRaisesRegex(m75.InvalidEvidence,"SHA drift"):
            self.report()
        self.manifest["plan_sha"]=m75.PLAN_SHA
        self.manifest["runs"]=[x for x in self.manifest["runs"] if x["purpose"]=="treatment"]
        r=self.report()
        self.assertTrue(any("observer overhead" in x for x in r["reasons"]))

    def test_no_long_frame_baseline_is_not_30_percent_improvement(self):
        values=[16000.]*1000
        s=m75.summarize_phase(values)
        self.assertEqual(0,s["long_count"])
        self.assertIsNone(m75.reduction(0,0,"long"))
        self.assertFalse(s["confirmatory_duration"])

    def test_scene_sections_must_be_contiguous(self):
        path=self.root/self.manifest["runs"][0]["samples_csv"]
        lines=path.read_text(encoding="utf-8").splitlines()
        # preserve all other fields; wrong order
        lines[17]=lines[17].replace("off,","on,")
        path.write_text("\n".join(lines)+"\n",encoding="utf-8")
        with self.assertRaisesRegex(m75.InvalidEvidence,"scene order"):
            self.report()

if __name__=="__main__":
    unittest.main()

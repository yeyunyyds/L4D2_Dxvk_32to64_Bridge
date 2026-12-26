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

    def test_missing_original_display_collector_blocks_positive_review(self):
        r=self.report()
        self.assertTrue(any("original display-tracked collector" in
                            reason for reason in r["reasons"]))

    def test_original_presentmon_provenance_enters_m75_review(self):
        import sys
        spec2=importlib.util.spec_from_file_location(
            "m75_presentmon_import",S.with_name("m75_presentmon_import.py"))
        capture=importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(capture)
        raw=self.root/"real_format_original_presentmon.csv"
        marks=self.root/"real_scene_boundaries.json"
        derived=self.root/"derived_presentmon.csv"
        receipt=self.root/"original_presentmon_provenance.json"
        raw.write_text(
            "Application,ProcessID,SwapChainAddress,TimeInSeconds,"
            "DisplayedTime,MsBetweenPresents,EtwEventsLost,EtwBuffersLost,"
            "OverflowedPresents,FrameType\n"
            + "".join(
                "left4dead2.exe,111,0x123,"+str(time)+",80.0,1.0,0,0,0,Application\n"
                for time in (0,1,2,70,71,72,140,141,142)),encoding="utf-8")
        marks.write_text(json.dumps({
            "empty_start_s":0,"off_start_s":70,"on_start_s":140,"end_s":210}),
            encoding="utf-8")
        capture.convert(raw,marks,derived,receipt,111)
        run=self.manifest["runs"][0]
        run["capture_tool"]="PresentMon"
        run["samples_csv"]=derived.name
        run["presentmon_raw_csv"]=raw.name
        run["presentmon_provenance"]=receipt.name
        report=self.report()
        bound=next(x["display_provenance"] for x in report["run_receipts"]
                   if x["id"]==run["id"])
        self.assertEqual(111,bound["captured_game_pid"])
        self.assertTrue(bound["actual_collector_etw_zero_loss_verified"])
        self.assertEqual("DisplayedTime",bound["display_metric"])
        raw.write_text(raw.read_text(encoding="utf-8").replace(
            ",80.0,",",85.0,",1),encoding="utf-8")
        with self.assertRaisesRegex(m75.InvalidEvidence,"provenance invalid"):
            self.report()

    def attach_complete_presentmon_fixture(self, mixed_metric=False):
        spec2=importlib.util.spec_from_file_location(
            "m75_presentmon_import",S.with_name("m75_presentmon_import.py"))
        capture=importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(capture)
        marks=self.root/"all_scene_boundaries.json"
        marks.write_text(json.dumps({
            "empty_start_s":0,"off_start_s":70,"on_start_s":140,"end_s":210}),
            encoding="utf-8")
        for i,run in enumerate(self.manifest["runs"]):
            raw=self.root/("genuine_format_"+str(i)+".csv")
            derived=self.root/("original_display_"+str(i)+".csv")
            receipt=self.root/("presentmon_provenance_"+str(i)+".json")
            metric="MsBetweenDisplayChange" if mixed_metric and i==1 else "DisplayedTime"
            raw.write_text(
                "Application,ProcessID,SwapChainAddress,TimeInSeconds,"+
                metric+",EtwEventsLost,EtwBuffersLost,OverflowedPresents,FrameType\n"
                + "".join("left4dead2.exe,111,0x123,"+str(t)+
                          ",80.0,0,0,0,Application\n"
                          for t in (0,1,2,70,71,72,140,141,142)),
                encoding="utf-8")
            capture.convert(raw,marks,derived,receipt,111)
            run.update({"capture_tool":"PresentMon","collector_version":"2.3.0",
                        "samples_csv":derived.name,
                        "presentmon_raw_csv":raw.name,
                        "presentmon_provenance":receipt.name,
                        "sample_loss_reported":0})

    def test_mixed_display_residency_and_display_change_intervals_fail(self):
        self.attach_complete_presentmon_fixture(mixed_metric=True)
        report=self.report()
        self.assertTrue(any("mixed actual display interval semantics" in reason
                            for reason in report["reasons"]))
        self.assertEqual("insufficient_evidence",report["verdict"])

    def test_mixed_presentmon_versions_fail_even_with_same_column(self):
        self.attach_complete_presentmon_fixture()
        self.manifest["runs"][0]["collector_version"]="1.9.0"
        report=self.report()
        self.assertTrue(any("mixed PresentMon collector versions" in reason
                            for reason in report["reasons"]))

    def test_uniform_display_metric_provenance_avoids_mixing_rejection(self):
        self.attach_complete_presentmon_fixture()
        report=self.report()
        self.assertFalse(any("mixed actual display interval semantics" in reason
                             for reason in report["reasons"]))
        self.assertFalse(any("mixed PresentMon collector versions" in reason
                             for reason in report["reasons"]))
        self.assertEqual("insufficient_evidence",report["verdict"])

    def test_two_direct_modes_cannot_prove_texture_v4_usage(self):
        # The actual x64 Host M75 recorder groups DXVK-v3 and texture-v4
        # executed draws in ONE Direct bin.  A positive v4-v3 comparison
        # cannot be inferred from a self-declared profile switch.
        for run in self.manifest["runs"]:
            if run["variant"] == "A":
                run["route"]["direct"] = 48
                run["route"]["native_scalar"] = 0
        self.manifest["expected_route_class"] = {"A":"direct","B":"direct"}
        report = self.report()
        self.assertEqual("insufficient_evidence", report["verdict"])
        self.assertTrue(any("same coarse executed Host route class" in reason
                            for reason in report["reasons"]))

    def test_scalar_vs_direct_host_route_remains_distinguishable(self):
        report = self.report()
        self.assertEqual({"A":"scalar","B":"direct"}, report["observed_routes"])
        self.assertFalse(any("same coarse executed Host route class" in reason
                             for reason in report["reasons"]))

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

    def write_variant_frames(self,pair,variant,us):
        run=next(x for x in self.manifest["runs"] if
                 x["pair"]==pair and x["variant"]==variant and
                 x["purpose"]=="treatment")
        path=self.root/run["samples_csv"]
        lines=path.read_text(encoding="utf-8").splitlines()
        cells=[line.split(",") for line in lines]
        for row in cells[1:]:
            row[2]=str(us)
        path.write_text("\n".join(",".join(row) for row in cells)+"\n",encoding="utf-8")

    def test_exact_four_of_five_improved_is_eighty_percent(self):
        self.write_variant_frames("p5","B",90000)
        r=self.report()
        self.assertFalse(any("direction is unstable" in x for x in r["reasons"]))
        self.assertEqual(.8,r["minimum_improvement_direction_fraction"])
        self.assertEqual("insufficient_evidence",r["verdict"])

    def test_three_of_five_improved_fails_eighty_percent(self):
        self.write_variant_frames("p5","B",90000)
        self.write_variant_frames("p4","B",90000)
        r=self.report()
        self.assertTrue(any("direction is unstable" in x for x in r["reasons"]))

    def test_direct_route_fraction_drift_is_not_fair_comparison(self):
        run=next(x for x in self.manifest["runs"] if
                 x["purpose"]=="treatment" and x["variant"]=="B")
        run["route"]["direct"]=24
        run["route"]["native_scalar"]=24
        r=self.report()
        self.assertTrue(any("fractions drift" in x for x in r["reasons"]))
        self.assertGreater(r["within_mode_route_proportions"]["B"]["direct"]["spread"],.05)

    def test_m75_raw_host_log_corroborates_original_backend(self):
        run=self.manifest["runs"][0]
        host={"schema":"ldb.m75.host-route.v1",
              "source":"bounded_session_summary",
              "observer_mode":"summary",
              "session_id":run["session_id"],"host_pid":run["host_pid"],
              "device_id":run["device_id"],"direct":run["route"]["direct"],
              "native_scalar":run["route"]["native_scalar"],
              "generic_scalar":0,"executed_draws":48,
              "duplicate_uid_count":0,"different_device_draws":0,
              "reset_count":1,"reset_epochs":[0,1],
              "reset_overflow":False,
              "first_draw_uid":2,"last_draw_uid":105}
        logfile=self.root/"one_real_host_fixture.log"
        logfile.write_text("M75_ROUTE_SESSION "+json.dumps(host)+"\n",encoding="utf-8")
        run["host_log"]=logfile.name
        r=self.report()
        receipt=next(x["host_attestation"] for x in r["run_receipts"] if x["id"]==run["id"])
        self.assertEqual(48,receipt["executed_draws"])
        self.assertEqual("raw_m75_host_log",receipt["source"])
        host["direct"]+=1
        logfile.write_text("M75_ROUTE_SESSION "+json.dumps(host)+"\n",encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"totals"):
            self.report()

    def test_game_capture_without_reset_can_be_semantically_valid(self):
        self.manifest["runs"][0]["route"]["reset_epochs"]=[0]
        r=self.report()
        self.assertEqual([0],r["run_receipts"][0]["route"]["reset_epochs"])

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

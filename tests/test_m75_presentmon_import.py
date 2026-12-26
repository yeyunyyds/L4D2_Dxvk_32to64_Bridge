#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real-format PresentMon v1 and 2.x CSV synthetic refusal fixture tests.

No fabricated game footage, no actual FPS measurements; these only verify
safe parsing of independently documented display metrics/collector loss.
"""
import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]/"scripts"/"m75_presentmon_import.py"
spec=importlib.util.spec_from_file_location("m75_presentmon_import",SOURCE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

V2=("Application","ProcessID","SwapChainAddress",
    "TimeInSeconds","DisplayedTime","MsBetweenPresents",
    "EtwEventsLost","EtwBuffersLost","OverflowedPresents","FrameType","FrameId")
ROWS=[
    ("left4dead2.exe","111","0x123","0","16.667","1","0","0","0","Application","1"),
    ("left4dead2.exe","111","0x123","1","16.667","1","0","0","0","Application","2"),
    ("left4dead2.exe","111","0x123","69","16.667","1","0","0","0","Application","3"),
    ("left4dead2.exe","111","0x123","70","16.667","1","0","0","0","Application","4"),
    ("left4dead2.exe","111","0x123","71","16.667","1","0","0","0","Application","5"),
    ("left4dead2.exe","111","0x123","139","16.667","1","0","0","0","Application","6"),
    ("left4dead2.exe","111","0x123","140","16.667","1","0","0","0","Application","7"),
    ("left4dead2.exe","111","0x123","141","16.667","1","0","0","0","Application","8"),
    ("left4dead2.exe","111","0x123","209","16.667","1","0","0","0","Application","9"),
]

class StrictRealCSVOnly(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        self.raw=root/"real-format.csv"
        self.marks=root/"scene-events.json"
        self.result=root/"displayed-frames.csv"
        self.receipt=root/"source-provenance.json"
        self.marks.write_text(json.dumps({
            "empty_start_s":0,"off_start_s":70,
            "on_start_s":140,"end_s":210}),encoding="utf-8")
        self.headers=list(V2)
        self.rows=[list(r) for r in ROWS]
        self.write_raw()

    def write_raw(self):
        with self.raw.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f)
            w.writerow(self.headers)
            w.writerows(self.rows)

    def convert(self,**extra):
        self.write_raw()
        return m.convert(self.raw,self.marks,self.result,self.receipt,
                         extra.pop("process_id",111),**extra)

    def test_original_v2_display_duration_not_api_interval(self):
        r=self.convert()
        self.assertEqual("DisplayedTime",r["frame_metric"])
        self.assertEqual("displayed_screen_residency",r["metric_semantics"])
        self.assertTrue(r["NOT_present_api_interval"])
        self.assertTrue(r["etw_overflow_proven_zero"])
        self.assertIsNone(r["actual_game_frametime_gain_percent"])
        self.assertEqual(9,r["included_displayed_rows"])
        result=list(csv.DictReader(self.result.open(encoding="utf-8")))
        self.assertEqual([x["section"] for x in result],
                         ["empty"]*3+["off"]*3+["on"]*3)
        self.assertEqual({"frame_id":"1","section":"empty","frame_us":"16667"},result[0])
        self.assertEqual(64,len(r["input_original_sha256"]))
        self.assertEqual(64,len(r["output_m75_csv_sha256"]))

    def test_legacy_ms_between_display_change_only(self):
        pos=self.headers.index("DisplayedTime")
        self.headers[pos]="MsBetweenDisplayChange"
        self.rows[0][pos]="33.333"
        r=self.convert()
        self.assertEqual("MsBetweenDisplayChange",r["frame_metric"])
        with self.result.open(encoding="utf-8") as file:
            first=next(csv.DictReader(file))
        self.assertEqual("33333",first["frame_us"])

    def test_ms_between_presents_is_not_displayed_frame_time(self):
        pos=self.headers.index("DisplayedTime")
        self.headers.pop(pos)
        for row in self.rows:row.pop(pos)
        with self.assertRaisesRegex(m.InvalidCapture,"displayed interval"):
            self.convert()

    def test_frametime_only_must_not_be_called_displayed(self):
        self.headers[self.headers.index("DisplayedTime")]="FrameTime"
        with self.assertRaisesRegex(m.InvalidCapture,"displayed interval"):
            self.convert()

    def test_missing_or_undisplayed_row_preserves_sample_gap(self):
        idx=self.headers.index("DisplayedTime")
        self.rows[4][idx]="NA"
        r=self.convert()
        self.assertEqual(8,r["included_displayed_rows"])
        self.assertEqual(1,r["known_undisplayed_rows"])
        self.assertEqual(1,r["interior_frame_id_gaps"])
        self.assertEqual(0,r["sample_loss_reported_for_m75"])
        result=list(csv.DictReader(self.result.open(encoding="utf-8")))
        self.assertEqual([4,6],[int(x["frame_id"]) for x in result[3:5]])

    def test_v1_explicit_dropped_row_removed(self):
        self.headers.append("Dropped")
        self.rows=[x+["0"] for x in self.rows]
        self.rows[4][-1]="1"
        r=self.convert()
        self.assertEqual(8,r["included_displayed_rows"])
        self.assertEqual(1,r["known_undisplayed_rows"])

    def test_etw_events_lost_traces_are_rejected(self):
        idx=self.headers.index("EtwEventsLost")
        self.rows[5][idx]="1"
        with self.assertRaisesRegex(m.InvalidCapture,"lost ETW"):
            self.convert()

    def test_present_overflow_traces_rejected(self):
        idx=self.headers.index("OverflowedPresents")
        self.rows[6][idx]="2"
        with self.assertRaisesRegex(m.InvalidCapture,"lost ETW"):
            self.convert()

    def test_missing_etw_status_recorded_unknown_not_zero(self):
        ids=[self.headers.index(x) for x in ("EtwEventsLost","EtwBuffersLost","OverflowedPresents")]
        for index in sorted(ids,reverse=True):
            self.headers.pop(index)
            for row in self.rows:row.pop(index)
        r=self.convert()
        self.assertFalse(r["etw_overflow_proven_zero"])
        self.assertEqual(3,len(r["etw_overflow_missing_fields"]))

    def test_mixed_game_swapchains_fail_without_explicit_selection(self):
        idx=self.headers.index("SwapChainAddress")
        self.rows[4][idx]="0x456"
        with self.assertRaisesRegex(m.InvalidCapture,"multiple swapchains"):
            self.convert()

    def test_selection_of_target_swapchain_removes_other_process_rows(self):
        self.rows.append(["explorer.exe","112","0x999","140",
                          "1","10","0","0","0","Application","10"])
        r=self.convert(swapchain="0x123")
        self.assertEqual(9,r["included_displayed_rows"])
        self.assertEqual(1,r["other_process_rows_skipped"])

    def test_selected_process_pid_not_real_l4d2_is_rejected(self):
        self.rows[3][0]="another.exe"
        with self.assertRaisesRegex(m.InvalidCapture,"not actual L4D2"):
            self.convert()

    def test_wrong_pid_has_no_game_events(self):
        with self.assertRaisesRegex(m.InvalidCapture,"no original game"):
            self.convert(process_id=450)

    def test_frame_generation_frame_not_accepted(self):
        idx=self.headers.index("FrameType")
        self.rows[3][idx]="Intel XeSS-FG"
        with self.assertRaisesRegex(m.InvalidCapture,"frame-generation"):
            self.convert()

    def test_unordered_original_frame_timestamps_refused(self):
        idx=self.headers.index("TimeInSeconds")
        self.rows[4][idx]="70"
        self.rows[5][idx]="69"
        with self.assertRaisesRegex(m.InvalidCapture,"out of order"):
            self.convert()

    def test_source_frame_ids_reset_without_false_missing_samples(self):
        idx=self.headers.index("FrameId")
        self.rows[6][idx]="1"
        self.rows[7][idx]="2"
        self.rows[8][idx]="3"
        r=self.convert()
        self.assertEqual(1,r["native_frame_id_nonmonotonic_events"])
        result=list(csv.DictReader(self.result.open(encoding="utf-8")))
        self.assertEqual("7",result[6]["frame_id"])

    def test_missing_source_frame_id_is_not_faked(self):
        idx=self.headers.index("FrameId")
        self.headers.pop(idx)
        for row in self.rows:row.pop(idx)
        r=self.convert()
        self.assertFalse(r["source_native_frame_id_present"])
        self.assertEqual(9,r["included_displayed_rows"])

    def test_qpc_only_capture_requires_seconds_unit(self):
        idx=self.headers.index("TimeInSeconds")
        self.headers[idx]="TimeInQPC"
        with self.assertRaisesRegex(m.InvalidCapture,"ambiguous capture"):
            self.convert()

    def test_scene_less_than_70s_refused(self):
        self.marks.write_text(json.dumps({
            "empty_start_s":0,"off_start_s":40,
            "on_start_s":140,"end_s":210}),encoding="utf-8")
        with self.assertRaisesRegex(m.InvalidCapture,"70s"):
            self.convert()

    def test_existing_output_never_overwritten(self):
        self.result.write_text("important",encoding="utf-8")
        with self.assertRaisesRegex(m.InvalidCapture,"refuse to overwrite"):
            self.convert()
        self.assertEqual("important",self.result.read_text(encoding="utf-8"))

    def source_run(self):
        return {"capture_tool":"PresentMon","client_pid":111,
                "presentmon_raw_csv":self.raw.name,
                "presentmon_provenance":self.receipt.name,
                "samples_csv":self.result.name,
                "sample_loss_reported":0}

    def test_independent_review_binds_original_and_derived_sha(self):
        receipt=self.convert()
        proof=m.verify_against_original(self.source_run(),self.raw.parent)
        self.assertEqual(receipt["input_original_sha256"],proof["raw_source_sha256"])
        self.assertEqual(receipt["output_m75_csv_sha256"],
                         proof["derived_display_sha256"])
        self.assertTrue(proof["actual_collector_etw_zero_loss_verified"])

    def test_modified_original_presentmon_bytes_fail_provenance(self):
        self.convert()
        self.raw.write_text(self.raw.read_text(encoding="utf-8")+"falsified",encoding="utf-8")
        with self.assertRaisesRegex(m.InvalidCapture,"SHA mismatch"):
            m.verify_against_original(self.source_run(),self.raw.parent)

    def test_modified_derived_frametime_bytes_fail_provenance(self):
        self.convert()
        self.result.write_text(self.result.read_text(encoding="utf-8")
                               .replace("16667","20000",1),encoding="utf-8")
        with self.assertRaisesRegex(m.InvalidCapture,"SHA mismatch"):
            m.verify_against_original(self.source_run(),self.raw.parent)

    def test_wrong_host_client_pid_fails_provenance(self):
        self.convert()
        run=self.source_run()
        run["client_pid"]=666
        with self.assertRaisesRegex(m.InvalidCapture,"metadata"):
            m.verify_against_original(run,self.raw.parent)

    def test_collector_dropped_count_must_match_manifest(self):
        self.convert()
        run=self.source_run()
        run["sample_loss_reported"]=2
        with self.assertRaisesRegex(m.InvalidCapture,"loss report"):
            m.verify_against_original(run,self.raw.parent)

    def test_unrealistic_display_duration_rejected(self):
        idx=self.headers.index("DisplayedTime")
        self.rows[4][idx]="0"
        with self.assertRaisesRegex(m.InvalidCapture,"impossible displayed"):
            self.convert()

    def test_ambiguous_display_metrics_rejected(self):
        self.headers.append("MsBetweenDisplayChange")
        self.rows=[x+["16.0"] for x in self.rows]
        with self.assertRaisesRegex(m.InvalidCapture,"exactly one"):
            self.convert()

if __name__=="__main__":
    unittest.main()

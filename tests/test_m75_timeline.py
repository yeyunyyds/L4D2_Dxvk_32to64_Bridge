#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M75 fabricated timelines test refusal/overlap; not actual Host telemetry."""
import copy
import importlib.util
import unittest
from pathlib import Path

S=Path(__file__).resolve().parents[1]/"scripts"/"m75_timeline.py"
spec=importlib.util.spec_from_file_location("m75_timeline",S)
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

def fixture():
    return {
      "schema":"ldb.m75.timeline.input.v1",
      "api_wait":False, "per_draw_text_logging":False,
      "calibration":{},
      "frames":[{
        "session":"mock-s", "device":"mock-d", "frame":1, "epoch":0,
        "uid_start":10,"uid_end":30,
        "spans":[
          {"stage":"client_publish","begin_us":0,"end_us":10,"clock":"qpc"},
          {"stage":"host_consume","begin_us":5,"end_us":15,"clock":"qpc"},
          {"stage":"gpu_execution","begin_us":1,"end_us":7,"clock":"gpu"}],
        "milestones":{
          "client_published":{"time_us":0,"clock":"qpc"},
          "host_consumed":{"time_us":12,"clock":"qpc"},
          "gpu_completed":{"time_us":14,"clock":"gpu"},
          "displayed":{"time_us":18,"clock":"present"}
        }
      }]
    }

class Timeline(unittest.TestCase):
    def test_nested_cpu_spans_are_union_not_added(self):
        out=audit.audit(fixture())
        spans=out["frames"][0]["clock_spans"]["qpc"]
        self.assertEqual(15,spans["union_us"])
        self.assertEqual(5,spans["overlap_us"])
        self.assertEqual(20,spans["nested_sum_us"])
        self.assertEqual(5,spans["exclusive_us"]["client_publish"])
        self.assertEqual(5,spans["exclusive_us"]["host_consume"])
        self.assertTrue(out["overlapping_spans_are_not_summed"])

    def test_gpu_and_present_are_unknown_without_calibration(self):
        frame=audit.audit(fixture())["frames"][0]
        self.assertEqual(12,frame["aligned_stage_elapsed_us"]["publish_to_consume"])
        self.assertIsNone(frame["aligned_stage_elapsed_us"]["consume_to_gpu"])
        self.assertIsNone(frame["aligned_stage_elapsed_us"]["gpu_to_display"])
        self.assertIsNone(frame["aligned_submit_to_present_us"])

    def test_calibrated_gpu_and_present_give_monotonic_delays(self):
        obj=fixture()
        obj["calibration"]={"gpu":{"to":"qpc","scale":1,"offset_us":2,"verified":True},
                            "present":{"to":"qpc","scale":1,"offset_us":3,"verified":True}}
        frame=audit.audit(obj)["frames"][0]
        self.assertEqual(4,frame["aligned_stage_elapsed_us"]["consume_to_gpu"])
        self.assertEqual(5,frame["aligned_stage_elapsed_us"]["gpu_to_display"])
        self.assertEqual(21,frame["aligned_submit_to_present_us"])

    def test_unverified_clock_mapping_must_return_null(self):
        obj=fixture()
        obj["calibration"]={"gpu":{"to":"qpc","scale":1,"offset_us":2,"verified":False}}
        self.assertIsNone(audit.audit(obj)["frames"][0]["aligned_stage_elapsed_us"]["consume_to_gpu"])

    def test_reject_intrusive_api_wait_or_logs(self):
        for flag in ("api_wait","per_draw_text_logging"):
            obj=fixture()
            obj[flag]=True
            with self.assertRaisesRegex(audit.InvalidTimeline,"intrusive"):
                audit.audit(obj)

    def test_reject_backwards_timestamp_or_negative_scope(self):
        obj=fixture()
        obj["frames"][0]["spans"][0]["end_us"]=-1
        with self.assertRaisesRegex(audit.InvalidTimeline,"negative span"):
            audit.audit(obj)
        obj=fixture()
        obj["frames"][0]["milestones"]["host_consumed"]["time_us"]=-10
        with self.assertRaisesRegex(audit.InvalidTimeline,"backward"):
            audit.audit(obj)

    def test_reject_duplicate_frame_and_reset_epoch(self):
        obj=fixture()
        obj["frames"].append(copy.deepcopy(obj["frames"][0]))
        with self.assertRaisesRegex(audit.InvalidTimeline,"duplicate frame"):
            audit.audit(obj)

    def test_allow_separate_reset_epoch_with_same_frame_id(self):
        obj=fixture()
        f=copy.deepcopy(obj["frames"][0])
        f["epoch"]=1
        obj["frames"].append(f)
        self.assertEqual(2,audit.audit(obj)["frame_count"])

    def test_unknown_uid_range_can_be_null_not_guessed(self):
        obj=fixture()
        obj["frames"][0]["uid_start"]=None
        obj["frames"][0]["uid_end"]=None
        self.assertIsNone(audit.audit(obj)["frames"][0]["uid_end"])

    def test_reject_invalid_uid_range(self):
        obj=fixture()
        obj["frames"][0]["uid_start"]=40
        with self.assertRaisesRegex(audit.InvalidTimeline,"UID"):
            audit.audit(obj)

    def test_reject_unknown_stage_clock_and_bad_calibration(self):
        obj=fixture()
        obj["frames"][0]["spans"][0]["stage"]="guessed"
        with self.assertRaisesRegex(audit.InvalidTimeline,"invalid stage"):
            audit.audit(obj)
        obj=fixture()
        obj["calibration"]={"gpu":{"to":"qpc","scale":-1,"offset_us":0,"verified":True}}
        with self.assertRaisesRegex(audit.InvalidTimeline,"invalid clock scale"):
            audit.audit(obj)

    def test_disjoint_subspans_do_not_create_overlap(self):
        spans=[{"stage":"client_publish","begin_us":0,"end_us":5},
               {"stage":"host_consume","begin_us":5,"end_us":15}]
        result=audit.merged_intervals(spans)
        self.assertEqual(15,result["union_us"])
        self.assertEqual(0,result["overlap_us"])
        self.assertEqual(15,result["nested_sum_us"])

if __name__=="__main__":
    unittest.main()

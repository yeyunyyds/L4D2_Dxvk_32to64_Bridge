#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 offline measurement-classification regression; no game data."""
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from s1_direct_coverage import analyze, read_event


def records(events):
    return io.StringIO("".join(json.dumps(event)+"\n" for event in events))


def event(seq,opcode,frame=0,device="device-1",**details):
    return {"seq":seq,"frame":frame,"device":device,"opcode":opcode,**details}


class CoverageTests(unittest.TestCase):
    def test_v3_v4_v5_contiguous_barrier_and_observed_route(self):
        sample=[
            event(1,105),
            event(2,113),
            event(3,142),
            event(4,157),
            event(5,130,route="direct"),
            event(6,200,frame=1),
            event(7,105,frame=1),
            event(8,130,frame=1,route="native_scalar",
                  fallback_reason="stateblock_barrier",fallback_wall_ns=40)
        ]
        out=analyze(records(sample))
        self.assertEqual(out["records"],8)
        self.assertEqual(out["draws"],2)
        self.assertEqual(out["frames_or_device_epochs"],2)
        self.assertEqual(out["observed_draw_route_coverage"]["direct_draw_share"],.5)
        self.assertEqual(out["profiles"]["v3"]["opcode_eligible_records"],4)
        self.assertEqual(out["profiles"]["v4"]["opcode_eligible_records"],5)
        self.assertEqual(out["profiles"]["s1-v5"]["opcode_eligible_records"],7)
        self.assertEqual(out["profiles"]["s1-v5"]["run_record_length"]["max"],5)
        self.assertEqual(out["profiles"]["v3"]["run_record_length"]["max"],2)
        self.assertEqual(out["observed_scalar_fallbacks"]
                         ["stateblock_barrier"]["measured_wall_ns_median"],40)
        self.assertIsNone(out["profiles"]["s1-v5"]["measured_frametime_saved_ns"])

    def test_unsupported_drawup_patch_in_actual_draw_denominator(self):
        captured=[
            event(1,129,route="direct"),
            event(2,131,route="native_scalar",
                  fallback_reason="DrawPrimitiveUP_scalar"),
            event(3,132,route="generic_scalar"),
            event(4,163,route="generic_scalar"),
            event(5,164,route="generic_scalar"),
        ]
        out=analyze(records(captured))
        self.assertEqual(out["draws"],5)
        self.assertEqual(out["observed_draw_route_coverage"]["direct_draw_share"],.2)
        p=out["profiles"]["s1-v5"]
        self.assertEqual(p["total_d3d9_draw_calls"],5)
        self.assertEqual(p["supported_direct_draw_opcode_calls"],1)
        self.assertEqual(p["barriers_by_reason"]["DrawPrimitiveUP"],1)
        self.assertEqual(p["barriers_by_reason"]["DrawIndexedPrimitiveUP"],1)
        self.assertEqual(p["barriers_by_reason"]["DrawRectPatch"],1)
        self.assertEqual(p["barriers_by_reason"]["DrawTriPatch"],1)

    def test_impossible_direct_routes_are_rejected_not_counted(self):
        rejected=[
            event(1,131,route="direct"),
            event(1,132,route="direct"),
            event(1,163,route="direct"),
            event(1,164,route="direct"),
            event(1,105,route="direct"),
            event(1,129,route="direct",preflight_ok=False),
            event(1,130,route="direct",preflight_ok=False),
        ]
        for row in rejected:
            with self.subTest(row=row),self.assertRaisesRegex(
                    ValueError,"direct route incompatible"):
                analyze(records([row]))

    def test_unrouted_drawup_does_not_inflate_direct_share(self):
        out=analyze(records([event(1,129,route="direct"),event(2,131)]))
        self.assertEqual(out["draws"],2)
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])

    def test_missing_routes_and_cost_are_null(self):
        sample=[event(1,105),event(2,129)]
        out=analyze(records(sample))
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draws"])
        self.assertEqual(out["profiles"]["v3"]["run_record_length"]["max"],2)

    def test_partial_route_is_not_claimed_as_actual_coverage(self):
        sample=[event(1,129,route="direct"),event(2,130)]
        out=analyze(records(sample))
        self.assertFalse(out["observed_draw_route_coverage"]
                         ["all_draw_routes_supplied"])
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])

    def test_bad_sequence_and_bad_types_fail_closed(self):
        cases=[
            [event(1,105),event(1,130)],
            [event(3,105,device="x"),event(2,130,device="y")],
            [event(1,129,preflight_ok="true")],
            [event(1,129,route="fast")],
            [event(1,-1)],
            [event(1,65536)],
            [event(1,130,fallback_wall_ns=-1)]
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                analyze(records(case))

    def test_preflight_failure_blocks_supported_record(self):
        out=analyze(records([event(1,105),event(2,142,preflight_ok=False),
                             event(3,129)]))
        profile=out["profiles"]["s1-v5"]
        self.assertEqual(profile["barriers_by_reason"]["preflight_refused"],1)
        self.assertEqual(profile["run_record_length"]["max"],1)
        self.assertEqual(profile["eligible_records_without_draw"],1)

    def test_device_epoch_and_frame_are_run_boundaries(self):
        out=analyze(records([event(1,105,frame=0),event(2,129,frame=0),
              event(3,105,frame=0,device="device-2"),
              event(4,129,frame=0,device="device-2"),
              event(5,129,frame=1,device="device-2",epoch=1)]))
        profile=out["profiles"]["s1-v5"]
        self.assertEqual(profile["runs_with_draw"],3)
        self.assertEqual(profile["run_record_length"]["max"],2)

    def test_native_v5_range_limit_and_unknown_payload_are_distinct(self):
        sample=[
            event(1,105),
            event(2,142,constant_start=5,constant_count=14,
                  payload_bytes=232),
            event(3,130),
            event(4,142,constant_start=5,constant_count=15,
                  payload_bytes=248),
            event(5,142,constant_start=255,constant_count=2,
                  payload_bytes=40),
            event(6,157,constant_start=2,constant_count=1,
                  payload_bytes=12),
            event(7,157),
            event(8,129)
        ]
        out=analyze(records(sample))
        p=out["profiles"]["s1-v5"]
        self.assertEqual(p["barriers_by_reason"]
                         ["v5_constant_over_14_vectors"],1)
        self.assertEqual(p["barriers_by_reason"]
                         ["v5_constant_register_out_of_range"],1)
        self.assertEqual(p["barriers_by_reason"]
                         ["v5_constant_record_bytes_mismatch"],1)
        self.assertEqual(p["unknown_constant_payload_records"],1)
        self.assertEqual(p["opcode_eligible_records"],5)
        self.assertEqual(p["run_record_length"]["max"],3)
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])

    def test_unknown_native_payload_length_is_not_falsely_verified(self):
        sample=[
            event(1,142,constant_start=5,constant_count=14),
            event(2,130)
        ]
        out=analyze(records(sample))
        p=out["profiles"]["s1-v5"]
        self.assertEqual(p["unknown_constant_payload_records"],1)
        self.assertEqual(p["opcode_eligible_records"],2)
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])

    def test_constant_metadata_invalid_types_rejected(self):
        for case in (
            event(1,142,constant_start=-1),
            event(1,157,constant_count="14"),
            event(1,142,payload_bytes=0.5),
            event(1,113,texture_stage=True),
        ):
            with self.subTest(case=case),self.assertRaises(ValueError):
                analyze(records([case]))

    def test_native_128_record_limit_is_flagged_not_assumed_fallback(self):
        sample=[event(i,105) for i in range(1,131)]
        sample.append(event(131,129))
        out=analyze(records(sample))
        self.assertEqual(
            out["profiles"]["s1-v5"]["draws_with_over_128_record_prefix"],1)
        self.assertEqual(
            out["profiles"]["s1-v5"]["run_record_length"]["max"],131)

    def test_no_data_is_not_imputed_as_zero_perf(self):
        out=analyze(io.StringIO(""))
        self.assertIsNone(out["observed_draw_route_coverage"]["direct_draw_share"])
        self.assertIsNone(out["profiles"]["v3"]["opcode_eligible_record_share"])
        self.assertIsNone(out["profiles"]["v3"]["run_record_length"]["median"])


if __name__=="__main__":
    unittest.main(verbosity=2)

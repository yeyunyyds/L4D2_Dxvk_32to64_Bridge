# SPDX-License-Identifier: MIT
import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_fr3_parser",ROOT/"scripts/analyze_s2_fr3_client_log.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def sample(shift=0):
    v={}
    for key in module.FIELDS:
        # All counts nonnegative and monotonic; source family raw/skip/queued
        # are deliberately unrelated to prevent speculative subtraction.
        v[key]=shift+100
    return "2026-12-12T01:00:00 LDB S2 FR3 counts "+ " ".join(
      f"{k}={v[k]}" for k in module.FIELDS)


class S2FR3ParserTests(unittest.TestCase):
    def test_two_summaries_not_frame_time(self):
        a=module.analyze(sample(0)+"\n"+sample(65536)+"\n")
        self.assertEqual(a["summary_count"],2)
        self.assertEqual(a["delta_between_first_and_last"]["physical_bytes"],65536)
        self.assertTrue(a["counters_are_concurrent_not_synchronized_per_frame"])
        self.assertIsNone(a["game_fps"])
        self.assertIsNone(a["source_op"]["vsF"]["safeToSuppress"])
        self.assertEqual(a["provenance_status"],"unattested")

    def test_m78_paired_compiler_receipt_is_not_actual_game_session_attestation(self):
        paired={
          "variant":"pscs-native-c53-dxvk-shared-host",
          "m78_s2_fr3_compiled_flag":"LDB_PSCS_S2_READ_ONLY_AUDIT=1",
          "m78_s2_fr3_x86_client_only":True,
          "m78_s2_fr3_read_only":True,
          "gameplay_validated":False,
          "build_id":"m78-experimental-combined"
        }
        report=module.analyze(sample(),paired)
        self.assertEqual(
            report["provenance_status"],
            "paired-M78-source-receipt-present-compiler-and-session-unmatched")
        self.assertIsNone(report["game_fps"])
        for key,value in (("variant","release"),
                          ("m78_s2_fr3_x86_client_only",False),
                          ("m78_s2_fr3_compiled_flag","anything"),
                          ("gameplay_validated",True)):
            bad=dict(paired);bad[key]=value
            with self.subTest(field=key),self.assertRaises(ValueError):
                module.analyze(sample(),bad)

    def test_single_sample_delta_unknown(self):
        a=module.analyze(sample())
        self.assertIsNone(a["delta_between_first_and_last"])

    def test_missing_duplicate_bad_and_rollback_refused(self):
        source=sample()
        bad=[
            source.rsplit(" ",1)[0],
            source+" raw_vsF=21",
            source.replace("raw_vsF=100","raw_vsF=garbled"),
            source.replace("raw_vsF=100","raw_vsF=-1"),
            source.replace("raw_vsF=100","raw_vsF="+str(1<<64)),
            sample(400)+"\n"+sample(399),
            "unrelated log without source receipt"
        ]
        for row in bad:
            with self.subTest(row=row[:80]),self.assertRaises(ValueError):
                module.analyze(row)

    def test_receipt_strict_and_not_session_attested(self):
        receipt={
          "variant":"pscs-native-s2-fr3-readonly",
          "audit_compile_definition":"LDB_PSCS_S2_READ_ONLY_AUDIT=1",
          "audit_client_only":True,"audit_read_only":True,
          "audit_default_enabled":False,"gameplay_validated":False,
          "build_id":"dev-fr3-test"
        }
        a=module.analyze(sample(),receipt)
        self.assertEqual(a["provenance_status"],"receipt-present-not-log-session-matched")
        self.assertEqual(a["source_build_id"],"dev-fr3-test")
        for key,value in [
            ("variant","release"),
            ("audit_client_only",False),
            ("audit_default_enabled",True),
            ("gameplay_validated",True),
        ]:
            wrong=dict(receipt);wrong[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                module.analyze(sample(),wrong)


if __name__=="__main__":
    unittest.main()

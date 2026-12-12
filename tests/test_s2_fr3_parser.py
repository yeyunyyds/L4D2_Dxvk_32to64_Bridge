# SPDX-License-Identifier: MIT
import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_fr3_parser",ROOT/"scripts/analyze_s2_fr3_client_log.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def sample(shift=0, *, reason=2, uid=1234, device=7, pid=456,
           resets=0, presents=1):
    v={key:shift+100 for key in module.COUNTER_FIELDS}
    v.update(checkpoint_reason=reason, checkpoint_uid=uid,
             checkpoint_device=device, client_pid=pid,
             reset_commands_queued=resets,present_commands_queued=presents)
    return "2026-12-12T01:00:00 LDB S2 FR3 counts "+ " ".join(
      f"{k}={v[k]}" for k in module.FIELDS)


class S2FR3ParserTests(unittest.TestCase):
    def test_two_summaries_not_frame_time(self):
        a=module.analyze(sample(0,uid=0xfffffffe)+"\n"+
                         sample(65536,reason=3,uid=0,presents=256)+"\n")
        self.assertEqual(a["summary_count"],2)
        self.assertEqual(a["delta_between_first_and_last"]["physical_bytes"],65536)
        self.assertTrue(a["counters_are_concurrent_not_synchronized_per_frame"])
        self.assertIsNone(a["game_fps"])
        self.assertIsNone(a["source_op"]["vsF"]["safeToSuppress"])
        self.assertEqual(a["provenance_status"],"unattested")
        self.assertTrue(a["uid_may_wrap"])
        self.assertTrue(a["queued_presents_are_not_displayed_frames"])
        self.assertEqual(a["last_checkpoint"]["reason"],"periodic_queued_present")
        self.assertEqual(a["last_checkpoint"]["uid"],0)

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
            source.replace("checkpoint_reason=2","checkpoint_reason=9"),
            source.replace("client_pid=456","client_pid=0"),
            sample(reason=3,presents=255),
            sample(reason=4,resets=0),
            sample(0)+"\n"+sample(600,reason=3,presents=256,pid=999),
            sample(0)+"\n"+sample(400,reason=3,presents=256)+"\n"+sample(399,reason=4,presents=256,resets=1),
            sample(400)+"\n"+sample(399),
            "unrelated log without source receipt"
        ]
        for row in bad:
            with self.subTest(row=row[:80]),self.assertRaises(ValueError):
                module.analyze(row)

    def test_short_scene_emits_first_queued_present_without_setters(self):
        a=module.analyze(sample(-100,reason=2,uid=0xfffffffe,device=0,presents=1))
        self.assertEqual(a["last_cumulative"]["raw_vsF"],0)
        self.assertEqual(a["last_checkpoint"]["reason"],"first_queued_present")
        self.assertIsNone(a["delta_between_first_and_last"])
        self.assertIsNone(a["game_fps"])

    def test_reset_and_destroy_checkpoint_without_fake_host_success(self):
        a=module.analyze(
            sample(0)+"\n"+
            sample(1,reason=4,uid=0xffffffff,resets=1,presents=1)+"\n"+
            sample(2,reason=5,uid=0,resets=1,presents=1))
        self.assertEqual(a["last_checkpoint"]["reason"],"destroy_command_queued")
        self.assertEqual(a["last_checkpoint"]["uid"],0)
        self.assertTrue(a["reset_epoch_counts_queued_commands_not_host_success"])

    def test_complete_paired_m79_source_receipt(self):
        # The actual M79 one-package Bridge receipt is not the original
        # FR6 isolated-Client variant and must remain independently attested.
        receipt={
            "variant":"pscs-native-c53-dxvk-shared-host",
            "m78_s2_fr3_x86_client_only":True,
            "m78_s2_fr3_compiled_flag":"LDB_PSCS_S2_READ_ONLY_AUDIT=1",
            "m78_s2_fr3_read_only":True,
            "s2_fr6_ready_source_locked":True,
            "s2_fr6_client_log_post_unlock":True,
            "s2_fr6_client_bridge_conf_key":"client.s2Fr6Counters",
            "s2_fr6_client_runtime_default_on":False,
            "s2_fr6_client_source_sha256":"a"*64,
            "gameplay_validated":False,"build_id":"ldb-pscs-c53-host+matched"
        }
        report=module.analyze(sample(),receipt)
        self.assertEqual(report["source_build_id"],receipt["build_id"])
        self.assertIsNone(report["game_fps"])
        for field,value in (
            ("s2_fr6_client_runtime_default_on",True),
            ("s2_fr6_client_log_post_unlock",False),
            ("s2_fr6_client_source_sha256",""),
            ("m78_s2_fr3_x86_client_only",False),
        ):
            modified=dict(receipt);modified[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                module.analyze(sample(),modified)

    def test_receipt_strict_and_not_session_attested(self):
        receipt={
          "variant":"pscs-native-s2-fr3-readonly",
          "audit_compile_definition":"LDB_PSCS_S2_READ_ONLY_AUDIT=1",
          "audit_client_only":True,"audit_read_only":True,
          "audit_default_enabled":False,"gameplay_validated":False,
          "build_id":"dev-fr3-test",
          "fr4_checkpoint_schema_version":2,
          "summary_first_queued_present":True,
          "summary_every_queued_presents":256,
          "client_counters_runtime_opt_in":"LDB_S2_CLIENT_COUNTERS=1",
          "client_counters_runtime_default_enabled":False
        }
        a=module.analyze(sample(),receipt)
        self.assertEqual(a["provenance_status"],"receipt-present-not-log-session-matched")
        self.assertEqual(a["source_build_id"],"dev-fr3-test")
        for key,value in [
            ("variant","release"),
            ("audit_client_only",False),
            ("audit_default_enabled",True),
            ("gameplay_validated",True),
            ("fr4_checkpoint_schema_version",1),
            ("summary_first_queued_present",False),
            ("summary_every_queued_presents",0),
        ]:
            wrong=dict(receipt);wrong[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                module.analyze(sample(),wrong)


if __name__=="__main__":
    unittest.main()

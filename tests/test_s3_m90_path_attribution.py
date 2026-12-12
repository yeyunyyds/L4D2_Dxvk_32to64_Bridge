#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed source/log semantics regressions; no fabricated game FPS."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.s3_review_m90_paths import (
    C62_SHA, M79_SHA, EvidenceError, review_logs, session_token
)


def marker(label, data):
    return "2026-12-12 INFO " + label + json.dumps(data) + "\n"


def host_log(c63=True, s3=False, stage=True, up=True, reset=0):
    sid = "unit-test-m90-host"
    m75 = dict(schema="ldb.m75.host-route.v1", session_id=sid,
               host_pid=4010, device_id="9001", direct=8,
               native_scalar=0, generic_scalar=0, executed_draws=8,
               duplicate_uid_count=0, different_device_draws=0,
               reset_count=reset)
    m78 = dict(schema="ldb.m78.conf-profile.v1", session_id=sid,
               host_pid=4010, device_id="9001", config_profile="C",
               invalid_config=False, c63_upload_v5=True)
    m85 = dict(schema="ldb.m85.native-version.v1", session_id=sid,
               host_pid=4010, v3_pre=0, v3_post=0, v4_pre=8,
               v4_post=0, v5_pre=0, v5_post=0)
    lines = [marker("M75_ROUTE_SESSION ", m75),
             marker("M78_PROFILE_SESSION ", m78),
             marker("M85_NATIVE_RECEIVER_ROUTE_SESSION ", m85)]
    if c63:
        lines.append("C63_REAL_HOST_V5_UPLOAD_AGGREGATE_SUMMARY batches=0 updates=0 bytes=0 multi=0 singleton=0 max_batch=0 native_submit_ms=0.000000\n")
    if s3:
        for epoch in range(reset + 1):
            x = dict(schema="ldb.s3.dxvk261.host.v1",
                     upstream="official-dxvk-v2.6.1",
                     s1_c62_sha256=C62_SHA, s1_m79_manifest_sha256=M79_SHA,
                     host_session=session_token(sid), pid=4010,
                     device_epoch=epoch,
                     observer_stage_on=int(stage), observer_up_on=int(up),
                     discard_map_calls=2 if stage else 0,
                     discard_descriptor_bytes=2097152 if stage else 0,
                     staging_alloc_requests=0, staging_requested_bytes=0,
                     staging_checks=2 if stage else 0,
                     staging_texture_checks=0,
                     staging_buffer_checks=2 if stage else 0,
                     staging_other_checks=0,
                     soft_flush_requests=0, explicit_flush_requests=0,
                     fence_wait_calls=1 if stage else 0,
                     fence_wait_qpc_ticks=500 if stage else 0,
                     qpc_frequency=10000000,
                     up_draw_calls=1 if up else 0,
                     up_requested_bytes=60 if up else 0,
                     up_vb_bytes=60 if up else 0,
                     up_ib_bytes=0, swvp_up_calls=1 if up else 0)
            lines.append(marker("M84_S3_DXVK261_HOST ", x))
            reason = "quiescent_shutdown" if epoch == reset else "reset_completed_old_epoch"
            lines.append(f"M84_S3_CAPTURE reason={reason} epoch={epoch} result=0\n")
    return "".join(lines)


class TestM90S3ReadOnly(unittest.TestCase):
    def check(self, raw, **opts):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Host.log"
            path.write_text(raw, encoding="utf-8")
            return review_logs([path], **opts)

    def test_zero_c63_does_not_zero_other_paths(self):
        r = self.check(host_log(), expected_profile="C", expect_quiet=True)
        self.assertEqual(r["route"]["direct"], 8)
        self.assertEqual(r["c63"]["successful_batch_summary"]["batches"], 0)
        self.assertIsNone(r["dxvk261"]["bound_up_requests"]["up_draw_calls"])
        self.assertIsNone(r["dxvk261"]["original_fence_wait_ms_cumulative"])
        self.assertIsNone(r["missing_nested_cpu_times_ms"]["dxvk_apply"])
        self.assertIn("does NOT exclude", r["c63"]["zero_batches_scope"])

    def test_enabled_stage_and_up_are_separate_nested_costs(self):
        r = self.check(host_log(s3=True, reset=1), expected_profile="C")
        self.assertEqual(r["dxvk261"]["reset_epoch_count_seen"], 2)
        self.assertEqual(r["dxvk261"]["stage_requests"]["discard_map_calls"], 4)
        self.assertEqual(r["dxvk261"]["bound_up_requests"]["up_requested_bytes"], 120)
        self.assertAlmostEqual(r["dxvk261"]["original_fence_wait_ms_cumulative"], 0.1)
        self.assertTrue(r["dxvk261"]["original_fence_wait_ms_is_nested"])

    def test_disabled_stage_not_observed_zero(self):
        r = self.check(host_log(s3=True, stage=False, up=True))
        self.assertIsNone(r["dxvk261"]["stage_requests"]["staging_alloc_requests"])
        self.assertEqual(r["dxvk261"]["bound_up_requests"]["up_draw_calls"], 1)

    def test_c63_enabled_but_summary_missing_is_unknown(self):
        r = self.check(host_log(c63=False))
        self.assertIsNone(r["c63"]["successful_batch_summary"])
        self.assertTrue(any("C63 enabled" in x for x in r["unknowns"]))

    def test_wrong_dxvk_identity_rejected(self):
        raw = host_log(s3=True).replace(C62_SHA, "0" * 64)
        with self.assertRaisesRegex(EvidenceError, "mixed S1"):
            self.check(raw)

    def test_wrong_host_pid_rejected(self):
        raw = host_log(s3=True).replace('"pid": 4010', '"pid": 5500')
        with self.assertRaisesRegex(EvidenceError, "not same M75"):
            self.check(raw)

    def test_duplicate_epoch_rejected(self):
        raw = host_log(s3=True)
        extra = [line for line in raw.splitlines(True)
                 if "M84_S3_DXVK261_HOST " in line][0]
        with self.assertRaisesRegex(EvidenceError, "duplicate S3 epoch"):
            self.check(raw + extra)

    def test_per_draw_log_fails_m90_quiet_gate(self):
        with self.assertRaisesRegex(EvidenceError, "per-Draw M74"):
            self.check(host_log() +
                       "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED\n",
                       expect_quiet=True)

    def test_mixed_profile_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "differs"):
            self.check(host_log(), expected_profile="A")

    def test_m85_exceeding_direct_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "exceeds Direct"):
            self.check(host_log().replace('"v4_pre": 8', '"v4_pre": 10'))

    def test_missing_reset_epoch_cannot_be_falsely_summed(self):
        raw = host_log(s3=True, reset=1)
        raw = "\n".join(line for line in raw.split("\n")
                        if '"device_epoch": 1' not in line)
        r = self.check(raw)
        self.assertIsNone(r["dxvk261"]["stage_requests"]["discard_map_calls"])
        self.assertTrue(any("incomplete Reset" in s for s in r["unknowns"]))


if __name__ == "__main__":
    unittest.main()

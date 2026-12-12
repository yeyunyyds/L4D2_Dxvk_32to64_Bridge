import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("s3_m95_handoff", ROOT / "scripts" / "s3_m95_handoff.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    return json.loads((ROOT / "docs" / "IPC-3.0-S3-M95-FROZEN-M91-INDEX.json").read_text(encoding="utf-8"))


class Handoff(unittest.TestCase):
    def test_frozen_real_issue_index(self):
        r = m.build(fixture())
        self.assertEqual(r["comparison"]["verdict"], "INSUFFICIENT_EVIDENCE")
        self.assertFalse(r["comparison"]["same_workload_qualified"])
        self.assertIsNone(r["comparison"]["p99_improvement"])
        self.assertEqual(r["sessions"][0]["host_draw_routes"]["direct"], 28590632)
        self.assertEqual(r["sessions"][1]["m80_shader_v5_confirmed_direct"], 11194597)
        self.assertEqual(r["sessions"][1]["direct_subtype_unattributed"], 9003437)
        self.assertIsNone(r["sessions"][0]["executed_texture_v4_typed_count"])
        self.assertIsNone(r["sessions"][1]["original_dxvk_fence_wait_ms"])
        self.assertIsNone(r["sessions"][0]["completed_c63_v5_batches_from_index"])
        page = m.markdown(r)
        self.assertIn("9,003,437", page)
        self.assertIn("Host replay / preflight CPU | null | null", page)

    def reject(self, edit):
        data = fixture()
        edit(data)
        with self.assertRaises(m.FailClosed):
            m.build(data)

    def test_stale_s4_source(self):
        self.reject(lambda d: d["s3_snapshot_provenance"].update(source_blob_sha="not-real"))

    def test_wrong_schema(self):
        self.reject(lambda d: d.update(schema="other"))

    def test_duplicate_session(self):
        self.reject(lambda d: d["observations"][1].update(session_id=d["observations"][0]["session_id"]))

    def test_wrong_host_draw_sum(self):
        self.reject(lambda d: d["observations"][0]["m75"].update(direct=28590631))

    def test_v5_exceeds_direct(self):
        self.reject(lambda d: d["observations"][1]["m80_v5"].update(direct_draws=50000000))

    def test_logged_route_not_timing_eligible(self):
        self.reject(lambda d: d["observations"][1].update(m85_typed=True))

    def test_new_dxvk_probe_needs_reaudit(self):
        self.reject(lambda d: d["observations"][1].update(m84_s3=True))

    def test_new_display_requires_reaudit(self):
        self.reject(lambda d: d["observations"][1].update(actual_presented_csv="invented.csv"))

    def test_no_independent_raw_zip(self):
        self.reject(lambda d: d["observations"][0].update(original_host_sha256="x"*64))

    def test_hot_draw_logs(self):
        self.reject(lambda d: d["observations"][0].update(m74_hot_lines=1))

    def test_historical_A_stays_reference(self):
        self.reject(lambda d: d["reference"].update(session_id="fake-M90"))

    def test_duplicate_UID(self):
        self.reject(lambda d: d["observations"][0]["m75"].update(duplicate_uid_count=1))

    def test_no_boolean_counters(self):
        self.reject(lambda d: d["observations"][1]["m75"].update(direct=True))

    def test_v5_mode_must_be_on(self):
        self.reject(lambda d: d["observations"][1].update(shader_v5=False))

    def test_wrong_source_url(self):
        self.reject(lambda d: d["observations"][0].update(source_url="https://example.com"))

    def test_unknown_physical_display_stays_null(self):
        data = m.build(fixture())
        for row in data["sessions"]:
            for key in ("host_replay_thread_cpu_ms","dxvk_upload_staging_cpu_ms",
                        "gpu_execution_completion_ms","physically_displayed_p99_ms",
                        "long_frames_over_50ms_per_min","actual_device_behavior_flags"):
                self.assertIsNone(row[key], key)


if __name__ == "__main__":
    unittest.main()

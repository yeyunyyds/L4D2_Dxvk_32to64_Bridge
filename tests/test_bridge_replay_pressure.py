# SPDX-License-Identifier: MIT
"""Candidate 31: never confuse IPC/DXVK aggregate scopes with actual frame time."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze_bridge_replay_pressure import pressure


def metric(api, phase, calls, micros):
    return dict(api=api, metric=phase, calls=calls, total_us=float(micros),
                inclusive_us=float(micros))


def base():
    c = dict(role="client", pid=10, begin_tick_ms=1000, end_tick_ms=3000,
             queued_commands_delta=500, dropped_threads=0, rows=[])
    h = dict(role="host", pid=20, begin_tick_ms=1000, end_tick_ms=3000,
             queued_commands_delta=20, dropped_threads=0,
             host_buffer_uploads=[], rows=[
                metric("SwapChainPresent", "api", 10, 1000),
                metric("SwapChainPresent", "backend_call", 10, 800),
                metric("VertexUnlock", "api", 100, 10000),
                metric("VertexUnlock", "host_buffer_prepare", 100, 4000),
                metric("VertexUnlock", "host_buffer_copy", 100, 3000),
                metric("VertexUnlock", "backend_call", 200, 2000),
                metric("VertexUnlock", "unattributed", 100, 1000),
                metric("TextureBinding", "api", 20, 2000),
                metric("TextureBinding", "unattributed", 20, 2000),
                metric("DrawIndexedPrimitive", "api", 40, 5000),
                metric("DrawIndexedPrimitive", "backend_call", 40, 3200),
             ])
    return c, h


def upload(kind, calls, byte_count, b1, b2):
    return dict(kind=kind, calls=calls, declared_bytes=byte_count,
                b0=0, b1_64=b1, b65_256=b2, b257_1024=0,
                b1025_4096=0, b4097_65536=0, b65537_plus=0)


class PressureTests(unittest.TestCase):
    def test_normalizes_counts_and_measured_phases_not_actual_frames(self):
        c, h = base()
        h["host_buffer_uploads"] = [
            upload("vertex", 80, 5120, 80, 0),
            upload("vertex", 20, 1280, 20, 0),
            upload("index", 10, 2000, 0, 10),
        ]
        out = pressure(c, h)
        self.assertEqual(out["host_present_count"], 10)
        self.assertEqual(out["host_presents_per_second"], 5)
        self.assertEqual(out["host_categories"]["VertexUnlock"]["host_calls_per_present"], 10)
        self.assertEqual(out["host_categories"]["VertexUnlock"]["host_buffer_prepare_wall_us_per_present"], 400)
        self.assertEqual(out["host_categories"]["VertexUnlock"]["host_buffer_copy_wall_us_per_present"], 300)
        self.assertEqual(out["host_categories"]["DrawIndexedPrimitive"]["host_calls_per_present"], 4)
        self.assertIsNone(out["host_categories"]["TextureBinding"]["host_backend_scoped_wall_us_per_present"])
        self.assertEqual(out["host_successful_buffer_upload_histograms"]["vertex"]["declared_bytes_per_present"], 640)
        self.assertEqual(out["host_successful_buffer_upload_histograms"]["index"]["successful_calls_per_present"], 1)
        self.assertFalse(out["host_successful_buffer_upload_histograms"]["vertex"]["approximate_snapshots"])
        self.assertTrue(any("NOT verified displayed frames" in s for s in out["limitations"]))

    def test_host_receive_wait_and_client_waits_are_separate_wall_scopes(self):
        c, h = base()
        c["rows"] += [
            metric("QueryGetData", "server_response_wait", 30, 900),
            metric("Other", "command_queue_full_wait", 2, 600),
        ]
        c["metric_totals_us"] = {
            "server_response_wait": 900.0,
            "command_queue_full_wait": 600.0,
        }
        h["host_receive_wait_capable"] = True
        h["metric_totals_us"] = {"host_receive_wait": 5000.0}
        h["rows"].append(metric("Other", "host_receive_wait", 10, 5000))
        result = pressure(c, h)
        self.assertEqual(result["host_receive_wait"]["instrumentation"], "observed")
        self.assertEqual(result["host_receive_wait"]["summed_thread_wall_us_per_host_present"], 500)
        self.assertEqual(result["client_wait_paths"]["server_response_wait"]["summed_thread_wall_us_per_host_present"], 90)
        self.assertEqual(result["client_wait_paths"]["command_queue_full_wait"]["completed_scope_calls"], 2)
        self.assertTrue(any("never sum" in x for x in result["limitations"]))
        h["host_receive_wait_capable"] = False
        result = pressure(c, h)
        self.assertEqual(result["host_receive_wait"]["instrumentation"], "unavailable")
        self.assertIsNone(result["host_receive_wait"]["summed_thread_wall_us_per_host_present"])

    def test_legacy_histogram_absence_is_unknown(self):
        c, h = base()
        h["rows"] = [r for r in h["rows"] if r["metric"] not in ("host_buffer_prepare", "host_buffer_copy")]
        out = pressure(c, h)
        self.assertEqual(out["host_successful_buffer_upload_histograms"], {})
        self.assertFalse(out["host_buffer_histogram_available"])
        self.assertIsNone(out["host_categories"]["VertexUnlock"]["host_buffer_copy_wall_us_per_present"])

    def test_schema3_known_zero_is_not_missing_legacy_probe(self):
        c, h = base()
        h["host_buffer_histogram_capable"] = True
        out = pressure(c, h)
        self.assertEqual(out["host_buffer_histogram_status"], "measured_zero")
        self.assertTrue(out["host_buffer_histogram_available"])
        self.assertEqual(out["host_successful_buffer_upload_histograms"]["vertex"]["declared_bytes_per_present"], 0)
        self.assertEqual(out["host_successful_buffer_upload_histograms"]["index"]["successful_calls_per_present"], 0)
        h["host_buffer_histogram_capable"] = False
        legacy = pressure(c, h)
        self.assertEqual(legacy["host_buffer_histogram_status"], "unavailable")
        self.assertFalse(legacy["host_buffer_histogram_available"])

    def test_needs_host_presents_and_valid_roles(self):
        c, h = base()
        h["rows"] = [r for r in h["rows"] if r["api"] != "SwapChainPresent"]
        with self.assertRaisesRegex(ValueError, "No completed Host"):
            pressure(c, h)
        c, h = base()
        h["role"] = "client"
        with self.assertRaises(ValueError):
            pressure(c, h)

    def test_snapshot_inconsistency_and_unrecognized_kind(self):
        c, h = base()
        h["host_buffer_uploads"] = [upload("vertex", 10, 100, 9, 0)]
        out = pressure(c, h)
        self.assertTrue(out["host_successful_buffer_upload_histograms"]["vertex"]["approximate_snapshots"])
        self.assertTrue(any("approximate" in s for s in out["limitations"]))
        h["host_buffer_uploads"] = [upload("bogus", 10, 100, 10, 0)]
        with self.assertRaisesRegex(ValueError, "Unexpected buffer histogram"):
            pressure(c, h)


if __name__ == "__main__":
    unittest.main()

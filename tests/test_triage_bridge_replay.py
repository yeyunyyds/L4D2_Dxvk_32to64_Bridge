# SPDX-License-Identifier: MIT
"""Candidate34: prevent confident bottleneck classifications on sparse logs."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from triage_bridge_replay import summarize


def metric(api, name, calls, us):
    return {"api": api, "metric": name, "calls": calls,
            "total_us": float(us), "inclusive_us": float(us)}


def sample():
    c = {"role": "client", "pid": 100, "begin_tick_ms": 1000,
         "end_tick_ms": 3000, "queued_commands_delta": 30,
         "dropped_threads": 0, "rows": [], "metric_totals_us": {}}
    h = {"role": "host", "pid": 200, "begin_tick_ms": 1000,
         "end_tick_ms": 3000, "queued_commands_delta": 0,
         "dropped_threads": 0, "host_buffer_uploads": [],
         "host_buffer_histogram_capable": False,
         "host_receive_wait_capable": False, "metric_totals_us": {},
         "rows": [metric("SwapChainPresent", "api", 10, 200),
                  metric("TextureBinding", "api", 20, 180)]}
    return c, h


class ConservativeTriageTests(unittest.TestCase):
    def test_legacy_does_not_invent_gpu_or_copy_costs(self):
        c, h = sample()
        out = summarize(c, h)
        self.assertEqual(out["causal_root_cause"], "unproven")
        self.assertEqual(out["fps_gain_prediction"], "unavailable")
        self.assertEqual(out["host_upload_histogram_status"], "unavailable")
        self.assertEqual(out["host_receive_wait"]["instrumentation"], "unavailable")
        self.assertEqual(out["host_backend_coverage"]["TextureBinding"], "unknown")
        self.assertTrue(any("cannot treat missing bytes as zero" in x for x in out["missing_evidence"]))
        self.assertEqual(out["observed_signals"][0]["kind"],
                         "no_specific_pressure_signal_in_observed_window")

    def test_queue_and_reply_and_receive_are_independent_symptoms(self):
        c, h = sample()
        c["rows"] += [metric("Other", "command_queue_full_wait", 3, 700),
                      metric("QueryGetData", "server_response_wait", 5, 1100)]
        c["metric_totals_us"] = {"command_queue_full_wait": 700,
                                  "server_response_wait": 1100}
        h["rows"] += [metric("Other", "host_receive_wait", 20, 4500),
                      metric("TextureBinding", "backend_call", 20, 70),
                      metric("VertexUnlock", "api", 9, 100),
                      metric("VertexUnlock", "host_buffer_copy", 9, 30),
                      metric("VertexUnlock", "host_buffer_prepare", 9, 15)]
        h["metric_totals_us"] = {"host_receive_wait": 4500}
        h["host_receive_wait_capable"] = True
        h["host_buffer_histogram_capable"] = True
        out = summarize(c, h)
        names = [e["kind"] for e in out["observed_signals"]]
        self.assertIn("observed_client_bounded_queue_pressure", names)
        self.assertIn("observed_client_response_path_cost", names)
        self.assertIn("observed_host_receive_path_wall", names)
        self.assertEqual(out["host_receive_wait"]["summed_thread_wall_us_per_host_present"], 450)
        self.assertEqual(out["host_backend_coverage"]["TextureBinding"], "observed")
        self.assertEqual(out["host_buffer_phase_coverage"]["VertexUnlock"], "observed")
        self.assertEqual(out["host_upload_histogram_status"], "measured_zero")
        self.assertEqual(out["causal_root_cause"], "unproven")

    def test_no_present_is_refused(self):
        c, h = sample()
        h["rows"] = [metric("Other", "api", 10, 200)]
        with self.assertRaisesRegex(ValueError, "No completed Host"):
            summarize(c, h)

    def test_disjoint_windows_refused(self):
        c, h = sample()
        h["begin_tick_ms"] = 5000
        with self.assertRaisesRegex(ValueError, "No shared interval"):
            summarize(c, h)


if __name__ == "__main__":
    unittest.main()

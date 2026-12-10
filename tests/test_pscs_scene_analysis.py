# SPDX-License-Identifier: MIT
"""Pure-Python contract tests for offline C23 Client/Host scene analysis."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_api_wait
import analyze_pscs_scene


def snapshot(role, seq, tick, metrics, commands, pid):
    lines = [
        f"L4D2_API_WAIT_SUMMARY snapshot={seq} role={role} pid={pid} tick_ms={tick} "
        "frequency=1000000 commands=" + str(commands) + " dropped_threads=0 schema=2",
        f"L4D2_API_WAIT_THREAD snapshot={seq} tid=11 inflight=0"
    ]
    for name, calls, total in metrics:
        lines.append(
            f"L4D2_API_WAIT snapshot={seq} tid=11 api=DrawIndexedPrimitive "
            f"metric={name} calls={calls} total_us={total} inclusive_us={total} "
            f"max_us={total} ge_1ms=0 ge_5ms=0 ge_10ms=0 ge_50ms=0 ge_100ms=0"
        )
    return "\n".join(lines + [f"L4D2_API_WAIT_END snapshot={seq}"]) + "\n"


class SceneTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.client = Path(folder.name) / "client.log"
        self.host = Path(folder.name) / "host.log"
        self.client.write_text(
            snapshot("client", 1, 1000, [("api", 2, 100000), ("server_response_wait", 2, 10000)], 20, 11)
            + snapshot("client", 2, 2000, [("api", 8, 280000), ("server_response_wait", 4, 14000)], 60, 11),
            encoding="utf-8"
        )
        self.host.write_text(
            snapshot("host", 1, 1000, [("api", 2, 170000), ("backend_call", 2, 120000)], 2, 22)
            + snapshot("host", 2, 2000, [("api", 8, 430000), ("backend_call", 8, 300000)], 6, 22),
            encoding="utf-8"
        )

    def test_valid_interval_separates_native_host_backend_and_client_wait(self):
        client = analyze_api_wait.report(self.client, 1000, 2000)
        host = analyze_api_wait.report(self.host, 1000, 2000)
        report = analyze_pscs_scene.summarize(client, host, "empty")
        self.assertEqual(report["scene"], "empty")
        self.assertEqual(report["overlap_window_tick_ms"], [1000, 2000])
        self.assertEqual(report["client"]["queued_commands_per_second"], 40)
        self.assertEqual(report["client"]["metrics_thread_wall_ms"]["server_response_wait"], 4)
        self.assertEqual(report["host"]["metrics_thread_wall_ms"]["backend_call"], 180)
        self.assertEqual(report["host"]["top_apis"][0]["calls"], 6)
        self.assertEqual(report["host"]["top_apis"][0]["summed_thread_wall_ms"], 260)
        self.assertFalse(any("backend_call is zero" in note for note in report["warnings"]))

    def test_missing_backend_is_unknown_not_proven_zero(self):
        data = self.host.read_text().splitlines()
        self.host.write_text("\n".join(x for x in data if "metric=backend_call" not in x) + "\n")
        report = analyze_pscs_scene.summarize(
            analyze_api_wait.report(self.client), analyze_api_wait.report(self.host)
        )
        self.assertTrue(any("not proof" in note for note in report["warnings"]))

    def test_nonoverlap_and_role_swap_rejected(self):
        c = analyze_api_wait.report(self.client)
        h = analyze_api_wait.report(self.host)
        h["begin_tick_ms"] = 5000
        h["end_tick_ms"] = 6000
        with self.assertRaisesRegex(ValueError, "overlapping"):
            analyze_pscs_scene.summarize(c, h)
        h = analyze_api_wait.report(self.host)
        with self.assertRaisesRegex(ValueError, "roles"):
            analyze_pscs_scene.summarize(h, c)

    def test_truncated_snapshot_never_enters_window(self):
        with self.host.open("a", encoding="utf-8") as out:
            out.write(
                "L4D2_API_WAIT_SUMMARY snapshot=3 role=host pid=22 tick_ms=3000 "
                "frequency=1000000 commands=999 dropped_threads=0 schema=2\n"
            )
        result = analyze_api_wait.report(self.host)
        self.assertEqual(result["end_snapshot"], 2)


    def test_external_cpu_uses_only_complete_deltas_in_scene(self):
        sample = Path(self.client.parent) / "process.csv"
        fields = ("sample,tick_ms,utc,role,pid,status,cpu_seconds,cpu_cores,"
                  "working_set_bytes,private_bytes,handle_count,thread_count")
        rows = [fields]
        for i, tick in enumerate((1000, 1500, 2000, 2500, 3000)):
            for role, pid, core in (("client", 11, "0.50000"), ("host", 22, "1.25000")):
                rows.append(f"{i},{tick},2026-12-10T12:00:00Z,{role},{pid},ok,"
                            f"{i * 0.5},{'' if i == 0 else core},2048,1024,5,2")
        sample.write_text("\n".join(rows) + "\n", encoding="utf-8")
        result = analyze_pscs_scene.process_cpu_window(sample, 1000, 3000)
        self.assertEqual(result["roles"]["client"]["complete_cpu_deltas"], 4)
        self.assertEqual(result["roles"]["client"]["covered_seconds"], 2.0)
        self.assertEqual(result["roles"]["client"]["weighted_mean_cpu_cores"], 0.5)
        self.assertEqual(result["roles"]["host"]["weighted_mean_cpu_cores"], 1.25)
        self.assertEqual(result["roles"]["client"]["window_coverage_ratio"], 1.0)
        self.assertNotIn("Missing or partial CPU coverage for scene.", result["warnings"])

    def test_external_csv_rejects_cross_session_pid_and_nonmonotonic_tick(self):
        sample = Path(self.client.parent) / "process-bad.csv"
        header = "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes"
        rows = [header, "0,1000,client,11,ok,,100,200", "0,1000,host,22,ok,,100,200",
                "1,1500,client,12,ok,0.25,100,200", "1,1500,host,22,ok,0.25,100,200"]
        sample.write_text("\n".join(rows) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Mixed process PID"):
            analyze_pscs_scene.process_cpu_window(sample, 1000, 2000)
        sample.write_text("\n".join([header] + [x.replace("client,12", "client,11")
                        for x in rows[1:]] + ["2,1400,host,22,ok,0.25,100,200"]) + "\n",
                          encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Non-monotonic"):
            analyze_pscs_scene.process_cpu_window(sample, 1000, 2000)

    def test_external_cpu_reports_partial_coverage_without_guessing(self):
        sample = Path(self.client.parent) / "process-short.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes\n"
            "0,1000,client,11,ok,,100,200\n"
            "0,1000,host,22,ok,,100,200\n"
            "1,1500,client,11,ok,0.2,100,200\n"
            "1,1500,host,22,ok,0.3,100,200\n", encoding="utf-8")
        result = analyze_pscs_scene.process_cpu_window(sample, 1000, 5000)
        self.assertEqual(result["roles"]["client"]["window_coverage_ratio"], 0.125)
        self.assertIn("Missing or partial CPU coverage for scene.", result["warnings"])



if __name__ == "__main__":
    unittest.main()

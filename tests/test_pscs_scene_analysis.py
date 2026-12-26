# SPDX-License-Identifier: MIT
"""Pure-Python contract tests for offline C23 Client/Host scene analysis."""
from pathlib import Path
import contextlib
import io
import json
import sys
import tempfile
import unittest
from unittest import mock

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


    def test_external_capture_pid_must_match_both_api_logs(self):
        sample = Path(self.client.parent) / "pid-mismatch.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes\n"
            "0,1000,client,99,ok,,100,200\n"
            "0,1000,host,22,ok,,100,200\n"
            "1,2000,client,99,ok,0.1,100,200\n"
            "1,2000,host,22,ok,0.2,100,200\n",
            encoding="utf-8"
        )
        capture = analyze_pscs_scene.inspect_capture(sample)
        with self.assertRaisesRegex(ValueError, "PIDs do not match"):
            analyze_pscs_scene.verify_process_identity(
                analyze_api_wait.report(self.client),
                analyze_api_wait.report(self.host), capture
            )
        with mock.patch.object(sys, "argv", [
            "analyze_pscs_scene.py", "--client", str(self.client), "--host", str(self.host),
            "--process-csv", str(sample), "--begin-tick-ms", "1000", "--end-tick-ms", "2000"
        ]):
            with self.assertRaisesRegex(ValueError, "PIDs do not match"):
                analyze_pscs_scene.main()

    def test_auto_snapshot_window_full_cli_selects_overlap_and_reports_alignment(self):
        client = []
        host = []
        for i in range(1, 11):
            client.append(snapshot("client", i, i * 1000,
                                   [("api", i * 10, i * 10000)], i * 20, 11))
            host.append(snapshot("host", i, i * 1000 + 200,
                                 [("api", i * 10, i * 11000),
                                  ("backend_call", i * 10, i * 7000)], i * 3, 22))
        self.client.write_text("".join(client), encoding="utf-8")
        self.host.write_text("".join(host), encoding="utf-8")
        sample = Path(self.client.parent) / "automatic.csv"
        lines = ["sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes"]
        for i, tick in enumerate(range(1500, 10501, 1000)):
            for role, pid, cpu in (("client", 11, 0.4), ("host", 22, 0.7)):
                lines.append(f"{i},{tick},{role},{pid},ok,"
                             f"{'' if i == 0 else cpu},1000,2000")
        sample.write_text("\n".join(lines) + "\n", encoding="utf-8")
        stdout = io.StringIO()
        with mock.patch.object(sys, "argv", [
            "analyze_pscs_scene.py", "--client", str(self.client), "--host", str(self.host),
            "--process-csv", str(sample), "--window-from-process-csv", "--scene", "empty"
        ]):
            with contextlib.redirect_stdout(stdout):
                analyze_pscs_scene.main()
        result = json.loads(stdout.getvalue())
        self.assertEqual(result["window_selection"]["mode"], "capture_snapshots")
        self.assertEqual(result["window_selection"]["requested_tick_ms"], [2200, 10000])
        self.assertEqual(result["window_selection"]["capture_tick_ms"], [1500, 10500])
        self.assertEqual(result["window_selection"]["capture_pid_check"], "match")
        self.assertEqual(result["client"]["pid"], 11)
        self.assertEqual(result["host"]["pid"], 22)
        self.assertEqual(result["external_process_cpu"]["roles"]["host"]["pid"], 22)
        self.assertTrue(any("interval differs from shared intersection" in x
                            for x in result["warnings"]))

    def test_auto_rejects_capture_without_shared_complete_snapshots(self):
        sample = Path(self.client.parent) / "short-automatic.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status\n"
            "0,1200,client,11,ok\n"
            "0,1200,host,22,ok\n"
            "1,1800,client,11,ok\n"
            "1,1800,host,22,ok\n",
            encoding="utf-8"
        )
        capture = analyze_pscs_scene.inspect_capture(sample)
        with self.assertRaisesRegex(ValueError, "Not enough complete"):
            analyze_pscs_scene.auto_snapshot_window(self.client, self.host, capture)

    def test_auto_rejects_manual_ticks_and_wrong_pid(self):
        sample = Path(self.client.parent) / "badauto.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status\n"
            "0,1000,client,99,ok\n"
            "0,1000,host,22,ok\n"
            "1,2000,client,99,ok\n"
            "1,2000,host,22,ok\n",
            encoding="utf-8"
        )
        with mock.patch.object(sys, "argv", [
            "analyze_pscs_scene.py", "--client", str(self.client), "--host", str(self.host),
            "--process-csv", str(sample), "--window-from-process-csv",
            "--begin-tick-ms", "1000", "--end-tick-ms", "2000"
        ]):
            with self.assertRaises(SystemExit):
                analyze_pscs_scene.main()
        capture = analyze_pscs_scene.inspect_capture(sample)
        with self.assertRaisesRegex(ValueError, "PIDs do not match"):
            analyze_pscs_scene.auto_snapshot_window(self.client, self.host, capture)



    def test_external_focus_owner_flags_Alt_Tab_without_affecting_cpu_math(self):
        sample = Path(self.client.parent) / "focus.csv"
        header = "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes,foreground_pid,foreground_role"
        rows = [header]
        for i, tick in enumerate((1000, 1500, 2000, 2500, 3000, 3500)):
            owner = ("11", "client") if i in (0, 1) else ("999", "other")
            for role, pid, cores in (("client", 11, "0.4"), ("host", 22, "0.8")):
                rows.append(f"{i},{tick},{role},{pid},ok,{cores},100,200,{owner[0]},{owner[1]}")
        sample.write_text("\n".join(rows) + "\n", encoding="utf-8")
        result = analyze_pscs_scene.process_cpu_window(sample, 1000, 3500)
        self.assertTrue(result["roles"]["client"]["foreground_capture_available"])
        self.assertEqual(result["roles"]["host"]["foreground_game_samples"], 2)
        self.assertEqual(result["roles"]["client"]["foreground_other_samples"], 4)
        self.assertEqual(result["roles"]["client"]["foreground_game_fraction"], 0.333)
        self.assertEqual(result["roles"]["host"]["weighted_mean_cpu_cores"], 0.8)
        self.assertTrue(any("Alt-Tab" in warning for warning in result["warnings"]))

    def test_focus_accepts_host_presenter_and_legacy_csv(self):
        sample = Path(self.client.parent) / "focus-host.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes,foreground_pid,foreground_role\n"
            "0,1000,client,11,ok,,100,200,22,host\n"
            "0,1000,host,22,ok,,100,200,22,host\n"
            "1,1500,client,11,ok,0.3,100,200,22,host\n"
            "1,1500,host,22,ok,0.3,100,200,22,host\n",
            encoding="utf-8"
        )
        result = analyze_pscs_scene.process_cpu_window(sample, 1000, 1500)
        self.assertEqual(result["roles"]["client"]["foreground_game_fraction"], 1.0)
        self.assertFalse(any("Alt-Tab" in note for note in result["warnings"]))
        sample.write_text(
            "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes\n"
            "0,1000,client,11,ok,,100,200\n"
            "0,1000,host,22,ok,,100,200\n"
            "1,1500,client,11,ok,0.3,100,200\n"
            "1,1500,host,22,ok,0.3,100,200\n", encoding="utf-8"
        )
        result = analyze_pscs_scene.process_cpu_window(sample, 1000, 1500)
        self.assertFalse(result["roles"]["client"]["foreground_capture_available"])
        self.assertTrue(any("legacy CSV" in note for note in result["warnings"]))

    def test_reject_invalid_foreground_identity(self):
        sample = Path(self.client.parent) / "badfocus.csv"
        sample.write_text(
            "sample,tick_ms,role,pid,status,cpu_cores,private_bytes,working_set_bytes,foreground_pid,foreground_role\n"
            "0,1000,client,11,ok,,100,200,999,client\n"
            "0,1000,host,22,ok,,100,200,999,client\n"
            "1,1500,client,11,ok,0.3,100,200,999,client\n"
            "1,1500,host,22,ok,0.3,100,200,999,client\n",
            encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Foreground Client PID"):
            analyze_pscs_scene.process_cpu_window(sample, 1000, 1500)


if __name__ == "__main__":
    unittest.main()

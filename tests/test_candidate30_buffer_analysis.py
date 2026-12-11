# SPDX-License-Identifier: MIT
"""Candidate30 schema=3 Host byte histogram counter/delta and missing coverage."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_api_wait
from analyze_bridge_replay_costs import split


def snap(s, tick, bytes_, calls, partial=False):
    head = (f"L4D2_API_WAIT_SUMMARY snapshot={s} role=host pid=42 "
            f"tick_ms={tick} frequency=1000000 commands=0 dropped_threads=0 schema=3 host_buffer_probe=1\n")
    buffers = (f"L4D2_API_WAIT_BUFFER snapshot={s} tid=77 kind=vertex "
               f"calls={calls} declared_bytes={bytes_} b0=0 b1_64={calls} "
               f"b65_256=0 b257_1024=0 b1025_4096=0 "
               f"b4097_65536=0 b65537_plus=0\n")
    rows = (f"L4D2_API_WAIT snapshot={s} tid=77 api=VertexUnlock metric=api "
            f"calls={calls} total_us={calls*100} inclusive_us={calls*100} "
            f"max_us=100 ge_1ms=0 ge_5ms=0 ge_10ms=0 ge_50ms=0 ge_100ms=0\n"
            f"L4D2_API_WAIT snapshot={s} tid=77 api=VertexUnlock metric=host_buffer_prepare "
            f"calls={calls} total_us={calls*20} inclusive_us={calls*20} "
            f"max_us=20 ge_1ms=0 ge_5ms=0 ge_10ms=0 ge_50ms=0 ge_100ms=0\n"
            f"L4D2_API_WAIT snapshot={s} tid=77 api=VertexUnlock metric=host_buffer_copy "
            f"calls={calls} total_us={calls*30} inclusive_us={calls*30} "
            f"max_us=30 ge_1ms=0 ge_5ms=0 ge_10ms=0 ge_50ms=0 ge_100ms=0\n")
    return head + buffers + rows + ("" if partial else f"L4D2_API_WAIT_END snapshot={s}\n")


class Candidate30Tests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.p = Path(self.dir.name) / "host.log"
        self.p.write_text(snap(1, 1000, 128, 2) + snap(2, 2000, 512, 8) +
                          snap(3, 3000, 9999, 100, partial=True), encoding="utf-8")

    def test_uploaded_bytes_and_spans_delta(self):
        host = analyze_api_wait.report(self.p)
        self.assertEqual(host["end_snapshot"], 2)
        self.assertTrue(host["host_buffer_histogram_capable"])
        self.assertEqual(len(host["host_buffer_uploads"]), 1)
        upload = host["host_buffer_uploads"][0]
        self.assertEqual(upload["calls"], 6)
        self.assertEqual(upload["declared_bytes"], 384)
        self.assertEqual(upload["b1_64"], 6)
        client = dict(role="client", pid=1, begin_tick_ms=1000, end_tick_ms=2000,
                      queued_commands_delta=10, dropped_threads=0, rows=[])
        result = split(client, host)
        self.assertEqual(len(result["host_buffer_uploads"]), 1)
        row = next(row for row in result["rows"] if row["api"] == "VertexUnlock")
        self.assertEqual(row["host_buffer_prepare_wall_us"], 120)
        self.assertEqual(row["host_buffer_copy_wall_us"], 180)
        self.assertEqual(row["host_buffer_probe_instrumentation"], "observed")

    def test_decreasing_counter_fails_closed(self):
        self.p.write_text(snap(1, 1000, 100, 10) + snap(2, 2000, 50, 9))
        with self.assertRaises(ValueError):
            analyze_api_wait.report(self.p)

    def test_probe_header_cannot_change_mid_interval(self):
        self.p.write_text(snap(1, 1000, 0, 0) +
                          snap(2, 2000, 0, 0).replace("host_buffer_probe=1", "host_buffer_probe=0"))
        with self.assertRaisesRegex(ValueError, "schema/probe capability changed"):
            analyze_api_wait.report(self.p)

    def test_missing_histogram_in_legacy_log_is_valid(self):
        legacy = (snap(1, 1000, 128, 2) + snap(2, 2000, 512, 8)).replace(
            "L4D2_API_WAIT_BUFFER ", "IGNORED_BUFFER ")
        self.p.write_text(legacy.replace("schema=3 host_buffer_probe=1", "schema=2"))
        record = analyze_api_wait.report(self.p)
        self.assertEqual(record["host_buffer_uploads"], [])
        self.assertFalse(record["host_buffer_histogram_capable"])

if __name__ == "__main__":
    unittest.main()

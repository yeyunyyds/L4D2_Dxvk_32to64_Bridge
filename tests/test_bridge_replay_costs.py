# SPDX-License-Identifier: MIT
"""Offline attribution logic: aggregate, validate and label missing instrumentation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze_bridge_replay_costs import split


def report(role, begin=1000, end=3000, pid=10):
    return dict(role=role, begin_tick_ms=begin, end_tick_ms=end,
                pid=pid, queued_commands_delta=55, dropped_threads=0, rows=[])


def metric(api, name, calls, us):
    return dict(api=api, metric=name, calls=calls, total_us=float(us),
                inclusive_us=float(us))


class AttributionTests(unittest.TestCase):
    def test_backend_and_unattributed_are_disjoint_in_report(self):
        c, h = report("client"), report("host", pid=20)
        c["rows"] = [metric("VertexUnlock", "api", 10, 90),
                     metric("VertexUnlock", "ipc_submit", 10, 40)]
        h["rows"] = [metric("VertexUnlock", "api", 7, 100),
                     metric("VertexUnlock", "api", 3, 50),
                     metric("VertexUnlock", "backend_call", 20, 25),
                     metric("VertexUnlock", "unattributed", 10, 125)]
        out = split(c, h)
        row = out["rows"][0]
        self.assertEqual(row["host_completed_calls"], 10)
        self.assertAlmostEqual(row["host_unattributed_fraction"], 125 / 150, places=4)
        self.assertEqual(row["host_backend_scope_calls"], 20)
        self.assertEqual(row["client_submit_exclusive_us"], 40)
        self.assertEqual(out["client"]["queued_commands"], 55)

    def test_no_backend_span_is_unknown_not_zero_dxvk(self):
        c, h = report("client"), report("host", pid=20)
        h["rows"] = [metric("TextureBinding", "api", 9, 77),
                     metric("TextureBinding", "unattributed", 9, 77)]
        row = split(c, h)["rows"][0]
        self.assertEqual(row["host_backend_instrumentation"], "unknown")
        self.assertEqual(row["host_backend_scoped_wall_us"], 0)
        self.assertEqual(row["host_unattributed_fraction"], 1.0)

    def test_wrong_role_and_disjoint_boundaries_refused(self):
        with self.assertRaises(ValueError):
            split(report("host"), report("host"))
        with self.assertRaises(ValueError):
            split(report("client", 1000, 2000), report("host", 2000, 3000))

    def test_filter_and_boundary_warning(self):
        c, h = report("client"), report("host", 4000, 6000)
        c["rows"] = [metric("VertexUnlock", "api", 2, 10)]
        h["rows"] = [metric("VertexUnlock", "api", 2, 20)]
        with self.assertRaises(ValueError):
            split(c, h, ["VertexUnlock"])
        h["begin_tick_ms"] = 2500
        out = split(c, h, ["VertexUnlock"])
        self.assertEqual(len(out["rows"]), 1)
        self.assertTrue(any("boundaries differ" in s for s in out["limits"]))

if __name__ == "__main__":
    unittest.main()

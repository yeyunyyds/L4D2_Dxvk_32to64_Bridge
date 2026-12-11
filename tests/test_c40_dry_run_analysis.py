#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C40 parser and no-performance-claim regression tests."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "c40", Path(__file__).resolve().parents[1] / "scripts/analyze_c39_dry_run.py")
c40 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c40)


def line(**changes):
    values = {
        "attempts": 100, "successful": 99, "failed": 1,
        "render_state": 80, "same": 15, "changed": 10,
        "uid_gaps": 3, "draw": 10, "other": 9, "capacity": 0,
        "device_changes": 0, "all_responses": 0, "redundant_switch": 0,
    }
    values.update(changes)
    return "[client] LDB C39 native dry-run " + " ".join(f"{key}={v}" for key, v in values.items())


class ReadoutTest(unittest.TestCase):
    def setUp(self):
        self.early = line()
        self.late = line(
            attempts=300, successful=297, failed=3,
            render_state=242, same=35, changed=23,
            uid_gaps=9, draw=30, other=25,
            capacity=2, device_changes=1)

    def test_deltas_and_no_suppression(self):
        out = c40.analyze(self.early + "\nnoise\n" + self.late)
        self.assertEqual(out["native_submissions_in_window"], 200)
        self.assertEqual(out["counts"]["render_state"], 162)
        self.assertEqual(out["counts"]["same"], 20)
        self.assertEqual(out["counts"]["changed"], 13)
        self.assertAlmostEqual(out["observed_window_local_repetition_fraction"], 33 / 162)
        self.assertEqual(out["commands_authorized_to_suppress"], 0)
        self.assertFalse(out["safe_elimination_proven"])
        self.assertFalse(out["effective_options"]["sendAllServerResponses"])

    def test_reply_policy_never_grants_suppression(self):
        a = line(all_responses=1)
        b = line(attempts=300,successful=297,failed=3,
                 render_state=242,same=35,changed=23,uid_gaps=9,
                 draw=30,other=25,capacity=2,device_changes=1,
                 all_responses=1)
        out = c40.analyze(a + "\n" + b)
        self.assertIn("prohibited", out["reply_policy_interpretation"])
        self.assertFalse(out["safe_elimination_proven"])

    def test_fails_closed(self):
        cases = [
            self.early,
            self.early + "\n" + self.early,
            self.early + "\n" + line(attempts=3,successful=2,failed=1,
                                       render_state=1,same=0,changed=0,
                                       draw=1,other=0),
            self.early + "\n" + line(all_responses=1),
            self.early + "\n" + line(successful=105),
            self.early + "\n" + self.late.replace(" redundant_switch=0", ""),
        ]
        for source in cases:
            with self.subTest(source=source[-90:]):
                with self.assertRaises(ValueError):
                    c40.analyze(source)

    def test_zero_render_state(self):
        a = line(render_state=0,same=0,changed=0,draw=60,other=39)
        b = line(attempts=300,successful=297,failed=3,
                 render_state=0,same=0,changed=0,draw=180,other=117,
                 uid_gaps=9,capacity=0,device_changes=0)
        out = c40.analyze(a+"\n"+b)
        self.assertIsNone(out["observed_window_local_repetition_fraction"])


if __name__ == "__main__":
    unittest.main()

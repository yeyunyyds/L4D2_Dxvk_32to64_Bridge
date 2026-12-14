# SPDX-License-Identifier: MIT
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("ipc1_s3_watchdog",ROOT/"scripts/ipc1_s3_watchdog.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class WatchdogNegativeCases(unittest.TestCase):
    def test_normal_child_exit_needs_real_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"normal.json"
            code=mod.run([sys.executable,"-c","print('IPC1 S3 simple child')"],
                         4,p)
            self.assertEqual(code,0)
            e=json.loads(p.read_text())
            self.assertEqual(e["verdict"],"CLEAN_EXIT_NEEDS_TRACE_VERIFICATION")
            self.assertFalse(e["timeout_observed"])
            self.assertEqual(e["child_exit_code"],0)
    def test_nonzero_exit_not_silently_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"bad.json"
            code=mod.run([sys.executable,"-c","import sys;sys.exit(7)"],4,p)
            self.assertEqual(code,1)
            self.assertEqual(json.loads(p.read_text())["verdict"],"CHILD_NONZERO_EXIT")
    def test_expected_hang_is_negative_not_performance_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"hang.json"
            code=mod.run([sys.executable,"-c","import time;time.sleep(10)"],
                         .25,p,expected_timeout=True)
            self.assertEqual(code,0)
            e=json.loads(p.read_text())
            self.assertEqual(e["verdict"],"EXPECTED_TIMEOUT_NEGATIVE_NOT_BENCHMARK_SUCCESS")
            self.assertTrue(e["tree_killed"])
            self.assertTrue(e["timeout_observed"])
            self.assertLess(e["elapsed_ms"],6000)
    def test_unexpected_hang_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"deadlock.json"
            code=mod.run([sys.executable,"-c","import time;time.sleep(10)"],
                         .25,p)
            self.assertEqual(code,124)
            self.assertEqual(json.loads(p.read_text())["verdict"],"TIMEOUT_FAILURE")
    def test_expected_hang_that_finishes_is_not_expected_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"early.json"
            code=mod.run([sys.executable,"-c","print('early')"],
                         4,p,expected_timeout=True)
            self.assertEqual(code,1)
            self.assertEqual(json.loads(p.read_text())["verdict"],
                             "UNEXPECTED_EXIT_BEFORE_TIMEOUT")
if __name__=="__main__":unittest.main()

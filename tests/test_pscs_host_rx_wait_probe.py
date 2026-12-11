# SPDX-License-Identifier: MIT
"""Candidate33 Host receiver wait instrumentation source invariants."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_pscs_host_rx_wait_probe import instrument


HEADER = '''
enum Metric { HostBufferPrepare, HostBufferCopy, Count };
const char* names[] = { "host_buffer_prepare", "host_buffer_copy" };
const char* schema = "schema=3 render_classification=1 host_buffer_probe=1";
'''
SERVER = '''
while (!done && DeviceBridge::waitForCommand() == Result::Success) {
  doWork();
}
'''


class HostRxProbeTests(unittest.TestCase):
    def test_one_call_and_no_wait_policy_change(self):
        h, s = instrument(HEADER, SERVER)
        self.assertIn("HostReceiveWait, Count", h)
        self.assertIn('"host_receive_wait"', h)
        self.assertIn("host_rx_wait_probe=1", h)
        self.assertEqual(s.count("DeviceBridge::waitForCommand()"), 1)
        self.assertEqual(s.count("Metric::HostReceiveWait"), 1)
        self.assertIn("return DeviceBridge::waitForCommand();", s)
        self.assertIn("}()) == Result::Success)", s)
        self.assertIn("doWork();", s)

    def test_prevents_double_instrumentation(self):
        header, server = instrument(HEADER, SERVER)
        with self.assertRaises(RuntimeError):
            instrument(header, server)

    def test_refuses_changed_wait_callsite(self):
        with self.assertRaisesRegex(RuntimeError, "seam mismatch"):
            instrument(HEADER, SERVER.replace("waitForCommand()", "waitForOneCommand()"))

    def test_refuses_changed_metric_contract(self):
        with self.assertRaisesRegex(RuntimeError, "seam mismatch"):
            instrument(HEADER.replace("HostBufferCopy, Count", "HostBufferCopy, Unknown, Count"), SERVER)


if __name__ == "__main__":
    unittest.main()

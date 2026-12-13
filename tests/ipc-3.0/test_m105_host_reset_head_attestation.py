# SPDX-License-Identifier: MIT
"""P0 original C53 Host Reset head proof: source-only regression gate.

This is NOT a positive game Reset, native Host execution, or displayed-frame proof.
It checks the real original Host source staging template, not a duplicate queue.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "scripts/prepare_m105_original_create_device_runtime.py"


class OriginalHostResetHeadAttestation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = STAGE.read_text(encoding="utf-8")

    def test_true_original_fifo_head_is_not_an_authorization_constant(self):
        source = self.script
        self.assertEqual(source.count("m105Owner.receiveOriginalResetDrain("), 1)
        self.assertIn("uint32_t(currentUID),m105ResetSource,m105StopObserved,", source)
        self.assertNotIn("uint32_t(currentUID),m105ResetSource,true,", source)
        self.assertLess(
            source.index("m105HostSeesOriginalResetStop("),
            source.index("m105Owner.receiveOriginalResetDrain("),
        )
        self.assertIn("m105ResetFrame &&", source)

    def test_producer_stop_and_physical_loan_frontiers_are_distinct(self):
        source = self.script
        self.assertIn("m105StopObserved=m105ResetFrame &&", source)
        self.assertIn("m105OriginalResetStopAndLoansStable(", source)
        self.assertIn("m105LoansReturned=m105StopObserved &&", source)
        self.assertLess(
            source.index("m105HostSeesOriginalResetStop("),
            source.index("m105OriginalResetStopAndLoansStable("),
        )
        self.assertIn("m105ResetPositiveGateEnabled && m105StopObserved,", source)
        self.assertIn("m105LoansReturned,m105ResetAck", source)

    def test_no_implicit_positive_ack_or_second_owner(self):
        source = self.script
        self.assertEqual(
            source.count('case static_cast<Commands::D3D9Command>(0xfffcu)'), 1
        )
        self.assertIn(
            "m105ResetPositiveGateEnabled=false; // still fail closed", source
        )
        self.assertIn(
            "m105Owner.receiveOriginalResetDrain(m105ResetOffer,", source
        )
        self.assertIn(
            "m105ResetAccepted?S_OK:S_FALSE", source
        )
        self.assertIn(
            "if(m105ResetAccepted)reply.send_data(", source
        )
        self.assertEqual(
            source.count("ldb_m105_create_device::originalGameOwner<DeviceBridge>()"),
            3,
        )


if __name__ == "__main__":
    unittest.main()

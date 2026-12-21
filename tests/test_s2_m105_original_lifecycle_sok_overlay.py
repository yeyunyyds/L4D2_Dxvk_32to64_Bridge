#!/usr/bin/env python3
"""CI source-only negative verification for M actual original Client32 header.

Reads the source-locked original header fetched from M's research branch.
Does not claim to compile/play original game or authenticate live Replies.
"""
from __future__ import annotations
import importlib.util
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "s2_lifecycle_overlay", ROOT / "scripts/s2_m105_original_lifecycle_sok_overlay.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class OriginalLifecycleSokGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        filepath = os.environ.get("S2_M105_REAL_M_ORIGINAL_CLIENT")
        if not filepath:
            raise RuntimeError("Set S2_M105_REAL_M_ORIGINAL_CLIENT to actual fetched M Client source")
        cls.source = Path(filepath).read_bytes()

    def test_exact_source_and_two_original_reply_gate_edits(self):
        output, proof = mod.overlay(self.source)
        self.assertEqual(proof["original_m_source_git_blob"], mod.ORIGINAL_M_RESOURCE_BLOB)
        self.assertTrue(proof["Create_positive_non_sok_forces_device_lost_and_poison"])
        self.assertTrue(proof["Retire_positive_non_sok_blocks_tombstone_retirement"])
        self.assertEqual(proof["new_or_modified_ipc_queues"], 0)
        self.assertEqual(output.count(b"if(hr!=S_OK) {"), 2)
        self.assertIn(b"if(SUCCEEDED(hr)) {\n      poison();\n      return D3DERR_DEVICELOST;", output)
        # Every byte not related to the TWO exact old status tests must
        # reconstruct the unmodified original M header, byte for byte.
        restored = output.decode().replace(mod.NEW_CREATE, mod.OLD_CREATE)
        restored = restored.replace(mod.NEW_RETIRE, mod.OLD_RETIRE)
        self.assertEqual(restored.encode(), self.source.replace(b"\r\n", b"\n"))

    def test_source_drift_rejected_before_any_output(self):
        bad = bytearray(self.source)
        bad[0] ^= 0x01
        with self.assertRaisesRegex(ValueError, "original M source drift"):
            mod.overlay(bytes(bad))

    def test_wrong_original_reply_gate_not_silently_patched(self):
        swapped = self.source.replace(
            mod.OLD_CREATE.encode(), mod.OLD_RETIRE.encode(), 1
        )
        with self.assertRaises(ValueError):
            mod.overlay(swapped)

    def test_old_original_fifo_receipt_ownership_unchanged(self):
        new, proof = mod.overlay(self.source)
        old = self.source.replace(b"\r\n", b"\n")
        for key in [b"OriginalBridge::waitForCommand(",
                    b"OriginalBridge::pop_front();",
                    b"m105ApplyOriginalLifecycleReply(",
                    b"Commands::Bridge_Response",
                    b"m105FenceOriginalRetire("]:
            self.assertEqual(old.count(key), new.count(key), key.decode())
        self.assertTrue(proof["old_original_read_credit_pop_count_unchanged"])
        self.assertTrue(proof["old_UID_correlated_Fifo_waits_unchanged"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

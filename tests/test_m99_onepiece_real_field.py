# SPDX-License-Identifier: MIT
"""M99 original real Windows binary package + instrumentation fail-closed tests."""
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts.package_m99_s_field import verify, Rejected
from scripts import m99_capture


class OriginalM99Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidate = os.environ.get("M99_ACTUAL_APPROVED_FULL_ZIP")
        if not candidate:
            raise unittest.SkipTest("requires actual original M88/M90/S4/M96/S3 CI artifacts")
        cls.full = Path(candidate).resolve()
        cls.original_result = verify(cls.full)

    def extracted(self):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        with zipfile.ZipFile(self.full) as z:
            z.extractall(root)
        return temp, root

    def test_full_native_source_locked_and_config_default(self):
        self.assertEqual(self.original_result["status"],
                         "M99_FULL_MATCHED_NATIVE_AND_S1_S4_MODULES_PASS")
        temp, root = self.extracted()
        try:
            _, _, selected = m99_capture.load(root)
            self.assertEqual(selected, "A")
            self.assertTrue((root/"measurement/s3_m95/README.md").is_file())
            self.assertTrue((root/"measurement/s2_source/README.md").is_file())
            self.assertTrue((root/"measurement/s4_m91.py").is_file())
        finally:
            temp.cleanup()

    def test_all_source_modes_switch_only_existing_bridge_conf(self):
        temp, root = self.extracted()
        try:
            originals = {k:(root/k).read_bytes() for k in (
                "bin/dxvk_d3d9.dll",
                "bin/.l4d2bridge/L4D2Bridge32.exe",
                "bin/.l4d2bridge/L4D2Bridge64.exe",
                "bin/.l4d2bridge/d3d9vk_x64.dll")}
            for mode in ("C", "C-Shader-v5", "C-v4-evidence", "A"):
                m99_capture.select(root,mode)
                self.assertEqual(m99_capture.load(root)[2],mode)
                for path,original in originals.items():
                    self.assertEqual((root/path).read_bytes(),original)
        finally:
            temp.cleanup()

    def test_mutated_native_host_binary_refused(self):
        temp, root = self.extracted()
        try:
            p=root/"bin/.l4d2bridge/L4D2Bridge64.exe"
            p.write_bytes(p.read_bytes()+b"changed")
            with self.assertRaisesRegex(m99_capture.Reject, "modified payload"):
                m99_capture.load(root)
        finally:
            temp.cleanup()

    def test_unapproved_active_profile_refused(self):
        temp,root=self.extracted()
        try:
            p=root/"bin/.l4d2bridge/bridge.conf"
            p.write_bytes(p.read_bytes()+b"\nexperimental.m89HostOptimization = True\n")
            with self.assertRaisesRegex(m99_capture.Reject, "active config"):
                m99_capture.load(root)
        finally:
            temp.cleanup()

    def test_missing_physical_game_capture_cannot_claim_gain(self):
        temp,root=self.extracted()
        try:
            p = json.loads((root/"M99-S1-S4-UNIFIED-FIELD.json").read_text())
            self.assertFalse(p["gameplay_tested"])
            self.assertFalse(p["performance_gain_confirmed"])
            self.assertIsNone(p["S4_real_display_P99"])
            self.assertFalse(p["M89_M93_M94_runtime_optimizations_included"])
        finally:
            temp.cleanup()


if __name__ == "__main__":
    unittest.main()

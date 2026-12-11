#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C41 diagnostic-build identity and unsafe receipt rejection."""
import hashlib
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/prepare_pscs_c41_diagnostic.py"
spec = importlib.util.spec_from_file_location("c41_diag", SCRIPT)
c41 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c41)


class DiagnosticIdentityTest(unittest.TestCase):
    def setUp(self):
        self.header = b"namespace pscs_experiment { class C39NativeObserver {}; }"
        digest = hashlib.sha256(self.header).hexdigest()
        self.standard = {
            "variant": "pscs-native",
            "build_id": "ldb-pscs-native-dev+" + "1" * 16,
            "protocol_source_sha256": "a" * 64,
            "gameplay_validated": False,
            "source_hashes": {
                ".deps/dxvk-remix/bridge/src/util/ipc_full/c39_native_observer.h": digest
            }
        }

    def test_distinct_matched_identity(self):
        out = c41.make_diagnostic_receipt(self.standard, self.header)
        self.assertEqual(out["variant"], "pscs-native-c41-diagnostic")
        self.assertTrue(out["build_id"].startswith("ldb-pscs-c41diag+"))
        self.assertNotEqual(out["build_id"], self.standard["build_id"])
        self.assertEqual(out["protocol_source_sha256"], self.standard["protocol_source_sha256"])
        self.assertTrue(out["diagnostic_enabled"])
        self.assertEqual(out["diagnostic_compile_definition"], "LDB_PSCS_C39_DRY_RUN=1")
        self.assertEqual(out["diagnostic_host_definitions"], [])
        self.assertEqual(self.standard["variant"], "pscs-native")
        self.assertEqual(c41.make_diagnostic_receipt(self.standard, self.header), out)

    def test_fail_closed_bad_inputs(self):
        variants = []
        for patch in (
            {"variant": "pscs-native-c41-diagnostic"},
            {"release_version": "1.3.8"},
            {"gameplay_validated": True},
            {"protocol_source_sha256": "invalid"},
            {"source_hashes": {}}
        ):
            bad = dict(self.standard)
            bad.update(patch)
            variants.append((bad, self.header))
        variants.append((self.standard, b"not a C39NativeObserver"))
        for bad, source in variants:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    c41.make_diagnostic_receipt(bad, source)


if __name__ == "__main__":
    unittest.main()

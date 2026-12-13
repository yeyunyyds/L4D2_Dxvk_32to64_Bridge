#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed regression tests for S4 M105 source-only reviewer."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "scripts/s4_m105_source_seam_audit.py"
spec = importlib.util.spec_from_file_location("s4_m105_source", SOURCE)
auditmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auditmod)

def fake_checkout(root):
    pins = {}
    for key, rel in auditmod.FILES.items():
        needles = dict(auditmod.RULES[key])
        # Preserve expected original ordering in the fixture.
        if key == "typed_client":
            parts = [needles["opt_in"]]
            parts += [needles[x] for x in auditmod.ORDER]\n            parts += [needles["original_seq"]]
            parts += ["if(originalBlock==UINT64_MAX)", "firstUidOut=first"]
        else:
            parts = list(needles.values())
        data = ("\n".join(parts) + "\n").encode()
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        pins[key] = hashlib.sha256(data).hexdigest()
    return pins

class SourceOnlyAudit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pins = fake_checkout(self.root)

    def test_happy_path_is_source_only_not_game(self):
        report = auditmod.audit(self.root, self.pins)
        self.assertEqual(report["status"], "SOURCE_ONLY_PASS")
        self.assertFalse(report["actual_game_runtime_verified"])
        self.assertIsNone(report["physical_display_p99_ms"])

    def test_refuses_unpinned_source_modification(self):
        p = self.root / auditmod.FILES["typed_client"]
        p.write_text(p.read_text() + "\nunauthorized_change\n")
        self.assertEqual(auditmod.audit(self.root,self.pins)["status"],"FAIL_CLOSED")

    def test_refuses_rejection_of_first_seq0(self):
        p = self.root / auditmod.FILES["typed_client"]
        p.write_text(p.read_text() + "\nif(!originalBlock || originalBlock==UINT64_MAX)\n")
        self.pins["typed_client"] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertIn("typed_client: native seq0 rejected",
                      auditmod.audit(self.root,self.pins)["failures"])

    def test_refuses_publish_before_authorized_append(self):
        p = self.root / auditmod.FILES["typed_client"]
        txt = p.read_text()
        a, b = "appendBatchAuthorized(", "m105PublishOriginal("
        txt = txt.replace(a, "__A__").replace(b,a).replace("__A__",b)
        p.write_text(txt)
        self.pins["typed_client"] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertIn("typed_client: source step order changed",
                      auditmod.audit(self.root,self.pins)["failures"])

    def test_missing_lifecycle_fence_is_rejected(self):
        p = self.root / auditmod.FILES["source_receipts"]
        p.write_text(p.read_text().replace("beginRetire(", "beginUnsafe("))
        self.pins["source_receipts"]=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertIn("source_receipts: absent retirement_fence",
                      auditmod.audit(self.root,self.pins)["failures"])

    def test_missing_and_wrong_manifest_fail(self):
        self.assertRaises(ValueError,auditmod.audit,self.root,{})
        (self.root / auditmod.FILES["host_dispatch"]).unlink()
        self.assertIn("host_dispatch: source missing",
                      auditmod.audit(self.root,self.pins)["failures"])

if __name__ == "__main__":
    unittest.main()

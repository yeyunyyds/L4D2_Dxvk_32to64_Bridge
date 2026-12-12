# SPDX-License-Identifier: MIT
"""Fail-closed M98 negative controls; no synthetic fixture claims real M90 pass."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.m98_field_preflight import (inspect, Reject, BINARIES,
    CONFIG_KEYS, EXPECTED, EXPECTED_DXVK, EXPECTED_M88)


def make(root):
    files = {}
    base = {"client.apiWaitDiagnostics": "False",
            "server.apiWaitDiagnostics": "False",
            "logApiCalls": "False", "logServerCommands": "False",
            "forceX64Server": "True"}
    for mode in EXPECTED:
        conf = dict(base, **dict(zip(CONFIG_KEYS, EXPECTED[mode])))
        raw = "".join(k + " = " + v + "\n" for k, v in conf.items()).encode()
        files["measurement/configs/" + mode + ".conf"] = raw
    files["bin/.l4d2bridge/bridge.conf"] = files["measurement/configs/A.conf"]
    for item in BINARIES:
        files[item] = b"fixture-not-official-dxvk"
    for i in range(11):
        files["measurement/fixture%02d" % i] = ("fixture-%d" % i).encode()
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {
        "schema": "ldb.m90.research.field.payload.v1",
        "accepted_source_commit": EXPECTED_M88,
        "dxvk_261_sha256": EXPECTED_DXVK,
        "gameplay_validated": False,
        "performance_gain_confirmed": False,
        "files": {p: hashlib.sha256(b).hexdigest() for p, b in files.items()}}
    (root / "M90-FULL-PAYLOAD.json").write_text(json.dumps(manifest))
    return manifest


class M98PreflightTests(unittest.TestCase):
    def test_refuses_fake_backend_despite_consistent_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make(root)
            with self.assertRaisesRegex(Reject, "DXVK DLL drift"):
                inspect(root)

    def test_rejects_original_config_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make(root)
            (root / "measurement/configs/C.conf").write_text("tampered")
            with self.assertRaisesRegex(Reject, "modified frozen"):
                inspect(root)

    def test_rejects_diagnostic_even_if_rehashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = make(root)
            path = root / "measurement/configs/C.conf"
            path.write_text(path.read_text().replace(
                "logApiCalls = False", "logApiCalls = True"))
            manifest["files"]["measurement/configs/C.conf"] = hashlib.sha256(
                path.read_bytes()).hexdigest()
            (root / "M90-FULL-PAYLOAD.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(Reject, "intrusive diagnostics"):
                inspect(root)

    def test_rejects_mixed_source_even_if_manifest_consistent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = make(root)
            manifest["accepted_source_commit"] = "unknown"
            (root / "M90-FULL-PAYLOAD.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(Reject, "wrong M88 source"):
                inspect(root)


if __name__ == "__main__":
    unittest.main()

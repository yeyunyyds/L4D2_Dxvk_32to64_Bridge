#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original M74 seven-mode archive mutation controls; no invented source."""
import importlib.util
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

file=Path(__file__).resolve().parents[1]/"scripts"/"s4_m74_texture_audit.py"
spec=importlib.util.spec_from_file_location("s4_m74_texture_audit",file)
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class GenuineM74Mutations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=os.environ.get("S4_M74_REAL_ARTIFACT")
        if not original or not Path(original).is_file():
            raise AssertionError("original actual M74 x86/x64 real CI artifact must be supplied")
        cls.file=Path(original)
        with zipfile.ZipFile(cls.file) as z:
            cls.blobs={n:z.read(n) for n in z.namelist() if not n.endswith("/")}

    def changed(self,matcher,transform):
        files=[n for n in self.blobs if matcher(n)]
        self.assertEqual(1,len(files))
        altered=dict(self.blobs)
        altered[files[0]]=transform(altered[files[0]])
        with tempfile.TemporaryDirectory() as root:
            name=Path(root)/"corrupted.zip"
            with zipfile.ZipFile(name,"w",zipfile.ZIP_DEFLATED) as z:
                for n,b in altered.items():z.writestr(n,b)
            return audit.run(name)

    def test_original_seven_real_modes_correct(self):
        r=audit.run(self.file)
        self.assertEqual(7,r["genuine_modes"])
        self.assertTrue(r["texture_scalar_vs_v4_full_pixel_parity"])
        self.assertTrue(r["nontextured_vs_textured_pixels_different"])
        self.assertFalse(r["performance_admissible"])
        self.assertEqual([0,0,0,0,8,0,8],
                         [x["direct_draws"] for x in r["mode_evidence"]])
        self.assertEqual([0,0,0,0,0,0,8],
                         [x["v4_receiver_consumed_draws"] for x in r["mode_evidence"]])
        self.assertEqual([0,0,0,0,8,0,0],
                         [x["v3_receiver_consumed_draws"] for x in r["mode_evidence"]])
        self.assertIsNone(r["actual_game_fps"])

    def test_v4_real_receiver_missing_fails(self):
        with self.assertRaisesRegex(audit.InvalidM74,"v4 texture"):
            self.changed(
                lambda n:"texture-v4-upload-v5" in n and n.endswith("bridge-host-x64.log"),
                lambda raw:raw.replace(
                    b"M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
                    b"M74_FAKE_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",1))

    def test_v4_scalar_fallback_replay_fails(self):
        with self.assertRaisesRegex(audit.InvalidM74,"Direct vs Scalar route"):
            self.changed(
                lambda n:"texture-v4-upload-v5" in n and n.endswith("bridge-host-x64.log"),
                lambda raw:raw+b"\nM73_SCALAR_ROUTE_PRE_RESET_DRAW\n")

    def test_v4_cannot_masquerade_as_v3(self):
        with self.assertRaisesRegex(audit.InvalidM74,"v4 texture|v3"):
            self.changed(
                lambda n:"texture-v4-upload-v5" in n and n.endswith("bridge-host-x64.log"),
                lambda raw:raw.replace(
                    b"M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
                    b"M71_REAL_HOST_PRE_RESET_V3_RESOURCE_DRAW_CONSUMED",1))

    def test_wrong_binary_bitness_rejected(self):
        with self.assertRaisesRegex(audit.InvalidM74,"x86/x64"):
            self.changed(
                lambda n:"texture-v4-upload-v5" in n and n.endswith("session-info.txt"),
                lambda raw:raw.replace(b"role=client pid=",b"role=client pid=",1)
                          .replace(b"bits=32",b"bits=64",1))

    def test_source_build_mixed_rejected(self):
        with self.assertRaisesRegex(audit.InvalidM74,"x86/x64"):
            self.changed(
                lambda n:"texture-v4-upload-v5" in n and n.endswith("session-info.txt"),
                lambda raw:raw.replace(b"build=ldb-pscs",b"build=foreign-pscs",1))

    def test_client_pixel_hash_tampering_rejected(self):
        def corruption(raw):
            rows=json.loads(raw)
            rows[6]["frames"]["0"]["hash"]="0"*16
            return json.dumps(rows).encode()
        with self.assertRaisesRegex(audit.InvalidM74,"pixel"):
            self.changed(lambda n:n=="c66-process-evidence/c66-results.json",corruption)

    def test_client_texture_reset_missing_rejected(self):
        def corruption(raw):
            rows=json.loads(raw)
            rows[5]["client_log"]=rows[5]["client_log"].replace(
                "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_PASS",
                "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_RESET_RECREATE_DRAW_BROKEN",1)
            return json.dumps(rows).encode()
        with self.assertRaisesRegex(audit.InvalidM74,"8 pixels/Reset"):
            self.changed(lambda n:n=="c66-process-evidence/c66-results.json",corruption)

    def test_seven_mode_count_required(self):
        def corruption(raw):
            rows=json.loads(raw)
            return json.dumps(rows[:-1]).encode()
        with self.assertRaisesRegex(audit.InvalidM74,"seven-mode"):
            self.changed(lambda n:n=="c66-process-evidence/c66-results.json",corruption)

    def test_textured_scalar_mode_must_not_direct_route(self):
        with self.assertRaisesRegex(audit.InvalidM74,"Direct vs Scalar route"):
            self.changed(
                lambda n:"texture-scalar-upload-v5" in n and n.endswith("bridge-host-x64.log"),
                lambda raw:raw+b"\nM73_DIRECT_ROUTE_POST_RESET_RESOURCE_DRAW_ACCEPTED\n")


if __name__=="__main__":
    unittest.main()

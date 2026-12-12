#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M76 negative controls; fake PE bytes are ONLY for source-only packaging tests.

No fake file can satisfy real M73 CI because that actual CI builds separate
x86/x64 Bridge and runs the custom DXVK pixels before this packaging step.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/package_ipc3_m76_field.py"
spec = importlib.util.spec_from_file_location("m76", SCRIPT)
m76 = importlib.util.module_from_spec(spec)
sys.modules["m76"] = m76
spec.loader.exec_module(m76)

SOURCE_SHA = "a" * 40
BUILD = "ldb-pscs-c53-host+" + "b" * 16

def fake_pe(arch, *tokens):
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<H", data, 132, arch)
    extra = "\0".join(tokens).encode()
    assert len(extra) < 600
    data[300:300+len(extra)] = extra
    return bytes(data)

def fake_frames():
    return {str(i): {"hash": f"{i + 16:016x}", "colored": 4753,
                      "uploads": 19} for i in range(8)}

def real_receipts_shape():
    rows = []
    for mode in ("ordinary-host", "upload-v5", "merged-v5",
                 "inplace-v5", "direct-draw-upload-v5"):
        direct = mode == "direct-draw-upload-v5"
        route = {"direct_v3_resource_draws": 4 if direct else 0,
                 "scalar_draw_handlers": 0 if direct else 4}
        rows.append({"mode": mode, "success": True, "exit": 0,
                     "frames": fake_frames(),
                     "m73_route_audit": {"pre_reset": dict(route),
                                         "post_reset": dict(route)}})
    return rows

def seven_mode_fixture():
    """Synthetic *negative-test input* shaped like seven actual M74 receipts."""
    rows = real_receipts_shape()
    for row in rows:
        row["m74_texture_v4"] = {
            "enabled": False, "pre_reset_batches": 0, "post_reset_batches": 0,
            "native_route_excludes_host_scalar_draw": False}
    for name in ("texture-scalar-upload-v5", "texture-v4-upload-v5"):
        direct = name == "texture-v4-upload-v5"
        route = {"direct_v3_resource_draws": 4 if direct else 0,
                 "scalar_draw_handlers": 0 if direct else 4}
        tinted = {str(i): {"hash": f"{i + 32:016x}", "colored": 4753,
                            "uploads": 19} for i in range(8)}
        rows.append({"mode":name,"success":True,"exit":0,"frames":tinted,
                     "m73_route_audit":{"pre_reset":dict(route),
                                         "post_reset":dict(route)},
                     "m74_texture_v4":{
                         "enabled":direct, "pre_reset_batches":4 if direct else 0,
                         "post_reset_batches":4 if direct else 0,
                         "native_route_excludes_host_scalar_draw":direct},
                     "m71_direct_draw":{"pre_reset_batches":0,
                                         "post_reset_batches":0}})
    return rows


CONFIG = """
client.targetProcess = left4dead2.exe
forceX64Server = True
client.testX86Server = False
client.apiWaitDiagnostics = False
server.apiWaitDiagnostics = False
logApiCalls = False
logServerCommands = False
logAllCalls = False
logAllCommands = False
"""

class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dist = self.root / "dist"
        self.dist.mkdir()
        self.dxvk = self.root / "d3d9.dll"
        self.dxvk.write_bytes(fake_pe(0x8664, "LdbDxvkQueryResourceDrawBatchV3",
                                    "LdbDxvkQueryBufferUploadsV5"))
        self.config = self.root / "bridge.conf"
        self.config.write_text(CONFIG)
        self.evidence = self.root / "c66-results.json"
        self.evidence.write_text(json.dumps(real_receipts_shape()))
        self.binaries = {}
        for name, arch in m76.BRIDGE_BINARIES.items():
            path = self.dist / name
            path.parent.mkdir(parents=True, exist_ok=True)
            data = fake_pe(arch, BUILD)
            path.write_bytes(data)
            self.binaries[name] = hashlib.sha256(data).hexdigest()
        self.receipt = {
            "variant": "pscs-native-c53-dxvk-shared-host",
            "gameplay_validated": False, "source_commit": SOURCE_SHA,
            "host_direct_compiler_verified": True,
            "host_shared_snapshot_compiler_verified": True,
            "build_id": BUILD, "files": self.binaries}
        (self.dist / "BUILD-INFO.json").write_text(json.dumps(self.receipt))

    def pack(self, name="pack"):
        return m76.build(self.dist, self.dxvk, self.config, self.evidence,
                         self.root / name, SOURCE_SHA, "ci-test")

    def test_pack_verifies_comparable_game_profiles(self):
        self.assertTrue(self.pack().is_file())
        result = json.loads((self.root/"pack"/"M76-MODES.json").read_text())
        self.assertEqual(result["profiles"]["scalar-v5"]["environment"]
                         ["LDB_C63_BUFFER_UPLOAD_V5"], "1")
        self.assertEqual(result["profiles"]["direct-v3-v5"]["environment"]
                         ["LDB_C63_BUFFER_UPLOAD_V5"], "1")
        self.assertEqual(result["common_environment"]["LDB_M73_ROUTE_PROOF"], "0")
        self.assertEqual(result["common_environment"]["LDB_M74_TEXTURE_V4"], "0")
        self.assertEqual(len(result["profiles"]), 3)
        self.assertEqual(len(json.loads((self.root/"pack"/"BUILD-INFO.json")
                         .read_text())["files_sha256"]), 5)

    def test_rejects_fake_or_missing_real_route(self):
        rows = real_receipts_shape()
        rows[-1]["m73_route_audit"]["post_reset"]["scalar_draw_handlers"] = 1
        with self.assertRaisesRegex(ValueError, "routing"):
            m76.validate_evidence(rows)
        rows = real_receipts_shape()
        rows[2]["frames"]["5"]["hash"] = "000000000000dead"
        with self.assertRaisesRegex(ValueError, "pixels"):
            m76.validate_evidence(rows)
        with self.assertRaisesRegex(ValueError, "five-mode"):
            m76.validate_evidence(rows[:-1])

    def test_rejects_game_path_or_apiwait_that_changes_execution(self):
        with self.assertRaisesRegex(ValueError, "synthetic"):
            m76.validate_config(CONFIG.replace("left4dead2.exe", "c64_game_client32.exe"))
        with self.assertRaisesRegex(ValueError, "timing"):
            m76.validate_config(CONFIG.replace("server.apiWaitDiagnostics = False",
                                               "server.apiWaitDiagnostics = True"))

    def test_rejects_dxvk_export_and_binary_identity_drift(self):
        self.dxvk.write_bytes(fake_pe(0x8664, "LdbDxvkQueryResourceDrawBatchV3"))
        with self.assertRaisesRegex(ValueError, "missing actual DXVK export"):
            self.pack("no-v5")
        self.dxvk.write_bytes(fake_pe(0x8664, "LdbDxvkQueryResourceDrawBatchV3",
                                      "LdbDxvkQueryBufferUploadsV5"))
        target = self.dist / "bin/dxvk_d3d9.dll"
        target.write_bytes(fake_pe(0x8664, BUILD))
        with self.assertRaisesRegex(ValueError, "architecture mismatch"):
            self.pack("bad-arch")

    def test_single_seven_mode_accepts_only_full_distinct_m74_real_proof(self):
        rows = seven_mode_fixture()
        accepted = m76.validate_evidence(rows)
        self.assertEqual(7, len(accepted["modes"]))
        self.assertTrue(accepted["m74_texture_v4_paired_receiver_verified"])
        self.assertEqual(8, accepted["textured_frames_verified"])
        self.evidence.write_text(json.dumps(rows))
        self.dxvk.write_bytes(fake_pe(0x8664,
            "LdbDxvkQueryResourceDrawBatchV3",
            "LdbDxvkQueryBufferUploadsV5",
            "LdbDxvkQueryTextureDrawBatchV4"))
        self.pack("m74-paired")
        profile = json.loads((self.root/"m74-paired"/"M76-MODES.json").read_text())
        self.assertEqual(4, len(profile["profiles"]))
        self.assertEqual("1", profile["profiles"]["texture-v4-v5"]["environment"]
                         ["LDB_M74_TEXTURE_V4"])
        self.assertEqual("0", profile["common_environment"]["LDB_M74_TEXTURE_V4"])
        self.dxvk.write_bytes(fake_pe(0x8664,
            "LdbDxvkQueryResourceDrawBatchV3",
            "LdbDxvkQueryBufferUploadsV5"))
        with self.assertRaisesRegex(ValueError, "DXVK v4 export"):
            self.pack("m74-no-export")

    def test_seven_mode_negative_controls_cannot_forge_texture_or_v3_proof(self):
        import copy
        a=seven_mode_fixture()
        def expect_bad(changer, regex):
            sample=copy.deepcopy(a)
            changer(sample)
            with self.assertRaisesRegex(ValueError,regex):
                m76.validate_evidence(sample)
        expect_bad(lambda rows: rows.pop(5),"five-mode or M74 seven-mode")
        expect_bad(lambda rows: rows[6]["m74_texture_v4"].update(
            post_reset_batches=3),"M74 actual texture v4 receiver")
        expect_bad(lambda rows: rows[6]["m71_direct_draw"].update(
            pre_reset_batches=4),"wrongly attributed to v3")
        expect_bad(lambda rows: rows[6]["m73_route_audit"]["post_reset"].update(
            scalar_draw_handlers=1),"routing")
        expect_bad(lambda rows: rows[5]["frames"]["2"].update(
            hash="deadbeefdeadbeef"),"textured scalar and DXVK v4 pixels")
        expect_bad(lambda rows: (rows[5]["frames"]["2"].update(
            hash=f"{2+16:016x}"),rows[6]["frames"]["2"].update(
            hash=f"{2+16:016x}")),"texture did not change")
        expect_bad(lambda rows: rows[2]["frames"]["4"].update(
            hash="aaaaaaaaaaaaaaaa"),"paired full pixels")

    def test_refuses_overwrite_or_source_sha_mismatch(self):
        self.pack("one")
        with self.assertRaisesRegex(ValueError, "existing"):
            self.pack("one")
        self.receipt["source_commit"] = "1"*40
        (self.dist/"BUILD-INFO.json").write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "source SHA"):
            self.pack("different")

if __name__ == "__main__":
    unittest.main()

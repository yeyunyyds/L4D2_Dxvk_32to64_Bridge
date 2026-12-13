# SPDX-License-Identifier: MIT
"""Synthetic negative tests only. These do not prove real game binaries or FPS."""
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "package_m105_original_game.py"
spec = importlib.util.spec_from_file_location("m105_game_package", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def fake_pe(machine, exports=b""):
    data = bytearray(512)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 128)
    data[128:132] = b"PE\0\0"
    struct.pack_into("<H", data, 132, machine)
    return bytes(data) + exports

class M105GamePackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.client = root / "client.dll"
        self.host = root / "host.exe"
        self.host32 = root / "host32.exe"
        self.dxvk = root / "dxvk.dll"
        self.cfg = root / "bridge.conf"
        self.out = root / "trial.zip"
        self.client.write_bytes(fake_pe(0x014c))
        self.host.write_bytes(fake_pe(0x8664))
        self.host32.write_bytes(fake_pe(0x014c))
        self.dxvk.write_bytes(fake_pe(0x8664, mod.EXPORT+b" Direct3DCreate9"))
        self.cfg.write_text("client.targetProcess = left4dead2.exe\n"
                            "forceX64Server = True\n"
                            "client.m105OriginalGameSession = False\n"
                            "client.m105OriginalDrawMode = 0\n")
    def build(self):
        return mod.build(self.client,self.host,self.host32,self.dxvk,self.cfg,self.out,"a"*40,"1")
    def test_matched_bundle_default_off_and_separate_one_time_optin(self):
        self.build()
        with zipfile.ZipFile(self.out) as f:
            names=set(f.namelist())
            self.assertEqual(set(mod.FILES)|{"bin/.l4d2bridge/bridge.conf",
                "M105-EXPLICIT-OPTIN.bridge.conf","M105-BUILD-INFO.json",
                "M105-READ-ME-FIRST.txt"}, names)
            meta=json.loads(f.read("M105-BUILD-INFO.json"))
            self.assertIs(meta["default_opt_in_enabled"],False)
            self.assertIs(meta["gameplay_validated"],False)
            self.assertEqual(meta["original_draw_mode_default"],0)
            self.assertTrue(meta["previous_continuous_draw_gameplay_frozen"])
            self.assertIn(b"client.m105OriginalDrawMode = 0",f.read("M105-EXPLICIT-OPTIN.bridge.conf"))
            self.assertIsNone(meta["real_game_first_frame"])
            self.assertIn(b"= False",f.read("bin/.l4d2bridge/bridge.conf"))
            self.assertIn(b"= True",f.read("M105-EXPLICIT-OPTIN.bridge.conf"))
            for name, digest in meta["files_sha256"].items():
                self.assertEqual(mod.sha(f.read(name)),digest)
    def test_wrong_architecture_fails_closed(self):
        self.host.write_bytes(fake_pe(0x014c))
        with self.assertRaisesRegex(ValueError, "architecture"):self.build()
        self.assertFalse(self.out.exists())
    def test_wrong_legacy_host32_architecture_fails_closed(self):
        self.host32.write_bytes(fake_pe(0x8664))
        with self.assertRaisesRegex(ValueError, "architecture"):self.build()
        self.assertFalse(self.out.exists())
    def test_unmodified_dxvk_cannot_pass(self):
        self.dxvk.write_bytes(fake_pe(0x8664,b"Direct3DCreate9"))
        with self.assertRaisesRegex(ValueError, "export absent"):self.build()
    def test_configuration_must_be_false_by_default_and_unique(self):
        self.cfg.write_text(self.cfg.read_text().replace("= False","= True"))
        with self.assertRaisesRegex(ValueError, "default game mode"):self.build()
        self.cfg.write_text("client.targetProcess = left4dead2.exe\n"
                            "forceX64Server = True\n"
                            "client.m105OriginalGameSession = False\n"
                            "client.m105OriginalGameSession = False\n"
                            "client.m105OriginalDrawMode = 0\n")
        with self.assertRaisesRegex(ValueError,"default game mode"):self.build()
    def test_no_continuous_draw_mode_in_default_or_explicit_optin(self):
        self.cfg.write_text(self.cfg.read_text().replace(
            "client.m105OriginalDrawMode = 0","client.m105OriginalDrawMode = 2"))
        with self.assertRaisesRegex(ValueError,"handshake-only"):self.build()
        self.assertFalse(self.out.exists())
    def test_refuse_overwrite_and_unsupported_sha(self):
        with self.assertRaisesRegex(ValueError,"immutable source commit"):
            mod.build(self.client,self.host,self.host32,self.dxvk,self.cfg,self.out,"wrong","1")
        self.build()
        with self.assertRaisesRegex(ValueError,"replace existing"):
            self.build()

if __name__=="__main__":
    unittest.main()

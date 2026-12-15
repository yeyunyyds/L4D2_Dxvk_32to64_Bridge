#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Full original C53 postReset matched four PE M105 experiment package gates."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import package_m105_original_game_postreset_rearm_lab as lab
import package_m105_original_game as base

SOURCE="11223344556677889900aabbccddeeff11223344"

def pe(machine,extra=b""):
    a=bytearray(256)
    a[:2]=b"MZ"
    struct.pack_into("<I",a,0x3c,128)
    a[128:132]=b"PE\x00\x00"
    struct.pack_into("<H",a,132,machine)
    return bytes(a)+extra

class FullOriginalGamePackage(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.paths={
          "client":root/"d3d9.dll",
          "host":root/"L4D2Bridge64.exe",
          "host32":root/"L4D2Bridge32.exe",
          "dxvk":root/"d3d9vk_x64.dll",
          "config":root/"bridge.conf",
          "out":root/"M105-FULL-C53-POSTRESET-LAB.zip"
        }
        self.paths["client"].write_bytes(pe(0x14c,lab.CLIENT_MARK+b"real-code"))
        self.paths["host"].write_bytes(pe(0x8664,lab.HOST_MARK+b"real-code"))
        self.paths["host32"].write_bytes(pe(0x14c,b"legacy only"))
        self.paths["dxvk"].write_bytes(pe(0x8664,base.EXPORT+b"Direct3DCreate9"))
        self.paths["config"].write_text(
          "client.m105OriginalGameSession = False\n"
          "client.m105OriginalDrawMode = 0\n"
          "client.targetProcess = left4dead2.exe\n"
          "forceX64Server = True\n",encoding="utf-8")
    def tearDown(self):
        self.tmp.cleanup()
    def build(self):
        lab.package(**self.paths,source_commit=SOURCE,run_id="LOCAL-CI-NO-GAME")
    def test_one_complete_package_four_real_pe_and_mode_files(self):
        self.build()
        with zipfile.ZipFile(self.paths["out"]) as f:
            names=set(f.namelist())
            for n in (
                "bin/dxvk_d3d9.dll",
                "bin/.l4d2bridge/L4D2Bridge64.exe",
                "bin/.l4d2bridge/L4D2Bridge32.exe",
                "bin/.l4d2bridge/d3d9vk_x64.dll",
                "bin/.l4d2bridge/bridge.conf",
                "M105-EXPLICIT-OPTIN.bridge.conf",
                "M105-EXPLICIT-OPTIN-MODE0.bridge.conf",
                "M105-EXPLICIT-OPTIN-MODE1.bridge.conf",
                "M105-EXPLICIT-OPTIN-MODE2.bridge.conf",
                lab.INFO,lab.README,
            ):
                self.assertIn(n,names)
            default=f.read("bin/.l4d2bridge/bridge.conf").decode()
            self.assertIn("client.m105OriginalGameSession = False",default)
            for n in (0,1,2):
                data=f.read("M105-EXPLICIT-OPTIN-MODE"+str(n)+".bridge.conf").decode()
                self.assertIn("client.m105OriginalGameSession = True",data)
                self.assertIn("client.m105OriginalDrawMode = "+str(n),data)
            info=json.loads(f.read(lab.INFO))
            self.assertEqual(info["schema"],lab.SCHEMA)
            self.assertEqual(info["source_commit"],SOURCE)
            self.assertTrue(info["real_client32_Reset_and_ResetEx_new_fffd_lab_compiled"])
            self.assertFalse(info["real_game_executed"])
            self.assertFalse(info["moving_pixel_output_proven"])
            self.assertIsNone(info["old_mode0_menu_Reset_known_frozen_screen_regression_resolved"])
            for p,sha in info["files_sha256"].items():
                self.assertEqual(base.sha(f.read(p)),sha,p)
            readme=f.read(lab.README).decode()
            self.assertIn("NOT A RELEASE",readme)
            self.assertIn("BACK UP",readme)
            self.assertIn("frozen screen",readme)
            self.assertIn("restore",readme)
        self.assertFalse(self.paths["out"].with_name(
            self.paths["out"].name+".original-c53-checked.tmp.zip").exists())
    def test_reject_absent_actual_real_client_reset_reoffer(self):
        self.paths["client"].write_bytes(pe(0x14c,b"old disabled"))
        with self.assertRaisesRegex(ValueError,"Client Reset"):
            self.build()
        self.assertFalse(self.paths["out"].exists())
    def test_reject_missing_true_host_s3_s1_failstop(self):
        self.paths["host"].write_bytes(pe(0x8664,b"old Host"))
        with self.assertRaisesRegex(ValueError,"Host next"):
            self.build()
    def test_reject_wrong_x86_dll_PE(self):
        self.paths["client"].write_bytes(pe(0x8664,lab.CLIENT_MARK))
        with self.assertRaises(ValueError):self.build()
    def test_reject_wrong_host32_compat_PE(self):
        self.paths["host32"].write_bytes(pe(0x8664))
        with self.assertRaises(ValueError):self.build()
    def test_reject_official_dxvk_missing_v2_export(self):
        self.paths["dxvk"].write_bytes(pe(0x8664,b"Direct3DCreate9"))
        with self.assertRaisesRegex(ValueError,"V2 export"):
            self.build()
    def test_refuse_default_auto_optin(self):
        p=self.paths["config"]
        p.write_text(p.read_text().replace("OriginalGameSession = False",
                                           "OriginalGameSession = True"),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"default game mode"):
            self.build()
    def test_refuse_overwrite(self):
        self.build()
        with self.assertRaisesRegex(ValueError,"overwrite"):
            self.build()
    def test_mode1_2_preserve_other_config(self):
        m=lab.make_modes(
          ("client.m105OriginalGameSession = True\n"
           "client.m105OriginalDrawMode = 0\n"
           "client.targetProcess = left4dead2.exe\n").encode())
        for n in (0,1,2):
            self.assertIn(b"client.targetProcess = left4dead2.exe",m[n])
            self.assertEqual(m[n].count(b"client.m105OriginalDrawMode"),1)
    def test_mode_generation_requires_exact_mode0_base(self):
        with self.assertRaises(ValueError):
            lab.make_modes(b"client.m105OriginalGameSession = True\nclient.m105OriginalDrawMode = 2\n")
        with self.assertRaises(ValueError):
            lab.make_modes(b"client.m105OriginalGameSession = False\nclient.m105OriginalDrawMode = 0\n")

if __name__=="__main__":
    unittest.main()

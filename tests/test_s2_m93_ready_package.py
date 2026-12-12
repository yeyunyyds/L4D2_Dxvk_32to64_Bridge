# SPDX-License-Identifier: MIT
"""Strict one-piece M93 source/Host module payload identity and claim tests."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_m93_package",ROOT/"scripts/package_s2_m93_ready.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class M93Ready(unittest.TestCase):
    def fixture(self):
        files={name:p.read_bytes() for name,p in m.SOURCE.items()}
        for name in m.EVIDENCE:files[name]=b"synthetic TEST file"
        meta={
          "schema":m.SCHEMA,
          "includes_l4d2_game_runtime_binaries":False,
          "actual_crossprocess_bridge_ipc_tested":False,
          "real_game_tested":False,
          "proved_new_command_elision":0,
          "payload_files_sha256":{p:m.sha(v) for p,v in files.items()},
        }
        files[m.MANIFEST]=(json.dumps(meta)+"\n").encode()
        return files
    def test_complete_manifest_content(self):
        files=self.fixture()
        self.assertEqual(m.verify(files)["proved_new_command_elision"],0)
        self.assertEqual(len(files)-1,len(m.SOURCE)+len(m.EVIDENCE))
    def test_missing_extra_tampered_and_game_claim_refused(self):
        files=self.fixture()
        for test in ("missing","extra","tamper","game","release","suppression"):
            current=dict(files)
            name=next(iter(m.SOURCE))
            if test=="missing":current.pop(name)
            elif test=="extra":current["include/undeclared.h"]=b"unsafe"
            elif test=="tamper":current[name]+=b"// appended"
            else:
                data=json.loads(current[m.MANIFEST])
                if test=="game":data["real_game_tested"]=True
                elif test=="release":data["includes_l4d2_game_runtime_binaries"]=True
                else:data["proved_new_command_elision"]=1
                current[m.MANIFEST]=json.dumps(data).encode()
            with self.subTest(test=test),self.assertRaises(ValueError):
                m.verify(current)
    def test_machine_format_refuses_wrong_abi(self):
        def fake(machine):
            blob=bytearray(100)
            blob[:2]=b"MZ"
            blob[0x3c]=64
            blob[64:68]=b"PE\x00\x00"
            blob[68:70]=machine.to_bytes(2,"little")
            return bytes(blob)
        self.assertEqual(m.arch(fake(0x14c)),0x14c)
        self.assertEqual(m.arch(fake(0x8664)),0x8664)
        with self.assertRaises(ValueError):m.arch(b"not-win-exe")
if __name__=="__main__":unittest.main()

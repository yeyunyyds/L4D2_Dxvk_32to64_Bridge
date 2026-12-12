#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M104 import-ready module is real, SHA-pinned, hostile mutation fails closed."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"scripts"
sys.path.insert(0,str(SCRIPTS))
import s4_m104_ready_package as module
import s4_m104_cost_gate as gate

class ReadyModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("S4_M100_PINNED_CHECKOUT"):
            raise unittest.SkipTest("exact M original M100 checkout required")
        cls.checkout=Path(os.environ["S4_M100_PINNED_CHECKOUT"])
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/"S4-M104-READY.zip"
        cls.report=module.build(cls.checkout,cls.path,"a"*40)
    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,"tmp"):cls.tmp.cleanup()

    def test_real_m100_original_header_and_golden_verified_before_build(self):
        self.assertTrue(self.report["actual_original_M100_files_rechecked"])
        self.assertEqual(8,self.report["member_count"])
        self.assertEqual(7,self.report["payload_digest_count"])
        self.assertIsNone(self.report["actual_game_performance_P99"])

    def test_run_imports_as_one_complete_source_locked_folder(self):
        with zipfile.ZipFile(self.path) as archive:
            names=archive.namelist()
            self.assertIn(module.RUN,names)
            self.assertIn(module.PLAN,names)
            self.assertIn(module.PHASE_RUN,names)
            self.assertIn(module.PHASE_PLAN,names)
            self.assertEqual(json.loads(archive.read(module.PHASE_PLAN)),
                             __import__("s4_m104_variant_pairs").protocol())
            self.assertIn(module.PIN,names)
            self.assertEqual(8,len(names))
            self.assertFalse(any(name.endswith((".exe",".dll",".lib",".h"))
                                 for name in names))
            self.assertEqual(archive.read(module.RUN),
                   (ROOT/"scripts/s4_m104_cost_gate.py").read_bytes())
            self.assertEqual(archive.read(module.PHASE_RUN),
                   (ROOT/"scripts/s4_m104_variant_pairs.py").read_bytes())

    def test_all_original_module_source_hashes_checked(self):
        verify=module.verify(self.path,self.checkout)
        self.assertEqual(8,verify["member_count"])
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),
                         verify["module_zip_sha256"])

    def edited_archive(self,path,newdata):
        with zipfile.ZipFile(self.path) as z:
            parts={x:z.read(x) for x in z.namelist()}
        parts[path]=newdata
        out=Path(self.tmp.name)/("mutated-"+str(len(list(Path(self.tmp.name).glob("mutated-*"))))+".zip")
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
            for x in sorted(parts):z.writestr(x,parts[x])
        return out

    def test_executable_tamper_fails(self):
        mutated=self.edited_archive(module.RUN,b"# substituted executable")
        with self.assertRaisesRegex(module.InvalidModule,"digest"):
            module.verify(mutated,self.checkout)

    def test_missing_golden_provenance_fails(self):
        with zipfile.ZipFile(self.path) as z:
            parts={name:z.read(name) for name in z.namelist()}
        pin=json.loads(parts[module.PIN])
        pin["m100_golden_sha256"]="b"*64
        parts[module.PIN]=module.dump(pin)
        manifest=json.loads(parts[module.INDEX])
        manifest["all_payload_sha256"][module.PIN]=module.hashof(parts[module.PIN])
        parts[module.INDEX]=module.dump(manifest)
        bad=Path(self.tmp.name)/"mutated-pin.zip"
        with zipfile.ZipFile(bad,"w",zipfile.ZIP_DEFLATED) as z:
            for name,payload in sorted(parts.items()):z.writestr(name,payload)
        with self.assertRaisesRegex(module.InvalidModule,"source pin changed"):
            module.verify(bad,self.checkout)

    def test_new_unknown_file_is_refused(self):
        with zipfile.ZipFile(self.path) as z:
            parts={x:z.read(x) for x in z.namelist()}
        parts["measurement/s4_m104/hijack.dll"]=b"\0"*3
        bad=Path(self.tmp.name)/"mutated-new-dll.zip"
        with zipfile.ZipFile(bad,"w") as z:
            for name,part in parts.items():z.writestr(name,part)
        with self.assertRaisesRegex(module.InvalidModule,"unexpected"):
            module.verify(bad,self.checkout)

    def test_m104_original_ready_cli_preregister_and_verify(self):
        with zipfile.ZipFile(self.path) as z, tempfile.TemporaryDirectory() as td:
            z.extractall(td)
            executable=Path(td)/module.RUN
            for action in ("preregister","verify-source"):
                dest=Path(td)/("out-"+action+".json")
                argv=[sys.executable,str(executable),action,"--out",str(dest)]
                if action=="verify-source":
                    argv.extend(["--m100-checkout",str(self.checkout.resolve())])
                task=subprocess.run(argv,capture_output=True,text=True,timeout=15)
                self.assertEqual(0,task.returncode,task.stderr)
                report=json.loads(dest.read_text(encoding="utf-8"))
                self.assertIsNone(report.get("already_observed_game_P99"))
                self.assertTrue(dest.exists())

    def test_phase2_extracted_cli_and_tamper_refusal(self):
        with zipfile.ZipFile(self.path) as z, tempfile.TemporaryDirectory() as td:
            z.extractall(td)
            output=Path(td)/"P2-M105-PLAN.json"
            cmd=[sys.executable,str(Path(td)/module.PHASE_RUN),
                 "preregister","--out",str(output)]
            report=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
            self.assertEqual(0,report.returncode,report.stderr)
            self.assertTrue(json.loads(output.read_text())["original_m105_V2_full_raster_path_currently_fixture_not_game"])
        bad=self.edited_archive(module.PHASE_RUN,b"print('substituted')")
        with self.assertRaisesRegex(module.InvalidModule,"digest"):
            module.verify(bad,self.checkout)

    def test_build_existing_module_fails_without_overwriting(self):
        digest=self.path.read_bytes()
        with self.assertRaisesRegex(module.InvalidModule,"overwrite"):
            module.build(self.checkout,self.path,"b"*40)
        self.assertEqual(digest,self.path.read_bytes())

if __name__=="__main__":unittest.main()

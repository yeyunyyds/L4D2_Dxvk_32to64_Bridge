# SPDX-License-Identifier: MIT
"""S2 M90 one-piece measured-source module / corruption and CLI acceptance."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s2_m90_package",ROOT/"scripts/package_s2_m90_source_module.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ModuleTests(unittest.TestCase):
    def test_build_parse_and_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            output=root/"S2-M90-SOURCE-READY.zip"
            m.build(output)
            self.assertTrue((root/(output.name+".sha256")).is_file())
            with zipfile.ZipFile(output) as z:
                names=z.namelist()
                content={n:z.read(n) for n in names}
                z.extractall(root/"module")
            self.assertEqual(len(names),len(set(names)))
            self.assertEqual(set(content),set(m.FILES)|{m.MANIFEST})
            receipt=m.verify_bytes(content)
            self.assertIs(receipt["additional_safe_elision_proven"],False)
            self.assertIs(receipt["in_game_fps_proven"],False)
            tampered=dict(content)
            p="measurement/s2_source/analyze_s2_fr3_client_log.py"
            tampered[p]+=b"# malicious parser replacement\n"
            with self.assertRaisesRegex(ValueError,"mismatched payload SHA"):
                m.verify_bytes(tampered)
            injected=dict(content)
            injected["measurement/s2_source/unlisted_runner.py"]=b"print(1)"
            with self.assertRaisesRegex(ValueError,"payload missing"):
                m.verify_bytes(injected)
            missing=dict(content);missing.pop(p)
            with self.assertRaisesRegex(ValueError,"payload missing"):
                m.verify_bytes(missing)
            wrong_meta=dict(content)
            manifest=json.loads(wrong_meta[m.MANIFEST])
            manifest["additional_safe_elision_proven"]=True
            wrong_meta[m.MANIFEST]=json.dumps(manifest).encode()
            with self.assertRaisesRegex(ValueError,"incorrect version"):
                m.verify_bytes(wrong_meta)
            logfile=root/"real-format-fr6.log"
            counters={}
            # Known cumulative partial checkpoint: API totals are deliberately
            # not an atomic per-family physical publication partition.
            for family in ("vsF","vsI","vsB","psF","psI","psB","tex"):
                counters["raw_"+family]=10
                counters["skipped_"+family]=2 if family=="vsF" else 0
                counters["queued_"+family]=3
            counters.update(physical_blocks=5,physical_bytes=300,
                wire_records_unknown=7,checkpoint_reason=2,
                checkpoint_uid=1,checkpoint_device=1,client_pid=1234,
                reset_commands_queued=0,present_commands_queued=1)
            logfile.write_text("LDB S2 FR3 counts "+" ".join(
                f"{k}={v}" for k,v in counters.items())+"\n",encoding="utf-8")
            report=root/"report.json"
            subprocess.run([
                sys.executable,
                str(root/"module/measurement/s2_source/s2_m90_source_reduction.py"),
                "--fr6-log",str(logfile),"--out",str(report)
            ],check=True,capture_output=True,text=True,timeout=10)
            analysis=json.loads(report.read_text())
            self.assertEqual(analysis["family"]["vsF"]["existing_client_filtered"],2)
            self.assertEqual(analysis["family"]["tex"]["generic_queued"],3)
            self.assertIsNone(analysis["family"]["tex"]["native_queued"])
            self.assertIsNone(analysis["family"]["tex"]["physically_published_records_for_family"])
            self.assertEqual(analysis["confirmed_extra_elision_total"],0)
            self.assertIsNone(analysis["game_fps"])

    def test_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"S2-M90-SOURCE-READY.zip"
            m.build(output)
            with self.assertRaisesRegex(ValueError,"refuse overwrite"):
                m.build(output)

if __name__=="__main__":
    unittest.main()

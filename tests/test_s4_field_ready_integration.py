#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original M79 game ZIP + genuine S4 drop-in module integration contract.

Every positive candidate identity test uses the actual real main CI
#48927239469 original M79 ZIP bytes. Synthetic WER data are only tested as
parser fixtures and must NEVER be called actual user gameplay.
"""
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

R=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "s4_build_field_module",R/"scripts/s4_build_field_module.py")
pkg=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

fixture_spec=importlib.util.spec_from_file_location(
    "test_s4_m79_wer_archive_triage",R/"tests/test_s4_m79_wer_archive_triage.py")
fixture=importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixture)

def alter_zip(raw,changes):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows={k:z.read(k) for k in z.namelist() if not k.endswith("/")}
    for key,fn in changes.items():
        assert key in rows
        rows[key]=fn(rows[key])
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for n,v in rows.items():z.writestr(n,v)
    return out.getvalue()

def json_alter(change):
    def fn(value):
        data=json.loads(value)
        change(data)
        return json.dumps(data).encode()
    return fn

class RealOriginalS4FieldPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names=("S4_REAL_M79_GAME_CANDIDATE","S4_REAL_S4_MODULE",
               "S4_REAL_M79_S4_COMBINED")
        src=[os.environ.get(k) for k in names]
        if not all(src) or not all(Path(x).is_file() for x in src):
            raise AssertionError("require ALL three real CI original/integrated ZIPs")
        cls.candidate,cls.module,cls.combined=map(Path,src)
        cls.candidate_data=cls.candidate.read_bytes()
        cls.module_data=cls.module.read_bytes()
        cls.combined_data=cls.combined.read_bytes()

    def install_changed(self,candidate=None,module=None,allow=False):
        with tempfile.TemporaryDirectory() as t:
            original=Path(t)/"input.zip"
            overlay=Path(t)/"s4.zip"
            output=Path(t)/"out.zip"
            original.write_bytes(candidate or self.candidate_data)
            overlay.write_bytes(module or self.module_data)
            return pkg.install(original,overlay,output,allow)

    def test_actual_source_locked_original_candidate_install_verified(self):
        x=pkg.verify_install(self.combined)
        self.assertTrue(x["source_locked_known_M79_candidate"])
        self.assertTrue(x["full_integrated_payload_sha256_verified"])
        self.assertTrue(x["original_client_host_dxvk_and_bridge_conf_preserved"])
        self.assertFalse(x["improved_P99_proven"])
        self.assertFalse(x["real_game_AppHang_fixed"])
        self.assertTrue(x["gameplay_test_required_for_performance"])

    def test_every_original_game_binary_and_script_byte_is_unchanged(self):
        with zipfile.ZipFile(self.candidate) as a,zipfile.ZipFile(self.combined) as b:
            for name in a.namelist():
                if not name.endswith("/"):
                    with self.subTest(name=name):
                        self.assertEqual(a.read(name),b.read(name))
            full=json.loads(b.read(pkg.MARKER))
            self.assertEqual(set(full["complete_payload_sha256"]),
                             set(x for x in b.namelist()
                                 if not x.endswith("/") and x!=pkg.MARKER))
            self.assertEqual(full["original_candidate_zip_sha256"],
                             pkg.sha(self.candidate_data))

    def test_all_historical_missing_m79_measurement_assets_now_hashed(self):
        with zipfile.ZipFile(self.combined) as z:
            claims=json.loads(z.read(pkg.MARKER))["complete_payload_sha256"]
            for name in ("measurement/m79_collect_field.py",
                         "measurement/m78_field_suite.py",
                         "measurement/m75_presentmon_import.py",
                         "measurement/audit_m78_s3_raw_host.py",
                         "measurement/analyze_s2_fr3_client_log.py"):
                self.assertIn(name,claims)
                self.assertEqual(pkg.sha(z.read(name)),claims[name])
            self.assertIn("measurement/s4_field/run.py",claims)

    def test_source_locked_module_self_verification_after_extract(self):
        with tempfile.TemporaryDirectory() as t:
            with zipfile.ZipFile(self.module) as z:z.extractall(t)
            script=Path(t)/"measurement"/"s4_field"/"run.py"
            process=subprocess.run([sys.executable,str(script),"verify"],
                                   capture_output=True,text=True,timeout=20)
            self.assertEqual(process.returncode,0,process.stderr)
            receipt=json.loads(process.stdout)
            self.assertTrue(receipt["module_source_valid"])
            self.assertFalse(receipt["gameplay_validated"])
            self.assertGreaterEqual(receipt["contents_checked"],7)

    def test_original_pe_byte_tamper_rejected(self):
        mutated=alter_zip(self.candidate_data,{
            "bin/.l4d2bridge/d3d9vk_x64.dll":
            lambda b:b[:96]+b"BADDXVK!"+b[104:]})
        with self.assertRaisesRegex(pkg.PackageError,"candidate's listed original"):
            self.install_changed(candidate=mutated)

    def test_module_runtime_byte_tamper_rejected(self):
        mutated=alter_zip(self.module_data,{
            "measurement/s4_field/run.py":
            lambda b:b+b"\n# maliciously changed script\n"})
        with self.assertRaisesRegex(pkg.PackageError,"source hash mismatch"):
            self.install_changed(module=mutated)

    def test_candidate_unknown_source_rejected_by_default(self):
        altered=alter_zip(self.candidate_data,{
            "BUILD-INFO.json":json_alter(
                lambda d:d.__setitem__("source_sha","0"*40))})
        with self.assertRaisesRegex(pkg.PackageError,"NOT the CI-tested"):
            self.install_changed(candidate=altered)

    def test_explicit_unverified_source_not_called_ready_for_game(self):
        altered=alter_zip(self.candidate_data,{
            "BUILD-INFO.json":json_alter(
                lambda d:d.__setitem__("source_sha","0"*40))})
        r=self.install_changed(candidate=altered,allow=True)
        self.assertFalse(r["source_locked_known_M79_candidate"])
        self.assertEqual("unknown_custom_source_not_research_admissible",
                         r["future_261_compatibility"])

    def test_existing_s4_module_cannot_be_double_installed(self):
        with self.assertRaisesRegex(pkg.PackageError,"conflicts|existing"):
            self.install_changed(candidate=self.combined_data)

    def test_installer_refuses_to_overwrite_an_existing_zip(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"already.zip"
            out.write_text("must stay")
            with self.assertRaisesRegex(pkg.PackageError,"overwrite"):
                pkg.install(self.candidate,self.module,out)
            self.assertEqual("must stay",out.read_text())

    def test_modified_integrated_module_source_refused(self):
        altered=alter_zip(self.combined_data,{
            "measurement/s4_field/run.py":lambda b:b+b"\n# changed after merge\n"})
        with tempfile.TemporaryDirectory() as t:
            target=Path(t)/"altered.zip"
            target.write_bytes(altered)
            with self.assertRaisesRegex(pkg.PackageError,"payload SHA conflict"):
                pkg.verify_install(target)

    def test_original_WER_apphang_and_m79_trace_postgame_direct_executable(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            with zipfile.ZipFile(self.module) as z:z.extractall(root)
            entry=root/"measurement"/"s4_field"/"run.py"
            wer=root/"Report.wer"
            archive=root/"M79-A-original.zip"
            out=root/"review"
            wer.write_bytes(fixture.make_wer())
            archive.write_bytes(fixture.make_archive())
            task=subprocess.run([sys.executable,str(entry),"postgame",
                                "--field-zip",str(archive),
                                "--wer",str(wer),"--out",str(out)],
                                capture_output=True,text=True,timeout=25)
            self.assertEqual(task.returncode,0,task.stderr)
            receipt=json.loads((out/"s4-source-review.json").read_text())
            self.assertEqual("windows_reported_hang",
                             receipt["apphang_classification"])
            self.assertEqual(139899,
                             receipt["independent_raw_host_receipt"]["native_scalar"])
            self.assertFalse(receipt["gameplay_p99_or_fps_claim_admissible"])
            self.assertTrue(receipt["runtime_DLLs_and_bridge_conf_untouched"])
            self.assertTrue((out/"s4-wer-review.json").is_file())

    def test_wrong_Present_API_only_fails_without_half_finished_review(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            with zipfile.ZipFile(self.module) as z:z.extractall(root)
            entry=root/"measurement"/"s4_field"/"run.py"
            archive=root/"M79-A-original.zip"
            archive.write_bytes(fixture.make_archive())
            present=root/"raw-presentmon.csv"
            present.write_text("Application,ProcessID,SwapChainAddress,"
                "TimeInSeconds,MsBetweenPresents\n"
                "left4dead2.exe,19304,0x10,0,16.67\n",encoding="utf-8")
            bounds=root/"boundaries.json"
            bounds.write_text(json.dumps({"empty_start_s":0,"off_start_s":70,
                                          "on_start_s":140,"end_s":210}))
            out=root/"fail-review"
            task=subprocess.run([sys.executable,str(entry),"postgame",
                    "--field-zip",str(archive),"--out",str(out),
                    "--original-presentmon",str(present),
                    "--scenes",str(bounds),"--game-pid","19304"],
                    capture_output=True,text=True,timeout=25)
            self.assertEqual(2,task.returncode)
            self.assertIn("need exactly one actual displayed",task.stderr)
            self.assertFalse(out.exists(),
                             "failed capture must not leave a fake review")

if __name__=="__main__":unittest.main()

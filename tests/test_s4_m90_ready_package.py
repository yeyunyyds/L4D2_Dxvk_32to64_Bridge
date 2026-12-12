#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Direct S4 M90 module actually packaged with original real official261 game.

Source artifact and M88 authentic Windows x86/x64/DXVK binaries are required.
This is an executable ZIP compatibility test, NOT a real L4D2 playtest.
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

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s4_m90_ready_package as builder
import s4_m90_independent_field_audit as audit

class ReadyRealM90Deliverable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names=("S4_ORIGINAL_M88","S4_ORIGINAL_M90","S4_MODULE_M90","S4_FULL_M90")
        val=[os.environ.get(n) for n in names]
        if any(not s or not Path(s).is_file() for s in val):
            raise AssertionError("original M88 and M90 game artifacts and BOTH ready ZIPs required")
        cls.old,cls.new,cls.module,cls.full=map(Path,val)

    def test_source_locked_original_game_same_full_files(self):
        out=builder.verify(self.full,self.module,self.new)
        self.assertTrue(out["source_locked"])
        self.assertTrue(out["unchanged_game_binary_config_and_original_M90_receipts"])
        self.assertIsNone(out["real_game_FPS_gain"])
        self.assertGreaterEqual(out["verified_integrated_members"],22)

    def test_all_old_M90_game_files_including_original_configs_equal(self):
        outer=audit.checked_zip(self.new.read_bytes())
        old=audit.checked_zip(outer[audit.M90_NESTED])
        now=audit.checked_zip(self.full.read_bytes())
        for p,b in old.items():
            with self.subTest(path=p):
                self.assertEqual(b,now[p])
        self.assertEqual(old["bin/.l4d2bridge/bridge.conf"],
                         now["bin/.l4d2bridge/bridge.conf"])

    def test_C_v4_diagnostic_only_changes_M85_one_key(self):
        data=audit.checked_zip(self.full.read_bytes())
        before=data["measurement/configs/C.conf"].decode()
        after=data[builder.C_AUDIT].decode()
        b=audit.conf_data(before)
        a=audit.conf_data(after)
        self.assertEqual({k for k in a if a.get(k)!=b.get(k)},
                         {"experimental.m85RouteAudit"})
        self.assertEqual("True",a["experimental.m85RouteAudit"])
        self.assertEqual("False",a["experimental.m80ShaderV5"])
        self.assertEqual("False",a["experimental.m84S3Telemetry"])

    def test_s4_module_can_be_imported_onto_existing_M90_game_without_DLL_swap(self):
        data=audit.checked_zip(self.module.read_bytes())
        self.assertEqual(set(data),set(builder.ALLOWED_MODULE_PATHS)|
                         {builder.DROPIN})
        self.assertTrue(data[builder.FIELD_SCRIPT].startswith(b"#!/usr/bin/env python3"))
        full=audit.checked_zip(self.full.read_bytes())
        for name in data:
            self.assertEqual(data[name],full[name])

    def test_config_or_native_DLL_mutation_after_pack_rejected(self):
        original=audit.checked_zip(self.full.read_bytes())
        original["measurement/configs/C.conf"]+=b"\n# operator changed after hash\n"
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"bad.zip"
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
                for n,v in original.items():z.writestr(n,v)
            with self.assertRaisesRegex(builder.InvalidM90Package,
                                        "payload mutated"):
                builder.verify(path)

    def test_payload_m90_source_identity_tamper_rejected(self):
        original=audit.checked_zip(self.full.read_bytes())
        data=json.loads(original["M90-FULL-PAYLOAD.json"])
        data["accepted_source_commit"]="0"*40
        original["M90-FULL-PAYLOAD.json"]=audit.jb(data)
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"bad.zip"
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
                for n,v in original.items():z.writestr(n,v)
            with self.assertRaisesRegex(builder.InvalidM90Package,
                                        "payload mutated"):
                builder.verify(path)

    def test_packed_real_m90_binary_not_a_game_performance_claim(self):
        d=audit.checked_zip(self.full.read_bytes())
        receipt=json.loads(d[builder.MANIFEST])
        self.assertIsNone(receipt["gameplay_performance_P99_gain"])
        self.assertFalse(receipt["actual_game_v4_proven"])
        self.assertTrue(receipt["M85_typed_proof_requires_explicit_C_v4_evidence_mode"])
        self.assertTrue(receipt["M75_unisolated_always_on_counts_overhead_unknown"])

    def test_direct_module_original_synthetic_A_case_runs_on_native_python(self):
        old=audit.checked_zip(self.old.read_bytes())
        name=next(p for p in old if "a-native-scalar-261" in p and
                  p.endswith("bridge-host-x64.log"))
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            full=audit.checked_zip(self.full.read_bytes())
            for name2 in (builder.FIELD_SCRIPT,"measurement/m75_presentmon_import.py"):
                path=root/name2
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(full[name2])
            host=root/"original-fixture-Host.log"
            host.write_bytes(old[name])
            result=root/"s4-A-original"
            task=subprocess.run([sys.executable,
                                 str(root/builder.FIELD_SCRIPT),"one-run",
                                 "--host-log",str(host),
                                 "--mode","A","--out",str(result)],
                                capture_output=True,text=True,timeout=15)
            self.assertEqual(task.returncode,0,task.stderr)
            proof=json.loads((result/"S4-M90-SINGLE-RUN-VERDICT.json").read_text())
            self.assertEqual("scalar_route_verified",
                    proof["game_receipt"]["C_v4_receiver_proof_status"])
            self.assertFalse(proof["gameperformance_gain_claim"])
            self.assertTrue((result/"original-Host.log").exists())

    def test_direct_module_rejects_wrong_config_route_from_original_synthetic_C(self):
        old=audit.checked_zip(self.old.read_bytes())
        path=next(x for x in old if "c-texture-v4-261" in x and
                  x.endswith("bridge-host-x64.log"))
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            scripts=audit.checked_zip(self.module.read_bytes())
            host=root/"C-synthetic-Host.log"
            host.write_bytes(old[path])
            runner=root/"s4_m90.py"
            runner.write_bytes(scripts[builder.FIELD_SCRIPT])
            result=root/"wrong-mode"
            run=subprocess.run([sys.executable,str(runner),"one-run",
                    "--host-log",str(host),"--mode","A","--out",str(result)],
                    capture_output=True,text=True,timeout=15)
            self.assertEqual(2,run.returncode)
            self.assertFalse(result.exists())

    def test_direct_M91_game_pilot_matrix_and_M97_plan_are_source_locked(self):
        game=audit.checked_zip(self.full.read_bytes())
        module=audit.checked_zip(self.module.read_bytes())
        for name in (builder.M91_RUN,builder.M91_ORIGINAL,
                     builder.M91_MATRIX,builder.M97_PLAN):
            self.assertIn(name,game)
            self.assertEqual(module[name],game[name])
        original=json.loads(game[builder.M91_ORIGINAL])
        matrix=json.loads(game[builder.M91_MATRIX])
        plan=json.loads(game[builder.M97_PLAN])
        self.assertEqual(2,len(original["observations"]))
        self.assertIsNone(matrix["rows"][0]["confirmed_typed_v4_game_draws"])
        self.assertIsNone(matrix["rows"][1]["real_display_P99_ms"])
        self.assertFalse(matrix["valid_A_C_Cv5_paired_performance_claim"])
        self.assertEqual(["A","A"],plan["order"][0]["positions"])
        self.assertEqual(["A","C+Shader-v5"],plan["order"][1]["positions"])
        self.assertEqual(["C","C+Shader-v5"],plan["order"][2]["positions"])
        self.assertTrue(plan["no_runtime_optimization_candidate_approved"])
        self.assertTrue(plan["no_extra_independent_S4_install_or_game_test"])

    def test_direct_M91_CI_summary_can_execute_in_unpacked_real_game_ZIP(self):
        contents=audit.checked_zip(self.full.read_bytes())
        with tempfile.TemporaryDirectory() as td:
            home=Path(td)/"measurement"
            home.mkdir()
            for name in (builder.M91_RUN,builder.M91_ORIGINAL,
                         builder.FIELD_SCRIPT):
                (home/Path(name).name).write_bytes(contents[name])
            script=home/"s4_m91.py"
            index=home/"S4-M91-EXISTING-ISSUE53-OBSERVATIONS.json"
            for cmd in ("matrix","preregister"):
                out=home/(cmd+".json")
                p=subprocess.run([sys.executable,str(script),cmd,
                    "--index",str(index),"--out",str(out)],
                    capture_output=True,text=True,timeout=15)
                self.assertEqual(0,p.returncode,p.stderr)
                data=json.loads(out.read_text(encoding="utf-8"))
                self.assertFalse(data.get("valid_A_C_Cv5_paired_performance_claim",False))

    def test_reinstall_same_original_output_refused(self):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)
            full=base/"already.zip"
            module=base/"overlay.zip"
            full.write_bytes(self.full.read_bytes())
            module.write_text("original")
            with self.assertRaisesRegex(builder.InvalidM90Package,"overwrite"):
                builder.build(self.new,self.old,full,module,"a"*40)
            self.assertEqual("original",module.read_text())

if __name__=="__main__":unittest.main()

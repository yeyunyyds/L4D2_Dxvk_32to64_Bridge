#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 original M79 genuine source+package CI replay and tamper controls.

REQUIRES both exact real GitHub CI artifacts. No synthetic process trace is
used to award a route or OOM fix pass. Never infer game AppHang resolution.
"""
import importlib.util
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

S=Path(__file__).resolve().parents[1]/"scripts"/"s4_m79_original_package_audit.py"
spec=importlib.util.spec_from_file_location("s4_m79_original_package_audit",S)
aud=importlib.util.module_from_spec(spec)
spec.loader.exec_module(aud)

def patch_zip(data,edits):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        source={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
    for name,fn in edits.items():
        assert name in source, "source entry does not exist: "+name
        source[name]=fn(source[name])
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for n,v in source.items():z.writestr(n,v)
    return output.getvalue()

def patch_json(action):
    def f(original):
        data=json.loads(original)
        action(data)
        return json.dumps(data).encode()
    return f

class ActualM79OriginalPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        a=os.environ.get("S4_M79_ORIGINAL_CI_SOURCE")
        b=os.environ.get("S4_M79_ORIGINAL_PACKAGE")
        if not a or not b or not Path(a).is_file() or not Path(b).is_file():
            raise AssertionError("must download both original main M79 real CI ZIPs")
        cls.source=Path(a).read_bytes()
        cls.package=Path(b).read_bytes()

    def recompute(self,source=None,package=None):
        with tempfile.TemporaryDirectory() as temp:
            a=Path(temp)/"original-real-ci.zip"
            b=Path(temp)/"original-game-package.zip"
            a.write_bytes(source if source is not None else self.source)
            b.write_bytes(package if package is not None else self.package)
            return aud.audit(a,b)

    def corrupt_source(self,changes):
        return self.recompute(source=patch_zip(self.source,changes))

    def corrupt_inner(self,changes,also_outer=True):
        path=aud.PACKAGE_ENTRY
        updates={path:lambda blob:patch_zip(blob,changes)}
        if also_outer:
            with zipfile.ZipFile(io.BytesIO(self.package)) as outer:
                entries=set(outer.namelist())
            for name,fn in changes.items():
                outer_name=aud.OUTER_PREFIX+name
                if outer_name in entries:
                    updates[outer_name]=fn
        return self.recompute(package=patch_zip(self.package,updates))

    def test_actual_real_seven_modes_and_exact_known_file_hashes(self):
        result=self.recompute()
        self.assertTrue(result["genuine_x86_to_x64_to_dxvk_seven_modes_pass"])
        self.assertTrue(result["verified_actual_dxvk_v3_v4_separate_receivers"])
        self.assertTrue(result["verified_original_game_candidate_binary_hash_subset"])
        self.assertEqual(7,len(result["actual_modes"]))
        self.assertEqual([0,0,0,0,8,0,8],
                         [r["direct"] for r in result["actual_modes"]])
        self.assertEqual([8,8,8,8,0,8,0],
                         [r["scalar"] for r in result["actual_modes"]])
        self.assertIsNone(result["game_presented_p99_ms"])
        self.assertFalse(result["field_client_apphang_recovery_proven"])

    def test_original_m79_package_has_untracked_measurement_scripts(self):
        result=self.recompute()
        payload=result["package"]
        self.assertEqual("M77",payload["build_info_milestone"])
        self.assertEqual(7,len(payload["untracked_payload_files"]))
        self.assertEqual(5,len(payload["untracked_executable_or_measurement_scripts"]))
        self.assertFalse(payload["full_package_payload_hash_inventory_complete"])
        self.assertFalse(payload["measurement_code_fully_digest_pinned"])
        self.assertFalse(result["full_package_source_integrity_attested"])
        self.assertEqual("167f9de161a4f1b71a5e53f6202ac3d241952ae1",
                         payload["old_custom_dxvk_upstream"])

    def test_original_m79_oom_test_export_binary_is_real(self):
        result=self.recompute()
        self.assertTrue(result["package"]["has_m79_oom_injection_export"])
        self.assertEqual("48927239469",result["package"]["ci_run"])
        self.assertEqual("ca34f220120cc8c730fb900c020c362e3fbebf08",
                         result["package"]["source_sha"])

    def test_original_client_pe_byte_changed_rejected(self):
        name="bin/dxvk_d3d9.dll"
        with self.assertRaisesRegex(aud.InvalidM79,"ZIP file hash"):
            self.corrupt_inner({name:lambda b:b[:100]+b"12345678"+b[108:]})

    def test_original_custom_dxvk_pe_byte_changed_rejected(self):
        name="bin/.l4d2bridge/d3d9vk_x64.dll"
        with self.assertRaisesRegex(aud.InvalidM79,"ZIP file hash"):
            self.corrupt_inner({name:lambda b:b[:100]+b"00000000"+b[108:]})

    def test_wrong_m79_oom_upstream_version_rejected(self):
        with self.assertRaisesRegex(aud.InvalidM79,"OOM research overlay"):
            self.corrupt_source({"m79-oom-guard-overlay.json":
                patch_json(lambda d:d.__setitem__(
                    "dxvk_upstream_pin",aud.DXVK_NEW_UPSTREAM))})

    def test_false_oom_gameplay_validated_rejected(self):
        with self.assertRaisesRegex(aud.InvalidM79,"OOM research overlay"):
            self.corrupt_source({"m79-oom-guard-overlay.json":
                patch_json(lambda d:d.__setitem__("gameplay_validated",True))})

    def test_original_source_frame_checksum_tampered_rejected(self):
        def changed(rows):
            rows[4]["frames"]["3"]["hash"]="0"*16
        with self.assertRaisesRegex(aud.InvalidM79,"full-frame"):
            self.corrupt_source({"c66-process-evidence/c66-results.json":
                patch_json(changed)})

    def test_m79_route_receipt_forged_on_disk_rejected(self):
        with zipfile.ZipFile(io.BytesIO(self.source)) as z:
            path=next(x for x in z.namelist()
                      if "texture-v4-upload-v5" in x and
                      x.endswith("bridge-host-x64.log"))
        with self.assertRaisesRegex(aud.InvalidM79,"bounded Host executed"):
            self.corrupt_source({path:lambda b:b.replace(
                b'"direct":8',b'"direct":7',1)})

    def test_m79_backend_receiver_marker_absent_rejected(self):
        with zipfile.ZipFile(io.BytesIO(self.source)) as z:
            path=next(x for x in z.namelist()
                      if "texture-v4-upload-v5" in x and
                      x.endswith("bridge-host-x64.log"))
        with self.assertRaisesRegex(aud.InvalidM79,"receiver markers"):
            self.corrupt_source({path:lambda b:b.replace(
                b"M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
                b"FAKE_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",1)})

    def test_wrong_embedded_source_ci_sha_rejected(self):
        with self.assertRaisesRegex(aud.InvalidM79,"source run/build"):
            self.corrupt_inner({"BUILD-INFO.json":
                patch_json(lambda d:d.__setitem__("source_sha","0"*40))})

    def test_wrong_c66_hash_with_matching_file_but_old_package_rejected(self):
        def changed(rows):
            rows[0]["client_log"]+="\nsynthetic extra line"
        with self.assertRaisesRegex(aud.InvalidM79,"source run/build"):
            self.corrupt_source({"c66-process-evidence/c66-results.json":
                patch_json(changed)})

    def test_outer_measurement_script_divergence_rejected(self):
        name="measurement/m79_collect_field.py"
        out=aud.OUTER_PREFIX+name
        with self.assertRaisesRegex(aud.InvalidM79,"measurement script differs"):
            self.recompute(package=patch_zip(self.package,{
                out:lambda b:b+b"\n# outer corrupted only\n"}))

    def test_untracked_script_can_change_without_changing_build_info(self):
        # Positive proof of the existing provenance weakness: change an
        # untracked .py BOTH inside and outer. Old M77 files_sha256 has
        # no digest for this script. The verdict MUST stay incomplete.
        name="measurement/m79_collect_field.py"
        old=self.recompute()
        new=self.corrupt_inner({name:lambda b:b+b"\n# tamper canary only\n"})
        self.assertTrue(old["verified_original_game_candidate_binary_hash_subset"])
        self.assertTrue(new["verified_original_game_candidate_binary_hash_subset"])
        self.assertFalse(new["full_package_source_integrity_attested"])
        self.assertNotEqual(
            old["package"]["observed_untracked_file_sha256_not_in_build_info"][name],
            new["package"]["observed_untracked_file_sha256_not_in_build_info"][name])
        self.assertEqual(old["package"]["dxvk_sha256"],new["package"]["dxvk_sha256"])
        self.assertEqual(old["package"]["original_evidence_sha256"],
                         new["package"]["original_evidence_sha256"])

    def test_gameplay_fps_flag_forgery_rejected(self):
        with self.assertRaisesRegex(aud.InvalidM79,"falsely promotes"):
            self.corrupt_inner({"BUILD-INFO.json":
                patch_json(lambda d:d.__setitem__("gameplay_validated",True))})

if __name__=="__main__":unittest.main()

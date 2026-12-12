#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tamper controls against genuine M77 two *independent* downloaded archives.

Never substitute generated proof or fake PE for the original real-artifact
positive control. Only corrupt one component and demand fail-closed.
"""
import importlib.util
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

AUDIT=Path(__file__).resolve().parents[1]/"scripts"/"s4_m77_joint_package_audit.py"
spec=importlib.util.spec_from_file_location("s4_m77_joint_package_audit",AUDIT)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def alter_zip(data, edits):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
    for name, fn in edits.items():
        assert name in entries, "mutated source file missing: "+name
        entries[name]=fn(entries[name])
    target=io.BytesIO()
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in entries.items():z.writestr(n,b)
    return target.getvalue()

def change_json(func):
    def process(data):
        d=json.loads(data)
        func(d)
        return json.dumps(d).encode()
    return process

class ActualM77TwoArtifactMutation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s=os.environ.get("S4_M77_ORIGINAL_SOURCE_ARTIFACT")
        p=os.environ.get("S4_M77_ORIGINAL_GAME_PACKAGE_ARTIFACT")
        if not s or not p or not Path(s).is_file() or not Path(p).is_file():
            raise AssertionError("require BOTH actual M77 CI source/package archives")
        cls.source_path=Path(s)
        cls.package_path=Path(p)
        cls.source_bytes=cls.source_path.read_bytes()
        cls.package_bytes=cls.package_path.read_bytes()

    def corrupt(self,src=None,pkg=None):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"source.zip",Path(d)/"candidate.zip"
            a.write_bytes(alter_zip(self.source_bytes,src or {}) if src
                          else self.source_bytes)
            b.write_bytes(alter_zip(self.package_bytes,pkg or {}) if pkg
                          else self.package_bytes)
            return m.audit(a,b)

    def inner_modify(self, edits):
        # Mutate BOTH the nested ZIP and its advertised top-level sidecars.
        # Otherwise the independent first-layer sidecar check rejects early
        # and does not exercise deeper SHA, switches or attestation checks.
        outputs={"m77-verified-game-candidate.zip":
                 lambda b:alter_zip(b,edits)}
        for name, transform in edits.items():
            if name in ("BUILD-INFO.json","M76-MODES.json",
                        "M77-ROUTE-ATTESTATION.json"):
                outputs["m77-verified-game-candidate/"+name]=transform
        return outputs

    def test_actual_original_joint_seven_modes_pass(self):
        x=self.corrupt()
        self.assertTrue(x["same_actual_source_and_candidate"])
        self.assertEqual(7,x["genuine_x86_x64_host_custom_dxvk_modes"])
        self.assertTrue(x["M74_v4_and_M71_v3_receiver_separate"])
        self.assertEqual([0,0,0,0,8,0,8],
                         [v["direct"] for v in x["modes"]])
        self.assertEqual([8,8,8,8,0,8,0],
                         [v["native_scalar"] for v in x["modes"]])
        self.assertEqual([(43,336)]*5+[(53,402)]*2,
                         [(v["uid_first"],v["uid_last"]) for v in x["modes"]])
        self.assertIsNone(x["actual_game_fps_gain_percent"])
        self.assertFalse(x["admissible_game_performance_conclusion"])

    def test_package_original_source_hash_match_rejected_on_row_change(self):
        with self.assertRaisesRegex(m.Rejection,"Host route|Host M75|source|receipt"):
            self.corrupt(src={"c66-process-evidence/c66-results.json":
                change_json(lambda d:d[0]["m75_host_summary"].__setitem__(
                    "direct",1))})

    def test_real_host_scalar_replay_rejected(self):
        def replace_log(z):
            with zipfile.ZipFile(io.BytesIO(z)) as f:
                name=next(n for n in f.namelist() if
                          "texture-v4-upload-v5" in n and
                          n.endswith("bridge-host-x64.log"))
            return alter_zip(z,{name:lambda b:b+b"\nM73_SCALAR_ROUTE_PRE_RESET_DRAW\n"})
        with self.assertRaisesRegex(m.Rejection,"replay|Direct Draw"):
            self.corrupt(src={
              next(n for n in zipfile.ZipFile(io.BytesIO(self.source_bytes)).namelist()
                   if "texture-v4-upload-v5" in n and n.endswith("bridge-host-x64.log")):
              lambda b:b+b"\nM73_SCALAR_ROUTE_PRE_RESET_DRAW\n"})

    def test_actual_v4_receiver_receipt_missing_rejected(self):
        name=next(n for n in zipfile.ZipFile(io.BytesIO(self.source_bytes)).namelist()
                  if "texture-v4-upload-v5" in n and n.endswith("bridge-host-x64.log"))
        with self.assertRaisesRegex(m.Rejection,"v4 receiver"):
            self.corrupt(src={name:lambda b:b.replace(
                b"M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",
                b"FAKE_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED",1)})

    def test_real_host_uid_texture_sequence_conflict(self):
        name=next(n for n in zipfile.ZipFile(io.BytesIO(self.source_bytes)).namelist()
                  if "texture-scalar-upload-v5" in n and n.endswith("bridge-host-x64.log"))
        with self.assertRaisesRegex(m.Rejection,"M75 raw receipt|UID"):
            self.corrupt(src={name:lambda b:b.replace(
                b'"first_draw_uid":53',b'"first_draw_uid":43',1)})

    def test_wrong_package_sidecar_hash_rejected(self):
        with self.assertRaisesRegex(m.Rejection,"outer sidecar"):
            self.corrupt(pkg={"m77-verified-game-candidate/BUILD-INFO.json":
              lambda b:b.replace(b'"milestone": "M77"',b'"milestone": "fake"')})

    def test_wrong_original_ci_source_rejected(self):
        with self.assertRaisesRegex(m.Rejection,"same true seven-mode"):
            self.corrupt(pkg=self.inner_modify({"BUILD-INFO.json":
              change_json(lambda d:d.__setitem__("source_sha","0"*40))}))

    def test_m77_attestation_route_mismatch_rejected(self):
        with self.assertRaisesRegex(m.Rejection,"Host route receipt"):
            self.corrupt(pkg=self.inner_modify({
                "M77-ROUTE-ATTESTATION.json":
                change_json(lambda d:d["raw_receipts"]["texture-v4-upload-v5"].__setitem__(
                    "direct",7))}))

    def test_m77_package_pe_byte_change_refused(self):
        with self.assertRaisesRegex(m.Rejection,"packaged file hash"):
            self.corrupt(pkg=self.inner_modify({
                "bin/.l4d2bridge/L4D2Bridge64.exe":
                lambda b:b[:-10]+b"xxxxxxxxxx"}))

    def test_m77_package_dxvk_export_or_sha_change_refused(self):
        with self.assertRaisesRegex(m.Rejection,"packaged file hash"):
            self.corrupt(pkg=self.inner_modify({
                "bin/.l4d2bridge/d3d9vk_x64.dll":
                lambda b:b[:-10]+b"0123456789"}))

    def test_original_mode_v4_route_downgrade_refused(self):
        with self.assertRaisesRegex(m.Rejection,"M74 original v4|M75 raw receipt"):
            self.corrupt(src={"c66-process-evidence/c66-results.json":
                change_json(lambda d:d[6]["m74_texture_v4"].__setitem__("enabled",False))})

    def test_m77_per_draw_proof_flag_in_game_bundle_refused(self):
        with self.assertRaisesRegex(m.Rejection,"expensive proof"):
            def flag(d):
                d["common_environment"]["LDB_M73_ROUTE_PROOF"]="1"
            self.corrupt(pkg=self.inner_modify({
                "M76-MODES.json":change_json(flag)}))

    def test_m77_game_candidate_source_digest_rejected(self):
        with self.assertRaisesRegex(m.Rejection,"same true seven-mode"):
            self.corrupt(pkg=self.inner_modify({"BUILD-INFO.json":
                change_json(lambda d:d.__setitem__(
                    "seven_mode_evidence_sha256","0"*64))}))

    def test_unsupportive_ab_mode_config_rejected(self):
        with self.assertRaisesRegex(m.Rejection,"A/B feature"):
            def changed(d):
                d["profiles"]["direct-v3-v5"]["environment"][
                    "LDB_C51_DXVK_RESOURCES"]="0"
            self.corrupt(pkg=self.inner_modify({
                "M76-MODES.json":change_json(changed)}))

    def test_runtime_host_provenance_guard(self):
        name=next(n for n in zipfile.ZipFile(io.BytesIO(self.source_bytes)).namelist()
                  if "ordinary-host" in n and n.endswith("session-info.txt"))
        with self.assertRaisesRegex(m.Rejection,"process architecture"):
            self.corrupt(src={name:lambda b:b.replace(
                b"role=client pid=",b"role=client pid=",1)
                .replace(b"bits=32",b"bits=64",1)})

if __name__=="__main__":
    unittest.main()

# SPDX-License-Identifier: MIT
"""Offline fail-closed original M79+S2 FR6 complete game ZIP acceptance."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "fr6_packer",ROOT/"scripts/package_s2_fr6_m79_ready.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
SRC="a"*40

class ReadyTests(unittest.TestCase):
    def make_fixture(self,root):
        stage=root/"stage";stage.mkdir()
        values={key:(b"MZ"+key.encode()) for key in m.REQUIRED_BINARY}
        values.update({k:b"ordinary field data" for k in m.REQUIRED_FIELD})
        values["bin/.l4d2bridge/bridge.conf"]=(
            b"client.s2Fr6Counters = False\nexperimental.m78Profile = A\n")
        values["BUILD-INFO.json"]=json.dumps({
            "source_sha":SRC,"gameplay_validated":False,
            "build_id":"ldb-pscs-c53-host+fixture",
            "files_sha256":{k:m.sha(values[k]) for k in m.REQUIRED_BINARY},
        }).encode()
        receipt=root/"bridge-receipt.json"
        receipt.write_text(json.dumps({
            "variant":"pscs-native-c53-dxvk-shared-host",
            "s2_fr6_ready_source_locked":True,
            "s2_fr6_client_log_post_unlock":True,
            "s2_fr6_client_bridge_conf_key":"client.s2Fr6Counters",
            "s2_fr6_client_runtime_default_on":False,
            "s2_fr6_client_source_sha256":"b"*64,
            "build_id":"ldb-pscs-c53-host+fixture",
            "files":{k:m.sha(values[k]) for k in m.REQUIRED_BINARY[:3]}
        }),encoding="utf-8")
        for name,val in values.items():
            p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(val)
        return stage,receipt

    def test_all_files_protected_and_same_matched_triplet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage,receipt=self.make_fixture(root)
            out=root/"S2-FR6-READY.zip"
            result=m.create(stage,receipt,out,SRC)
            self.assertTrue(out.exists())
            self.assertTrue((root/"S2-FR6-READY.zip.sha256").is_file())
            self.assertEqual(result["actual_game_tested"],False)
            self.assertEqual(set(result["all_payload_files_sha256"]),
                             {p.relative_to(stage).as_posix()
                              for p in stage.rglob("*") if p.is_file()})
            import zipfile
            with zipfile.ZipFile(out) as z:
                data={name:z.read(name) for name in z.namelist()}
            self.assertEqual(m.verify_content(data)["schema"],m.SCHEMA)
            tampered=dict(data)
            name="measurement/analyze_s2_fr3_client_log.py"
            tampered[name]=tampered[name]+b"# silent script mutation\n"
            with self.assertRaisesRegex(ValueError,"tampered payload"):
                m.verify_content(tampered)
            extra=dict(data);extra["measurement/unattested.py"]=b"print(1)"
            with self.assertRaisesRegex(ValueError,"missing/unattested"):
                m.verify_content(extra)
            missing=dict(data);missing.pop("measurement/m79_collect_field.py")
            with self.assertRaises(ValueError):m.verify_content(missing)

    def test_bad_pair_or_enabled_by_default_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage,receipt=self.make_fixture(root)
            conf=stage/"bin/.l4d2bridge/bridge.conf"
            conf.write_text("client.s2Fr6Counters = True\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"MUST start"):
                m.collect(stage,receipt,SRC)
            conf.write_text("client.s2Fr6Counters = False\n",encoding="utf-8")
            bridge=json.loads(receipt.read_text())
            bridge["s2_fr6_client_runtime_default_on"]=True
            receipt.write_text(json.dumps(bridge))
            with self.assertRaisesRegex(ValueError,"Client config/lock"):
                m.collect(stage,receipt,SRC)
            bridge["s2_fr6_client_runtime_default_on"]=False
            bridge["files"]["bin/dxvk_d3d9.dll"]="a"*64
            receipt.write_text(json.dumps(bridge))
            with self.assertRaisesRegex(ValueError,"SHA incompatible"):
                m.collect(stage,receipt,SRC)

    def test_wrong_source_duplicate_manifest_missing_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage,receipt=self.make_fixture(root)
            with self.assertRaisesRegex(ValueError,"another source SHA"):
                m.collect(stage,receipt,"f"*40)
            (stage/m.MANIFEST).write_text("{}")
            with self.assertRaisesRegex(ValueError,"old manifest"):
                m.collect(stage,receipt,SRC)
            (stage/m.MANIFEST).unlink()
            (stage/"measurement/m79_collect_field.py").unlink()
            with self.assertRaisesRegex(ValueError,"incomplete matched"):
                m.collect(stage,receipt,SRC)

if __name__=="__main__":
    unittest.main()

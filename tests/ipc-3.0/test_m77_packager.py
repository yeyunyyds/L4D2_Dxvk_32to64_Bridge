#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic M77 provenance/refusal fixtures; NEVER actual game measurements."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import test_m76_packager as fixtures
m76 = fixtures.m76

def seven_attested():
    """Fake in-memory shape matching actual Host summary, for rejection tests."""
    rows=fixtures.seven_mode_fixture()
    for j,row in enumerate(rows):
        direct = row["mode"] in ("direct-draw-upload-v5",
                                "texture-v4-upload-v5")
        row["m75_host_summary"]={
            "schema":"ldb.m75.host-route.v1",
            "source":"bounded_session_summary",
            "observer_mode":"summary",
            "session_id":f"fake-fixture-{j}",
            "host_pid":1200+j,
            "device_id":str(10000+j),
            "direct":8 if direct else 0,
            "native_scalar":0 if direct else 8,
            "generic_scalar":0,"executed_draws":8,
            "duplicate_uid_count":0,"different_device_draws":0,
            "reset_count":1,"reset_epochs":[0,1],
            "reset_overflow":False,
            "first_draw_uid":12,"last_draw_uid":101,
        }
    return rows

class M77Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.bridge=self.root/"dist"
        self.bridge.mkdir()
        self.dxvk=self.root/"custom-dxvk.dll"
        self.config=self.root/"bridge.conf"
        self.config.write_text(fixtures.CONFIG)
        self.evidence=self.root/"c66-results.json"
        self.rows=seven_attested()
        self.write_receipts()
        self.valid_dxvk()
        self.info={
            "variant":"pscs-native-c53-dxvk-shared-host",
            "gameplay_validated":False,
            "source_commit":fixtures.SOURCE_SHA,
            "host_direct_compiler_verified":True,
            "host_shared_snapshot_compiler_verified":True,
            "m75_host_route_summary_source_locked":True,
            "m75_minimal_receipt_always_on":True,
            "build_id":fixtures.BUILD,
            "files":{}
        }
        for name,arch in m76.BRIDGE_BINARIES.items():
            data=fixtures.fake_pe(arch,fixtures.BUILD)
            dest=self.bridge/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            self.info["files"][name]=hashlib.sha256(data).hexdigest()
        self.write_info()

    def valid_dxvk(self):
        self.dxvk.write_bytes(fixtures.fake_pe(
            0x8664,"LdbDxvkQueryResourceDrawBatchV3",
            "LdbDxvkQueryBufferUploadsV5",
            "LdbDxvkQueryTextureDrawBatchV4"))

    def write_receipts(self):
        self.evidence.write_text(json.dumps(self.rows))

    def write_info(self):
        (self.bridge/"BUILD-INFO.json").write_text(json.dumps(self.info))

    def pack(self,name="m77"):
        return m76.build(self.bridge,self.dxvk,self.config,self.evidence,
                         self.root/name,fixtures.SOURCE_SHA,"synthetic-test",
                         require_m75=True)

    def test_genuine_shaped_but_synthetic_seven_mode_route_input(self):
        self.assertEqual(7,len(m76.validate_evidence(self.rows)["modes"]))
        self.assertEqual(7,m76.validate_m75_host_evidence(
            self.rows)["mode_count"])
        self.assertTrue(self.pack().is_file())
        out=self.root/"m77"
        info=json.loads((out/"BUILD-INFO.json").read_text())
        self.assertEqual("M77",info["milestone"])
        self.assertTrue(info["m75_bounded_host_route_attested_in_real_paired_fixture"])
        self.assertTrue(info["m75_gameplay_route_attestation_still_required"])
        self.assertTrue((out/"M77-ROUTE-ATTESTATION.json").is_file())
        for check in ("m75_review.py","m75_host_attest.py","m75_timeline.py",
                      "M75-REAL-GAME-EVIDENCE-CONTRACT.md"):
            name="measurement/"+check
            raw=(out/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             info["files_sha256"][name])
        self.assertTrue(info["m75_independent_reviewers_bundled"])
        modes=json.loads((out/"M76-MODES.json").read_text())
        self.assertEqual("1",modes["common_environment"]["LDB_M75_SUMMARY"])
        self.assertEqual("0",modes["common_environment"]["LDB_M73_ROUTE_PROOF"])
        self.assertEqual("0",modes["common_environment"]["LDB_M74_TEXTURE_V4"])
        self.assertEqual("1",modes["profiles"]["texture-v4-v5"]["environment"]
                         ["LDB_M74_TEXTURE_V4"])

    def test_never_accept_fabricated_route_or_reset_as_a_game_result(self):
        for field,value,msg in (
            ("direct",1,"miscount"),
            ("executed_draws",9,"miscount"),
            ("duplicate_uid_count",1,"miscount"),
            ("different_device_draws",1,"miscount"),
            ("reset_count",0,"Reset"),
            ("reset_overflow",True,"Reset"),
            ("last_draw_uid",0,"UID"),
            ("session_id","","session"),
            ("observer_mode","off","receipt"),
            ("source","config-file-claim","receipt"),
        ):
            rows=copy.deepcopy(self.rows)
            rows[6]["m75_host_summary"][field]=value
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError,msg):
                    m76.validate_m75_host_evidence(rows)

    def test_all_seven_sessions_and_v4_exports_required(self):
        rows=copy.deepcopy(self.rows)
        del rows[-1]["m75_host_summary"]
        with self.assertRaisesRegex(ValueError,"missing actual x64 Host"):
            m76.validate_m75_host_evidence(rows)
        self.dxvk.write_bytes(fixtures.fake_pe(
            0x8664,"LdbDxvkQueryResourceDrawBatchV3",
            "LdbDxvkQueryBufferUploadsV5"))
        with self.assertRaisesRegex(ValueError,"DXVK v4 export"):
            self.pack("no-v4")
        self.valid_dxvk()
        self.info["m75_host_route_summary_source_locked"]=False
        self.write_info()
        with self.assertRaisesRegex(ValueError,"observer not included"):
            self.pack("no-host-observer")

    def test_refuse_unsuccessful_or_unattributed_real_process(self):
        rows=copy.deepcopy(self.rows)
        rows[5]["success"]=False
        with self.assertRaisesRegex(ValueError,"did not complete"):
            m76.validate_evidence(rows)
        rows=copy.deepcopy(self.rows)
        rows[6]["m75_host_summary"]["native_scalar"]=1
        with self.assertRaisesRegex(ValueError,"miscount"):
            m76.validate_m75_host_evidence(rows)
        rows=copy.deepcopy(self.rows)
        rows[6]["m73_route_audit"]["post_reset"]["scalar_draw_handlers"]=1
        with self.assertRaisesRegex(ValueError,"routing"):
            m76.validate_evidence(rows)

if __name__=="__main__":
    unittest.main()

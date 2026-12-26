# SPDX-License-Identifier: MIT
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_pscs_c49_receipt as c49

class TestC49Receipt(unittest.TestCase):
    def setUp(self):
        self.data={rel:("public repo source "+rel).encode() for rel in c49.FILES}
        self.data["src/util/util_bridgecommand.cpp"]+=b" LDB_PSCS_C49_AUDIT "
        self.data["src/client/d3d9_device.cpp"]+=b" LDB_C49_SHADER_NOTE "
        self.receipt={"variant":"pscs-native","gameplay_validated":False,
                      "protocol_source_sha256":"1"*64,
                      "source_hashes":{".deps/dxvk-remix/bridge/"+key:hashlib.sha256(value).hexdigest()
                                       for key,value in self.data.items()}}
    def test_provenance_and_no_game_promotion(self):
        r=c49.frozen(self.receipt,self.data)
        self.assertEqual(r["variant"],"pscs-native-c49-audit")
        self.assertTrue(r["audit_read_only"])
        self.assertFalse(r["audit_default_enabled"])
        self.assertFalse(r["gameplay_validated"])
        self.assertIsNone(r["release_version"])
        self.assertEqual(c49.frozen(self.receipt,self.data),r)
    def test_mismatch_and_promoted_release_fail(self):
        for patch in ({"variant":"pscs-native-c49-audit"},
                      {"gameplay_validated":True},{"source_hashes":{}}):
            with self.subTest(patch=patch):
                bad=dict(self.receipt);bad.update(patch)
                with self.assertRaises(ValueError):c49.frozen(bad,self.data)
        bad=dict(self.data)
        bad["src/client/d3d9_device.cpp"]+=b"malicious"
        with self.assertRaises(ValueError):c49.frozen(self.receipt,bad)

if __name__=="__main__":
    unittest.main()

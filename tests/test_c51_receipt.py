# SPDX-License-Identifier: MIT
import hashlib
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_pscs_c51_receipt as c51

class C51Tests(unittest.TestCase):
    def setUp(self):
        self.files={key:("source "+key).encode() for key in c51.SOURCE}
        self.files[c51.BASE+"src/server/main.cpp"]+=(
          b" LdbDxvkQueryResourceDrawBatchV3 LDB_C51_DXVK_RESOURCES gpD3DResources.find gpD3DVertexShaders.find ")
        self.files[c51.BASE+"src/util/ipc_full/message_queue.h"]+=(
          b" c50HasDraw drainNativeDxvkBatch ")
        self.receipt={"variant":"pscs-native","gameplay_validated":False,
          "protocol_source_sha256":"1"*64,
          "source_hashes":{k:hashlib.sha256(v).hexdigest() for k,v in self.files.items()}}
    def test_separate_build_id_default_disabled(self):
        out=c51.freeze(self.receipt,self.files)
        self.assertEqual(out["variant"],"pscs-native-c51-dxvk-resource-host")
        self.assertTrue(out["supports_resource_snapshot"])
        self.assertFalse(out["direct_backend_default_enabled"])
        self.assertFalse(out["gameplay_validated"])
        self.assertEqual(out["dxvk_receiver_abi"],"LdbDxvkQueryResourceDrawBatchV3")
        self.assertEqual(out,c51.freeze(self.receipt,self.files))
    def test_fail_closed(self):
        for patch in ({"variant":"pscs-native-c46-dxvk-host"},
                      {"gameplay_validated":True},
                      {"protocol_source_sha256":"x"*64},
                      {"source_hashes":{}}):
            bad=dict(self.receipt);bad.update(patch)
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                c51.freeze(bad,self.files)
        changed=dict(self.files)
        changed[c51.BASE+"src/server/main.cpp"]+=b" unapproved"
        with self.assertRaises(ValueError):
            c51.freeze(self.receipt,changed)

if __name__=="__main__":
    unittest.main()

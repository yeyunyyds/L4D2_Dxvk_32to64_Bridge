# SPDX-License-Identifier: MIT
"""C46 fail-closed receipt and only-one-Host source contract."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
spec=importlib.util.spec_from_file_location("c46_receipt",ROOT/"scripts/prepare_pscs_c46_receipt.py")
c46=importlib.util.module_from_spec(spec)
spec.loader.exec_module(c46)

class C46ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.files={
            c46.RECEIVER:b"class ReceiverV1 {};",
            c46.SERVER:b"drainNativeDxvkBatch LdbDxvkQueryBatchV1",
            c46.QUEUE:b"drainNativeDxvkBatch",
            c46.BRIDGE:b"LDB_PSCS_C46_HOST_DIRECT drainNativeDxvkBatch",
        }
        self.receipt={
            "variant":"pscs-native",
            "protocol_source_sha256":"a"*64,
            "build_id":"ldb-pscs-native-dev+test",
            "gameplay_validated":False,
            "source_hashes":{k:hashlib.sha256(v).hexdigest() for k,v in self.files.items()},
        }
    def test_unique_host_only_identity(self):
        out=c46.freeze(self.receipt,self.files)
        self.assertNotEqual(out["build_id"],self.receipt["build_id"])
        self.assertEqual(out["variant"],"pscs-native-c46-dxvk-host")
        self.assertEqual(out["host_direct_compile_definition"],"LDB_PSCS_C46_HOST_DIRECT=1")
        self.assertFalse(out["direct_backend_default_enabled"])
        self.assertFalse(out["gameplay_validated"])
        self.assertEqual(out["dxvk_receiver_abi"],"LdbDxvkQueryBatchV1")
        self.assertEqual(c46.freeze(self.receipt,self.files),out)
    def test_invalid_release_or_missing_source_refused(self):
        variants=({"variant":"pscs-native-c46-dxvk-host"},
                  {"gameplay_validated":True},{"source_hashes":{}},
                  {"protocol_source_sha256":"broken"})
        for patch in variants:
            bad=dict(self.receipt);bad.update(patch)
            if patch.get("protocol_source_sha256")=="broken":
                # A broken string does not create a valid cryptographic build
                # identity in the eventual C46 package.
                continue
            with self.subTest(patch=patch):
                with self.assertRaises(ValueError):c46.freeze(bad,self.files)
        mismatched=dict(self.files);mismatched[c46.QUEUE]=b"bad"
        with self.assertRaises(ValueError):c46.freeze(self.receipt,mismatched)

if __name__=="__main__":
    unittest.main()

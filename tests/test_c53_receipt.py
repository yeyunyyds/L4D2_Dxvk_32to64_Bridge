# SPDX-License-Identifier: MIT
import hashlib
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import prepare_pscs_c53_receipt as c53
import prepare_pscs_c51_receipt as c51


class C53Tests(unittest.TestCase):
    def setUp(self):
        self.files = {key: ("source " + key).encode() for key in c53.SOURCE}
        self.files[c51.BASE+"src/server/main.cpp"] += (
            b" LdbDxvkQueryResourceDrawBatchV3 LDB_C51_DXVK_RESOURCES "
            b"ldb_c53::build( gpD3DResources gpD3DVertexShaders gpD3DPixelShaders ")
        self.files[c51.BASE+"src/util/ipc_full/c53_host_resource_snapshot.h"] += (
            b" namespace ldb_c53 ResourceRef static_cast<IUnknown*>"
            b" resources.find(id) vertexShaders.find(id) pixelShaders.find(id)"
            b" return cursor==bytes ")
        self.receipt = {
            "variant": "pscs-native", "gameplay_validated": False,
            "protocol_source_sha256": "1"*64,
            "source_hashes": {
                key: hashlib.sha256(data).hexdigest()
                for key, data in self.files.items()
            },
        }

    def test_frozen_shared_host_mapping_and_default_off(self):
        result = c53.freeze(self.receipt, self.files)
        self.assertEqual(result["variant"], "pscs-native-c53-dxvk-shared-host")
        self.assertEqual(result["dxvk_receiver_abi"], "LdbDxvkQueryResourceDrawBatchV3")
        self.assertEqual(result["host_direct_runtime_toggle"], "LDB_C51_DXVK_RESOURCES=1")
        self.assertFalse(result["direct_backend_default_enabled"])
        self.assertFalse(result["gameplay_validated"])
        self.assertEqual(result, c53.freeze(self.receipt, self.files))

    def test_inconsistent_versions_and_mutation_fail_closed(self):
        for patch in (
            {"variant": "pscs-native-c51-dxvk-resource-host"},
            {"gameplay_validated": True},
            {"protocol_source_sha256": "invalid"},
            {"source_hashes": {}},
        ):
            bad = dict(self.receipt)
            bad.update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                c53.freeze(bad, self.files)
        for name in c53.SOURCE:
            corrupted = dict(self.files)
            corrupted[name] += b" modified"
            with self.subTest(name=name), self.assertRaises(ValueError):
                c53.freeze(self.receipt, corrupted)
        mismatched = dict(self.files)
        mismatched[c51.BASE+"src/server/main.cpp"] = b"no shared Host map"
        snapshot = dict(self.receipt)
        snapshot["source_hashes"] = {
            key: hashlib.sha256(value).hexdigest()
            for key, value in mismatched.items()
        }
        with self.assertRaises(ValueError):
            c53.freeze(snapshot, mismatched)


if __name__ == "__main__":
    unittest.main()

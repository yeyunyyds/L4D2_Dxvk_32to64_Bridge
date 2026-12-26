# SPDX-License-Identifier: MIT
"""Fail-closed source identity for imported S1/S2/S3 modules in M105 research."""
import hashlib
from pathlib import Path
import unittest
R=Path(__file__).resolve().parents[1]
D=R/"experiments/ipc-3.0/direct-span"
# Git blob SHA-1 from exact source branch at time of import (not a runtime digest).
ORIGINAL={
 "m101_direct_writer.h":"7f19b983a0332e611199b60f849703bcc5d275d2",
 "m101_m105_client_seam.h":"6a5c7358209b702eb1a27473a7c83cc06571f045",
 "m101_win32_pscs_adapter.h":"fcd9a51e38a61b709ae40340e27dc013276e15ca",
 "m101_m105_interprocess_win.cpp":"567961af789fca75b45ab339fc53e252d6868f69",
 "m101_fixture.cpp":"354a2876dd056459d56228887dd8d37277f6e759",
 "m102_registry.h":"e3d99a01b3ba1955d00f7ed72a629746a302c33a",
 "m102_registry.cpp":"35624af98137a1010fab80278afa2f45aa98db2e",
 "m102_fixture.cpp":"4cc544f5041b14a8f86c45b38fb540f3e2f309bd",
 "m103_dxvk_receiver.h":"1cae7295d3a551df504eb076a234ae7752e69ff6",
 "m102_verified_device.h":"9aadc56acbeee98ce13ccd72ef4687b2df973cef",
 "m102_d3d9_attestation.h":"6764731dc1c0487854be05a2e31b80b07eed2dab",
 "m102_m105_verified_adapter.h":"f62cf4f53f53fb82c37b300f38bf69323f57fe8e",
}
IID_PREFIX=(b"// M105 integration-only MSVC GUID linkage fix: define IID entities in this TU.\n"
 b"// Prevents LNK2001 on IID_IDirect3DTexture9/VertexBuffer9/IndexBuffer9.\n"
 b"#include <initguid.h>\n")
def canonical(p):
    return p.read_bytes().replace(b"\r\n",b"\n")
def blob_hash(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
class ImportSourceLock(unittest.TestCase):
    def test_original_source_blobs(self):
        for name,expected in ORIGINAL.items():
            with self.subTest(name=name):
                self.assertEqual(blob_hash(canonical(D/name)),expected)
    def test_exact_m103_v1_compat_plus_m105_uid_v2_source(self):
        cpp=canonical(D/"m103_dxvk_receiver.cpp")
        self.assertIn(IID_PREFIX+b'#include "m103_dxvk_receiver.h"',cpp)
        # M105 adds one explicit x64-only export and mandatory original UID
        # verification ahead of resource Pin or any mutating D3D9 calls.
        self.assertEqual(blob_hash(cpp),
                         "df6e192533da2c312fc5c3e77afb6a24cc9b22b2")
        self.assertIn(b"LdbDxvkM103QueryDirectSpanReceiverV1",cpp)
        self.assertIn(b"LdbDxvkM105QueryDirectSpanReceiverV2",cpp)
        self.assertIn(b"uidAuthority(orderedSource,trusted->firstSequence+i,",cpp)
        self.assertLess(cpp.index(b"uidAuthority(orderedSource,"),
                        cpp.index(b"ScopedPins pins(provider);"))
        extra=canonical(D/"m105_dxvk_uid_v2.h")
        self.assertIn(b"constexpr uint32_t NativeAbi=2u;",extra)
        self.assertIn(b"using VerifyOriginalUid=",extra)
        self.assertIn(b"RequiredCapabilities=ldb_m100::SupportedCapabilities;",extra)
    def test_unique_m100_abi(self):
        self.assertEqual(hashlib.sha256(canonical(D/"m100_contract.h")).hexdigest(),
             "1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff")
        self.assertEqual(hashlib.sha256(canonical(D/"m105_integration_seam.h")).hexdigest(),
             "1b9f5b076ff465a8b5cb1852fd7d1c244b14f043c7f88a5654d109705e0822a0")
    def test_only_experimental_install(self):
        self.assertFalse((R/"bin"/"d3d9.dll").exists(),
             "M105 research must never replace frozen game runtime")
if __name__=="__main__":
    unittest.main()

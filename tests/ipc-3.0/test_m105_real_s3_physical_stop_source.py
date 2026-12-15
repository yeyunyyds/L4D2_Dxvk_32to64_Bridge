# SPDX-License-Identifier: MIT
"""Source-only contracts for new *real Host COM* cross-bitness experiment.

Not a physical FIFO run nor a renderer test. The Windows C53 runtime CI must
still execute the actual extracted Client32/Host64 and official DXVK261 device.
"""
import hashlib
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_original_real_s3_physical_stop_fixture as stage

class RealS3PhysicalOriginalFIFO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=stage.SOURCE.read_text(encoding="utf-8")
        cls.updated=stage.patch(cls.original)

    def test_source_pin_original_writer_original_pool_not_fake(self):
        source=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        actual=hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()
        self.assertEqual(actual,stage.parent.EXPECTED_BLOB)
        self.assertIn("m105StampOriginalStopInsideCommand(",self.updated)
        self.assertIn("m105OriginalResetStopAndLoansStable(",self.updated)
        self.assertIn("m105FinishOriginalResetAfterAck(",self.updated)
        self.assertIn("m105CompleteOriginalBackendResetAfterReply(",self.updated)

    def test_real_dxvk261_com_and_verified_registry_in_same_host_role(self):
        self.assertIn("#ifndef REMIX_BRIDGE_CLIENT\n#include <initguid.h>",self.updated)
        self.assertIn('#include "ipc_full/m102_registry.cpp"',self.updated)
        self.assertIn("LDB_M105_TEST_OFFICIAL261_DLL",self.updated)
        self.assertIn("LdbDxvkM105QueryDirectSpanReceiverV2",self.updated)
        self.assertIn("Direct3DCreate9",self.updated)
        self.assertIn("actualDxvkModuleOwnsHostDevice(",self.updated)
        self.assertIn("originalHostVB",self.updated)
        self.assertIn("std::unique_ptr<ldb_m105_s3::OriginalD3D9S3Device> realS3(",self.updated)
        self.assertIn("realS3->bindOriginalWitness(",self.updated)
        self.assertIn("actualS3.onRegister(",self.updated)
        self.assertIn("actualS3.resolveAndPin(",self.updated)
        self.assertIn("actualS3.releasePin(",self.updated)
        self.assertIn("realS3->canBeginOriginalHostEpochRevocation()",self.updated)
        self.assertIn("actualS3.onRetire(",self.updated)
        self.assertIn("realS3->proveOldEpochDrained(Epoch+1)",self.updated)
        self.assertIn("realS3->quiescent()",self.updated)
        self.assertIn("actualDevice->Reset(&actualParams)",self.updated)
        self.assertIn("realS3.reset();",self.updated)
        self.assertIn("FreeLibrary(officialModule)",self.updated)
        self.assertLess(self.updated.index("realS3.reset();"),
                        self.updated.index("FreeLibrary(officialModule)"))
        self.assertLess(self.updated.index("FreeLibrary(officialModule)"),
                        self.updated.index("M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"))


    def test_physical_stop_precedes_irreversible_real_com_retire(self):
        body=self.updated
        begin=body.index("const bool originalResetStopProved=")
        pool=body.index("const bool originalResetPoolProved=",begin)
        positive=body.index("originalResetStopProved && originalResetPoolProved",pool)
        retire=body.index("actualS3.onRetire(",positive)
        nextEpoch=body.index("realS3->proveOldEpochDrained(Epoch+1)",retire)
        acknowledge=body.index("makeAcceptAfterVerifiedHostDetach(",nextEpoch)
        actualReset=body.index("actualDevice->Reset(&actualParams)",acknowledge)
        self.assertEqual(sorted([begin,pool,positive,retire,nextEpoch,acknowledge,actualReset]),
                         [begin,pool,positive,retire,nextEpoch,acknowledge,actualReset])
        self.assertIn("originalResetStopProved,\n          realS3->quiescent() && testOnlyOwnerAbsent",body)
        self.assertNotIn("S3 COM is NOT installed in this fixture",body)

    def test_test_only_owner_gap_explicit_never_game_ready(self):
        x=self.updated
        self.assertIn("hostowner_session=0 game_pixels=0",x)
        self.assertIn("hostowner_session=0 game_reset=0",x)
        self.assertIn("testOnlyOwnerAbsent",x)
        self.assertIn("ACTUAL official DXVK261 IDirect3DDevice9::Reset",x)
        self.assertEqual(x.count("M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS"),1)
        self.assertEqual(x.count("M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS"),1)
        self.assertNotIn("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS",x)
        self.assertNotIn("TEST-SUPPLIED backend result, not D3D9",x)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",x)

    def test_fail_closed_on_any_original_c53_anchor_drift(self):
        with self.assertRaises(RuntimeError):
            stage.patch(self.original.replace(stage.HOST_CREATE_ANCHOR,""))
        with self.assertRaises((ValueError,RuntimeError)):
            stage.patch(self.original.replace(stage.parent.HOST_START,""))

if __name__=="__main__":
    unittest.main()

# SPDX-License-Identifier: MIT
"""New test-supplied positive chain; never a game S3 COM endorsement."""
import hashlib
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_original_reset_postack_test_fixture as stage

class OriginalC53PostAckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=stage.SOURCE.read_text(encoding="utf-8")
        cls.patched=stage.patch(cls.source)

    def test_exact_original_negative_parent_source_pin(self):
        data=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        self.assertEqual(actual,stage.EXPECTED_BLOB)

    def test_positive_test_only_real_fifo_same_uid(self):
        x=self.patched
        self.assertIn("m105HostSeesOriginalResetStop(",x)
        self.assertIn("m105OriginalResetStopAndLoansStable(",x)
        self.assertIn("m105FinishOriginalResetAfterAck(",x)
        self.assertIn("m105CompleteOriginalBackendResetAfterReply(",x)
        self.assertIn("receipts.acknowledgeHostEpochRevocation(",x)
        self.assertIn("receipts.finishAfterBackendReset(",x)
        self.assertIn("Commands::IDirect3DDevice9Ex_Reset,42u",x)
        self.assertIn("resumedNativeUid==backendUid+1",x)
        self.assertIn("h.uid==backendUid+1",x)
        self.assertIn("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS",x)
        self.assertIn("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_CLIENT32_PASS",x)
        self.assertIn("s3_revoke_test_supplied=1 game_reset=0",x)
        self.assertIn("actual_s3_com=0 actual_dxvk_reset=0 game_pixels=0",x)

    def test_not_source_native_override_or_unauthenticated_fallback(self):
        x=self.patched
        self.assertEqual(x.count("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_HOST64_PASS"),1)
        self.assertEqual(x.count("M105_ACTUAL_C53_TEST_SUPPLIED_S3_POSTACK_CLIENT32_PASS"),1)
        self.assertNotIn("M105_ORIGINAL_RESET_HEAD_CLIENT32_FAILCLOSED_PASS",x)
        self.assertNotIn("M105_REAL_ORIGINAL_RESET_S2_STOP_POOL_NEGATIVE_ACK_HOST64_PASS",x)
        self.assertIn("makeAcceptAfterVerifiedHostDetach(",x)
        self.assertIn("originalResetStopProved,true,testAck",x)
        # Both D3D9 Host and S3 results explicitly test-supplied.
        self.assertIn("backend.send_data(uint32_t(0),nullptr)",x)
        self.assertIn("reply.send_data(uint32_t(S_OK)); // TEST-SUPPLIED backend result",x)
        self.assertIn("M105Device::flushCommands()",x)

    def test_missing_original_anchors_fail_closed(self):
        with self.assertRaises(ValueError):
            stage.patch(self.source.replace(stage.HOST_START,"",1))
        with self.assertRaises(ValueError):
            stage.patch(self.source.replace(stage.CLIENT_START,"",1))

if __name__=="__main__":
    unittest.main()

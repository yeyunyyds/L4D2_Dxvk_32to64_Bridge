# SPDX-License-Identifier: MIT
"""Native failure fixture is strictly additive to already proven full HostOwner.
These source contracts do NOT claim actual original production Host switch execution.
"""
import hashlib
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_backend_failure_fixture as failure

def pinned_original():
    return failure.SOURCE.read_bytes().replace(b"\r\n",b"\n").decode("utf-8")

class OriginalFailedBackendContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=pinned_original()
        cls.staged=failure.patch(cls.original)

    def test_actual_full_hostowner_foundation_preserved(self):
        for mark in ("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
           "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
           "M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",
           "M105_ORIGINAL_RESET_POSTACK_SOURCE_SEALED_CLIENT32_PASS"):
            self.assertEqual(self.staged.count(mark),1,mark)
        self.assertIn("originalResetStopProved",self.staged)
        self.assertIn("owner.receiveOriginalResetDrain(",self.staged)
        self.assertNotIn("testOnlyOwnerAbsent",self.staged)

    def test_real_backend_invalid_request_and_exact_uid_response(self):
        self.assertEqual(self.staged.count("actualDevice->Reset(&invalidResetParams)"),1)
        self.assertIn("invalidResetParams.SwapEffect=D3DSWAPEFFECT(0)",self.staged)
        self.assertNotIn("actualDevice->Reset(nullptr)",self.staged)
        self.assertNotIn("actualDevice->Reset(&actualParams)",self.staged)
        self.assertIn("reply.send_data(uint32_t(realBackend))",self.staged)
        self.assertIn("Commands::Bridge_Response,backendUid",self.staged)
        self.assertIn("realBackend==D3DERR_INVALIDCALL",self.staged)
        self.assertEqual(self.staged.count(
            "M105_P0_REAL_BACKEND_RESET_FAILURE_HOST64_PASS"),1)

    def test_client_no_disarm_no_publish_no_reopen(self):
        self.assertIn("!M105Device::m105CompleteOriginalBackendResetAfterReply(",self.staged)
        self.assertIn("42u,backendUid,false",self.staged)
        self.assertIn("receipt_disarm_called=0",self.staged)
        self.assertIn("postreset_command_published=0",self.staged)
        self.assertIn("M105Device::m105OriginalResetWriterSealedForDevice(42u)",self.staged)
        self.assertNotIn("M105_FULL_HOSTOWNER_POSTACK_CLIENT32_PASS",self.staged)
        self.assertNotIn("writer_reopened=1",self.staged)

    def test_no_forged_positive_reset_claims(self):
        for forbidden in ("M105_FULL_HOSTOWNER_POSTRESET_HOST64_PASS",
             "M105_ACTUAL_C53_REAL_S3_POSTACK_HOST64_PASS",
             "M105_ACTUAL_C53_REAL_S3_POSTACK_CLIENT32_PASS",
             "test_only_ack=1",
             "backend_reset_real=1",
             "native_after_reset_uid=1"):
            self.assertNotIn(forbidden,self.staged)
        self.assertEqual(self.staged.count(
             "M105_P0_BACKEND_FAILED_HOST64_FINAL_EXIT_PASS"),1)
        self.assertIn("backend_reset_real=0",self.staged)
        self.assertIn("native_after_reset_uid=0",self.staged)

    def test_native_source_anchor_tampering_is_terminal(self):
        # Touch only exact M full-Owner replacement anchors.
        anchor=failure.base.CLIENT_OFFER_START
        self.assertEqual(self.original.count(anchor),1)
        with self.assertRaises((RuntimeError,ValueError)):
            failure.patch(self.original.replace(anchor,"// removed real Client offer\\n",1))
        other=failure.base.HOST_OFFER_START
        self.assertEqual(self.original.count(other),1)
        with self.assertRaises((RuntimeError,ValueError)):
            failure.patch(self.original.replace(other,"// removed real Host offer\\n",1))

if __name__=="__main__":
    unittest.main()

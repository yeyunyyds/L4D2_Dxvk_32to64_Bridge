# SPDX-License-Identifier: MIT
"""Static source-lock negative-proof tests for native M105 postarm V2 Owner."""
import hashlib
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_original_full_owner_postarm_v2_fixture as full

class OwnerPostarmOriginalFIFO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=full.SOURCE.read_text(encoding="utf-8")
        cls.staged=full.patch(cls.original)

    def test_source_locked_original_c53(self):
        data=full.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        b=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        self.assertEqual(b,full.parent.prior.parent.EXPECTED_BLOB)
        self.assertEqual(self.staged.count("owner.receiveOriginalOffer("),1)
        self.assertEqual(self.staged.count("owner.receiveOriginalResetDrain("),1)
        self.assertEqual(self.staged.count("owner.consumeOriginalHeadWithLoanFence()"),1)

    def test_real_client_postarm_binding_and_first_uid(self):
        s=self.staged
        required=(
            "const auto& armed=ldb_m105_client_lifecycle::runtime();",
            "liveOwnerTrust.sessionNonce==negotiatedHostKey.sessionNonce",
            "liveOwnerTrust.streamId==negotiatedHostKey.streamId",
            "liveOwnerTrust.deviceEpoch==negotiatedHostKey.deviceEpoch",
            "M105Device::m105SubmitOriginalTyped(",
            "&liveCall,1,liveOwnerTrust,liveOwnerAuth,",
            "liveV2Uid==authenticatedVBuid+1",
            "M105Device::flushCommands()",
            "WaitForSingleObject(completed,30000)==WAIT_OBJECT_0",
            "M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS",
        )
        for item in required:self.assertIn(item,s)

    def test_real_host_loan_before_endpoint_and_physical_reset(self):
        s=self.staged
        pre=s.index("owner.receiveOriginalOffer(")
        reg=s.index("onOriginalCreated(",pre)
        loan=s.index("owner.consumeOriginalHeadWithLoanFence()",reg)
        stop=s.index("m105OriginalResetStopAndLoansStable(",loan)
        revoke=s.index("owner.receiveOriginalResetDrain(",stop)
        backend=s.index("actualDevice->Reset(&actualParams)",revoke)
        self.assertEqual([pre,reg,loan,stop,revoke,backend],
                         sorted([pre,reg,loan,stop,revoke,backend]))
        self.assertIn("installedV2->accepted==beforeAccepted+1",s)
        self.assertIn("installedV2->rejected==beforeRejected",s)
        self.assertIn("M105Device::m105OriginalHeadReady()",s)
        self.assertIn("M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS",s)
        self.assertIn("SetEvent(completed)!=FALSE",s)

    def test_fail_closed_no_testonly_owner_claims(self):
        s=self.staged
        self.assertNotIn("testOnlyOwnerAbsent",s)
        self.assertNotIn("makeAcceptAfterVerifiedHostDetach(",s)
        self.assertNotIn("M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",s)
        self.assertNotIn("test_only_ack=1",s)
        self.assertIn("hostowner_session=1 game_pixels=0",s)
        self.assertIn("hostowner_session=1 game_reset=0",s)

    def test_original_owner_anchor_negative(self):
        with self.assertRaises(RuntimeError):
            full.patch(self.original.replace(full.parent.CLIENT_OFFER_START,""))
        with self.assertRaises(RuntimeError):
            full.patch(self.original.replace(full.parent.HOST_OFFER_START,""))

if __name__=="__main__":
    unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real Host64 S1 same Offer UID/root proof MUST precede new S3 precommit."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_original_s1_same_offer_before_fresh_s3 as m

def owner_fixture():
    return (
      '#include "m105_m_original_host_next_offer_preflight.h"\n'
      "  ldb_m105_postreset::HostRearmGate m105HostPostresetAdmission_{};\n"
      "  uint32_t m105OriginalAuthenticatedOldAckUidForNextOffer()const noexcept {\n"
      "    return m105HostPostresetAdmission_.authenticatedOldDrainUidForNextOffer();\n"
      "  }\n"
      "m105HostPostresetAdmission_.onRealHostOldEpochDetached(\n"
      "m105PrepareOriginalNextEpochNoAttach(\n"
      "m105PrepareOriginalNextEpochNoAttach(\n"
      "m105ProbeOriginalNextEpochNoAttach(\n"
      "onGenuineOldHostResetAckBuilt(\n"
      "if(acknowledged) {\n"
      "      loanFence_.reset();\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "  bool installed()const noexcept {\n"
    )
def host_fixture():
    return (
      "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
      "m105Owner.m105InspectOriginalNextOffer(\n"
      "m105CurrentThreeOwnedRoots;\n"
      "m105OldGenuineAckUid\n"
      "m105OldGenuineAckUid\n"
      "m105OldGenuineAckUid\n"
      "m105Owner.receiveOriginalOffer(\n"
      "          // "+m.prev.MARK+"\n"
      "m105Owner.m105ProbeOriginalNextEpochNoAttach(\n"
      "              m105ShadowMetadataValid && m105CurrentThreeOwnedRoots);\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    )
class TrueOriginalS1BeforeS3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inl=m.INL.read_text("utf-8")
    def test_same_original_host_field_and_old_ack_receipt(self):
        s=m.patch_owner(owner_fixture(),self.inl)
        self.assertEqual(s.count("m105S1SameOfferCommit_{};"),1)
        self.assertIn("m105S1SameOfferCommit_.recordCompletedDrain(",s)
        self.assertIn("m105Old,ownedOriginalUid",s)
        self.assertIn("m105PrepareS1SameOriginalOffer(",s)
        self.assertIn("m105PromoteS1SameOriginalOffer(",s)
        self.assertEqual(s.count('include "s1_m105_same_offer_shadow_commit.h"'),1)
        self.assertIn("response={};return false;",s)
    def test_one_original_head_prepare_strictly_before_transient_s3(self):
        s=m.patch_host(host_fixture())
        self.assertIn(m.MARK,s)
        self.assertIn("m105Owner.m105PrepareS1SameOriginalOffer(",s)
        self.assertIn("m105S1SameOfferReady",s)
        self.assertIn("m105ShadowMetadataValid && m105CurrentThreeOwnedRoots &&",s)
        self.assertTrue(s.index("m105Owner.m105PrepareS1SameOriginalOffer(")<
                        s.index("m105Owner.m105ProbeOriginalNextEpochNoAttach("))
        self.assertEqual(s.count("m105Owner.receiveOriginalOffer("),1)
    def test_does_not_promote_or_install_or_ack(self):
        s=m.patch_host(host_fixture())
        self.assertNotIn("m105Owner.m105PromoteS1SameOriginalOffer(",s)
        self.assertNotIn("installRealS3OriginalSession(",s)
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("fresh_ACK=1",s)
        self.assertNotIn("new_S3=1",s)
    def test_no_double_staging(self):
        with self.assertRaises(ValueError):
            m.patch_owner(m.patch_owner(owner_fixture(),self.inl),self.inl)
        with self.assertRaises(ValueError):
            m.patch_host(m.patch_host(host_fixture()))
    def test_old_true_72B_Host_ack_mandatory(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("onGenuineOldHostResetAckBuilt(","pretendOldAck("),self.inl)
    def test_no_same_original_offer_head_refused(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105Owner.m105InspectOriginalNextOffer(","pretendUid("))
    def test_no_original_root_identity_refused(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105CurrentThreeOwnedRoots;","fakeRoot;"))
    def test_s1_canonical_same_offer_module_ready(self):
        s=m.SRC.read_text("utf-8")
        self.assertIn("recordCompletedDrain(",s)
        self.assertIn("copyUnverifiedAttestedLinksForSameOriginalOffer(",s)
        self.assertIn("m105",str(m.INL))
        self.assertIn("trace.promoteAttestedShadow(p,gate)",s)
        self.assertIn("offer.sourceChallenge",s)
        self.assertNotIn("ServerMessage",s)
if __name__=="__main__":unittest.main()

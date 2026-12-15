#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""True original C53 Host next S3 precommit source-only fail-closed negatives."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_original_host_next_prepared_raii as m

def owner_fixture():
    return (
      "#include <new>\n"
      "m105OriginalAuthenticatedOldAckUidForNextOffer()\n"
      "onGenuineOldHostResetAckBuilt(\n"
      "m105InspectOriginalNextOffer(\n"
      "m105HostPostresetAdmission_.onRealHostOldEpochDetached(\n"
      "if(acknowledged) {\n"
      "loanFence_.reset();\n"
      "offer.expectedDeviceEpoch!=1u\n"
      "  bool installed()const noexcept {\n"
    )

def host_fixture():
    return (
      "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
      "        auto& m105Owner=ldb_m105_create_device::originalGameOwner<DeviceBridge>();\n"
      "        if(m105Frame && m105Offer.expectedDeviceEpoch>1u) {\n"
      "          bool m105CurrentThreeOwnedRoots=false;\n"
      "          const auto m105NextInspection=\n"
      "            m105Owner.m105InspectOriginalNextOffer(\n"
      "          bool m105CurrentThreeOwnedRoots=false;\n"
      "          m105OldGenuineAckUid\n"
      "          m105OldGenuineAckUid\n"
      "          m105OldGenuineAckUid\n"
      '          Logger::info("M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY result="+\n'
      "        }\n"
      "        auto m105Dev=gpD3DDevices.find(m105OldX86Device);\n"
      "        ldb_m105_create_device::OriginalAccept m105Accept{};\n"
      "          m105Owner.receiveOriginalOffer(\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    )

class OriginalS3Precommit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inl=m.SOURCE.read_text("utf-8")
    def test_compile_owner_fragment_is_only_prepare_and_raii(self):
        s=m.patch_owner(owner_fixture(),self.inl)
        self.assertIn("m105PrepareOriginalNextEpochNoAttach(",s)
        self.assertIn("m105ProbeOriginalNextEpochNoAttach(",s)
        self.assertIn("originalHostComModule(actualOriginalHostDevice,actualModule)",s)
        self.assertIn("m105HostPostresetAdmission_.nextOfferMayEnter(",s)
        self.assertIn("authenticatedOldDrainUidForNextOffer()",s)
        self.assertIn("OriginalD3D9S3Device(",s)
        self.assertIn("HostLoanFence(fresh)",s)
        self.assertIn("output=std::move(candidate)",s)
        self.assertNotIn("installRealS3OriginalSession(",self.inl)
        self.assertNotIn("makeAccept(",self.inl)
        self.assertNotIn("promoteAttestedShadow(",self.inl)
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",self.inl)
    def test_real_original_fifo_case_probes_and_still_declines(self):
        s=m.patch_host(host_fixture())
        self.assertIn("m105Owner.m105ProbeOriginalNextEpochNoAttach(",s)
        self.assertIn(m.MARK,s)
        self.assertIn("m105ShadowMetadataValid && m105CurrentThreeOwnedRoots",s)
        self.assertEqual(s.count("m105Owner.receiveOriginalOffer("),1)
        self.assertEqual(s.count("auto m105Dev=gpD3DDevices.find(m105OldX86Device);"),1)
        self.assertIn("official_dxvk261_v2=0 S1_promoted=0 new_ACK=0",s)
    def test_does_not_construct_ack_or_global_endpoint(self):
        s=m.patch_host(host_fixture())
        self.assertNotIn("m105Owner.receiveOriginalNextOffer(",s)
        self.assertNotIn("m105Owner.installRealS3OriginalSession(",s)
        self.assertNotIn("new_ACK=1",s)
        self.assertNotIn("new_S3=1",s)
    def test_refuses_unverified_same_original_head(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105Owner.m105InspectOriginalNextOffer(","fakeNoHostUid("))
    def test_refuses_no_old_host_uid(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("onGenuineOldHostResetAckBuilt(","trustUnrelatedClientUid("),self.inl)
    def test_refuses_no_original_c53_root_proof(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105CurrentThreeOwnedRoots","fakeOwned"))
    def test_refuses_double_host_stage(self):
        with self.assertRaises(ValueError):
            m.patch_host(m.patch_host(host_fixture()))
    def test_refuses_double_owner_stage(self):
        with self.assertRaises(ValueError):
            m.patch_owner(m.patch_owner(owner_fixture(),self.inl),self.inl)
    def test_no_transient_can_be_sent_over_wire(self):
        self.assertNotIn("response.send_data(",self.inl)
        self.assertNotIn("Bridge_Response",self.inl)
        self.assertNotIn("OriginalBridge::Command(",self.inl)
        self.assertNotIn("new HostSession()",self.inl.replace("new HostSession()","")) # method created once, never installed
        self.assertEqual(self.inl.count("new HostSession()"),1)
        self.assertIn("PreparedOriginalNextEpoch transient{}",self.inl)

if __name__=="__main__":unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed exact original Host FIFO new 0xfffd preflight source pins."""
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_real_host64_next_offer_readonly_preflight as m

def host_fixture():
    return (
      "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
      "        auto m105Dev=gpD3DDevices.find(m105OldX86Device);\n"
      "          m105Owner.receiveOriginalOffer(\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    )

class OriginalHostPreflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        canonical=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_create_device_host.h").read_text("utf-8")
        cls.originalOwner=m.prior.patch_owner(canonical)
    def test_actual_original_host_owner_positive(self):
        s=m.patch_owner(self.originalOwner)
        self.assertIn("m105InspectOriginalNextOffer(",s)
        self.assertIn("!installed() && !session_ && !s3_ && !loanFence_",s)
        self.assertIn('include "m105_m_original_host_next_offer_preflight.h"',s)
        self.assertEqual(s.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached("),1)
        self.assertEqual(s.count("m105HostPostresetAdmission_.onRealNewImplicitLinks("),1)
        self.assertEqual(s.count("offer.expectedDeviceEpoch!=1u"),1)
    def test_owner_stage_rejects_duplicate(self):
        with self.assertRaises(ValueError):m.patch_owner(m.patch_owner(self.originalOwner))
    def test_owner_stage_rejects_no_old_host_detach(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.originalOwner.replace(
               "m105HostPostresetAdmission_.onRealHostOldEpochDetached(",
               "pretendOldHostStopped("))
    def test_owner_stage_rejects_legacy_first_offer_guard_gone(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.originalOwner.replace("offer.expectedDeviceEpoch!=1u","false"))
    def test_real_old_fifo_case_positive(self):
        s=m.patch_host(host_fixture())
        self.assertIn(m.MARK,s)
        self.assertEqual(s.count("m105Owner.receiveOriginalOffer("),1)
        self.assertIn("m105Owner.m105InspectOriginalNextOffer(",s)
        self.assertIn("m105Shadow.backendResetSuccessObservedOnly()",s)
        self.assertIn("m105Shadow.shadowCandidateBackbuffers()>=1u",s)
        self.assertIn("original_host_new_S3=0 fresh_0xfffd_ACK=0 pixels=0",s)
        self.assertIn("m105Offer.originalCommandUid==uint32_t(currentUID)",s)
    def test_field_mode0_result5_prints_exact_readonly_predicates(self):
        s=m.patch_host(host_fixture())
        self.assertEqual(s.count("M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT"),1)
        self.assertIn("Result::MissingRealBackendOrMappedImplicit",s)
        for field in ("backend_seen=", "shadow_unverified=", "uid_com_triplet=",
                      "chain=", "backbuffer=", "depth=", "shadow_poison=",
                      "mapped_input=", "phase=", "ack=0 no_gate_override=1"):
            self.assertIn(field,s)
        self.assertLess(s.index("m105Owner.m105InspectOriginalNextOffer("),
                        s.index("M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT"))
        self.assertNotIn("m105HostPostresetAdmission_.onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("Result::MissingRealBackendOrMappedImplicit) {\\n"
                         "            m105Owner.receiveOriginalOffer(",s)
    def test_host_does_not_install_new_offer(self):
        s=m.patch_host(host_fixture())
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("host_new_S3=1",s)
        self.assertNotIn("new_0xfffd_ACK=1",s)
    def test_double_stage_refused(self):
        with self.assertRaises(ValueError):m.patch_host(m.patch_host(host_fixture()))
    def test_requires_real_original_fifo_head(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("case static_cast<Commands::D3D9Command>(0xfffdu):","case FakeFifo:"))
    def test_requires_real_original_host_device_map(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace(
              "auto m105Dev=gpD3DDevices.find(m105OldX86Device);","auto m105Dev=fakeNoMap;"))
    def test_requires_real_original_host_ack_case(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105Owner.receiveOriginalOffer(","fakeUnownedAck("))
    def test_header_no_private_host_com_copied(self):
        s=(ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_host_next_offer_preflight.h").read_text("utf-8")
        self.assertIn("CandidateOnlyNeedsS1ComPromotionAndNewS3",s)
        self.assertIn("freshAckProduced=false",s)
        self.assertIn("newS3Installed=false",s)
        self.assertIn("newComPromoted=false",s)
        self.assertNotIn("ServerMessage",s)
        self.assertNotIn("AddRef(",s)
        self.assertNotIn("Release(",s)
        self.assertNotIn("CreateDevice(",s)
if __name__=="__main__":unittest.main()

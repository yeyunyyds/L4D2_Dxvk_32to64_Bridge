#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual old Host 0xfffc 72B UID → true FIFO Link UID → new Offer negatives."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_real_host_old_ack_uid_next_offer_chronology as m

def owner_fixture():
    return (
      "m105HostPostresetAdmission_.onRealHostOldEpochDetached(\n"
      "m105InspectOriginalNextOffer(\n"
      "m105OriginalHostObserveRealBackendReset(\n"
      "tryOneFinalDrainClassified(\n"
      "detachAfterRealDrain(request.nextEpoch,true,true)\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "  bool installed()const noexcept {\n"
      "    if(acknowledged)loanFence_.reset();\n    return acknowledged;\n"
    )

def host_fixture():
    return (
      "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
      "          m105Owner.m105InspectOriginalNextOffer(\n"
      "          bool m105CurrentThreeOwnedRoots=false;\n"
      "          bool m105CurrentThreeOwnedRoots=false;\n"
      "          if(m105Shadow.copyUnverifiedAttestedLinksForSameOriginalOffer(\n"
      "            bool m105OriginalLinkUidOrder=true;\n"
      "              if(l.originalFifoUid==UINT32_MAX ||\n"
      "                 l.originalFifoUid>=uint32_t(currentUID)) {\n"
      "          m105Owner.receiveOriginalOffer(\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    )

class GenuineOldOriginalAckUid(unittest.TestCase):
    def test_owner_actual_old_uid_written_only_after_final_ack(self):
        s=m.patch_owner(owner_fixture())
        self.assertIn("onGenuineOldHostResetAckBuilt(\n           ownedOriginalUid,true)",s)
        self.assertIn("m105OriginalAuthenticatedOldAckUidForNextOffer()",s)
        self.assertIn("if(acknowledged)",s)
        self.assertIn("response={};return false;",s)
        self.assertEqual(s.count("loanFence_.reset();"),1)
    def test_actual_fifo_link_uid_chronology(self):
        s=m.patch_host(host_fixture())
        self.assertIn(m.MARK,s)
        self.assertIn("m105OldGenuineAckUid!=UINT32_MAX",s)
        self.assertIn("m105OldGenuineAckUid<uint32_t(currentUID)",s)
        self.assertIn("l.originalFifoUid<=m105OldGenuineAckUid",s)
        self.assertIn("l.originalFifoUid>=uint32_t(currentUID)",s)
        self.assertIn("m105Owner.m105InspectOriginalNextOffer(",s)
        self.assertIn("m105Owner.receiveOriginalOffer(",s)
    def test_no_duplicate_untrusted_uid(self):
        with self.assertRaises(ValueError):m.patch_owner(m.patch_owner(owner_fixture()))
        with self.assertRaises(ValueError):m.patch_host(m.patch_host(host_fixture()))
    def test_fail_closed_missing_real_0xfffc_finalizer(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("tryOneFinalDrainClassified(", "pretendReset("))
    def test_fail_closed_fake_old_ack_without_real_host_session(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("m105S3ReallyAlreadyLost","notOldS3",1))
    def test_fail_closed_no_current_root_original_head(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105Owner.m105InspectOriginalNextOffer(","unverifiedHost("))
    def test_no_extra_ack_or_other_queue(self):
        s=m.patch_host(host_fixture())
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("onAuthenticatedNewHostAccept(",s)
        self.assertNotIn("OriginalBridge::Command(",s)
    def test_readonly_gate_completeness(self):
        s=(ROOT/"experiments/ipc-3.0/direct-span/m105_m_postreset_rearm_gate.h").read_text("utf-8")
        self.assertIn("authenticatedOldDrainUidForNextOffer()",s)
        self.assertIn("onGenuineOldHostResetAckBuilt(",s)
        self.assertIn("originalReaderOwnedUid==UINT32_MAX",s)
        self.assertIn("phase_!=Phase::OldAck",s)
        self.assertIn("authenticatedOldDrainUid_=UINT32_MAX;",s)
if __name__=="__main__":unittest.main()

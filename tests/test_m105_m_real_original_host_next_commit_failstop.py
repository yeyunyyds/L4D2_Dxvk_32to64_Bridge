#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 full original C53 Host next S3 global attach + S1 promotion failures."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_original_next_host_s3_commit_failstop as m

def owner_fixture():
    return (
      "  uint32_t installedOriginalX86DeviceHandle_=0;\n"
      "m105PrepareS1SameOriginalOffer(\n"
      "m105PromoteS1SameOriginalOffer(\n"
      "m105S1SameOfferCommit_.recordCompletedDrain(\n"
      "m105PrepareOriginalNextEpochNoAttach(\n"
      "m105PrepareOriginalNextEpochNoAttach(\n"
      "m105ProbeOriginalNextEpochNoAttach(\n"
      "m105HostPostresetAdmission_.onRealHostOldEpochDetached(\n"
      "m105OriginalAuthenticatedOldAckUidForNextOffer()\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "m105S3ReallyAlreadyLost\n"
      "  bool installed()const noexcept {\n"
      "  bool consumeOriginalHeadWithLoanFence() {\n"
      "  bool receiveOriginalResetDrain(\n"
      "    response={};\n    if(!installed() || !authenticOriginalQueueHeadOwned ||\n"
    )

def host_fixture():
    return (
      "      case static_cast<Commands::D3D9Command>(0xfffdu):\n"
      "m105Owner.m105InspectOriginalNextOffer(\n"
      "m105Owner.m105PrepareS1SameOriginalOffer(\n"
      "m105Owner.m105ProbeOriginalNextEpochNoAttach(\n"
      "m105Owner.receiveOriginalOffer(\n"
      "ServerMessage response(Commands::Bridge_Response,currentUID)\n"
      "m105CurrentThreeOwnedRoots;\n"
      "const bool m105NextS3PrecommitOnly=\n"
      "          if(m105NextS3PrecommitOnly)Logger::info(\n"
      "const bool m105S1SameOfferReady=\n"
      "m105S1SameOfferReady);\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
    )

class NextRealHostComCommit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fragment=m.SOURCE.read_text("utf-8")
    def test_owner_install_then_promote_then_host_gate(self):
        s=m.patch_owner(owner_fixture(),self.fragment)
        self.assertIn("m105CommitOriginalNextEpochAtSameOffer(",s)
        self.assertIn("m105NewOriginalHostTerminal_=false;",s)
        self.assertEqual(s.count("if(m105NewOriginalHostTerminal_)return false;"),2)
        frag=self.fragment
        self.assertTrue(frag.index("makeAccept(")<frag.index("installRealS3OriginalSession(")<
                        frag.index("m105PromoteS1SameOriginalOffer(")<
                        frag.index("onActualNewS3AndDxvkInstalled(")<
                        frag.index("originalAck=provisional;"))
        self.assertIn("session_=std::move(fresh.session);",frag)
        self.assertIn("s3_=std::move(fresh.s3);",frag)
        self.assertIn("loanFence_=std::move(fresh.loans);",frag)
        self.assertEqual(frag.count("m105NewOriginalHostTerminal_=true;"),3)
    def test_genuine_original_head_under_explicit_host_only_lab_macro(self):
        s=m.patch_host(host_fixture())
        self.assertIn("#if defined("+m.LAB+") && "+m.LAB,s)
        self.assertIn(m.MARK,s)
        self.assertIn("m105Owner.m105CommitOriginalNextEpochAtSameOffer(",s)
        self.assertIn("m105Owner.m105PrepareS1SameOriginalOffer(",s)
        self.assertIn("m105Owner.m105ProbeOriginalNextEpochNoAttach(",s)
        self.assertIn("m105Owner.receiveOriginalOffer(",s)
        self.assertIn("invalid.magic=0;invalid.hostSessionNonce=0;",s)
        self.assertIn("done=true; // retain static Host COM/S3 owner",s)
        self.assertEqual(s.count("case static_cast<Commands::D3D9Command>(0xfffdu):"),1)
        self.assertTrue(s.index("m105Owner.m105PrepareS1SameOriginalOffer(")<
                        s.index("m105Owner.m105CommitOriginalNextEpochAtSameOffer("))
    def test_no_new_ipc_lane_or_wiring_client_reset(self):
        s=m.patch_host(host_fixture())
        self.assertNotIn("new OriginalBridge",s)
        self.assertNotIn("OriginalBridge::Command(",s)
        self.assertNotIn("m105OriginalClientNextOffer(",s)
        self.assertNotIn("requestNextEpochOnOriginalQueue(",s)
    def test_irreversible_failure_never_returns_legacy(self):
        s=m.patch_host(host_fixture())
        self.assertIn("committed || uncertain?S_OK:S_FALSE",s)
        self.assertIn("response.send_data(uint32_t(sizeof(invalid)),&invalid);",s)
        self.assertIn("m105NewOriginalHostTerminal_",m.patch_owner(owner_fixture(),self.fragment))
        self.assertEqual(s.count("response.send_data(HRESULT(committed || uncertain?S_OK:S_FALSE));"),1)
        self.assertIn("done=true;",s)
    def test_exact_single_prepared_owner_cannot_double_stage(self):
        with self.assertRaises(ValueError):m.patch_owner(m.patch_owner(owner_fixture(),self.fragment),self.fragment)
        with self.assertRaises(ValueError):m.patch_host(m.patch_host(host_fixture()))
    def test_refuse_missing_S1_same_offer_admission(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("m105S1SameOfferCommit_.recordCompletedDrain(","fakeOldDrain("),self.fragment)
    def test_refuse_missing_old_true_ack(self):
        with self.assertRaises(ValueError):
            m.patch_owner(owner_fixture().replace("m105OriginalAuthenticatedOldAckUidForNextOffer()","fakeSourceUid()"),self.fragment)
    def test_refuse_missing_current_COM_roots(self):
        with self.assertRaises(ValueError):
            m.patch_host(host_fixture().replace("m105CurrentThreeOwnedRoots;","fakeRoot;"))
    def test_stop_if_s1_promote_fails_after_global_s3(self):
        self.assertIn("s1_m105_same_offer::Result::Promoted",self.fragment)
        self.assertIn("return Outcome::StopAfterMutation;",self.fragment)
        self.assertNotIn("return Outcome::RefusedBeforeMutation;",self.fragment.split("const bool installed=")[1])
    def test_single_compiled_new_Accept_needs_real_install(self):
        self.assertIn("const bool installed=ldb_m105_s3::installRealS3OriginalSession(",self.fragment)
        self.assertIn("s3_->isFor(installedKey_,realHostDevice)",self.fragment)
        self.assertIn("session_->ready()",self.fragment)
        self.assertIn("OriginalAccept provisional{};",self.fragment)

if __name__=="__main__":unittest.main()

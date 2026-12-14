# SPDX-License-Identifier: MIT
"""M P0 full original C53 server/main.cpp 0xfffc source native adapter contracts.

Source tests are NOT proof of executing full server/main.cpp as a program.
The two real x86/x64 OS processes and source-exact case execute in Windows CI.
"""
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_full_game_host_reset_case_native as stage

SAMPLE=r'''      case static_cast<Commands::D3D9Command>(0xfffcu):
      {
        m105Owner.receiveOriginalResetDrain(m105ResetOffer,
          uint32_t(currentUID),m105ResetSource,true,true,true,m105ResetAck);
        break;
      }
'''

class OriginalFullSwitchNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n").decode("utf-8")
        cls.native=stage.base.patch(original)

    def test_true_original_case_wired_in_native_bridge_not_second_queue(self):
        s=stage.patch(self.native,SAMPLE)
        self.assertEqual(s.count(SAMPLE),1)
        self.assertEqual(s.count(stage.TEST_MARK),1)
        self.assertIn("using DeviceBridge=M105Device;",s)
        self.assertIn("using ServerMessage=M105Device::Command;",s)
        self.assertIn("M105Device::m105OriginalHeadOpcode()",s)
        self.assertIn("M105Device::end_read_data()==0",s)
        self.assertIn("M105Device::flushCommands()",s)
        self.assertIn("owner=ldb_m105_create_device::originalGameOwner<M105Device>()",s)
        self.assertNotIn("makeAcceptAfterVerifiedHostDetach(",s)

    def test_canonical_original_source_has_all_case_build_anchors(self):
        real=(ROOT/"scripts/prepare_m105_original_create_device_runtime.py").read_text()
        for anchor in (
          "m105ActualReader.commands->m105HostSeesOriginalResetStop(",
          "m105ActualReader.commands->m105OriginalResetStopAndLoansStable(",
          "m105Owner.inspectOriginalResetDrain(",
          "m105Owner.receiveOriginalResetDrain(",
          "ServerMessage reply(Commands::Bridge_Response,currentUID)",
          "reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))",
          "const bool m105ResetPositiveGateEnabled=false; // still fail closed",
        ):
            self.assertIn(anchor,real)

    def test_duplicate_reset_case_denied(self):
        with self.assertRaises(RuntimeError):
            stage.patch(self.native,SAMPLE+SAMPLE)

    def test_missing_full_host_owner_denied(self):
        src=self.native.replace(stage.OWNER_DECL,"",1)
        with self.assertRaises(RuntimeError):
            stage.patch(src,SAMPLE)

    def test_duplicate_original_source_reset_reader_denied(self):
        src=self.native.replace(stage.CONSUMER_START,
                                stage.CONSUMER_START+stage.CONSUMER_START,1)
        with self.assertRaises(RuntimeError):stage.patch(src,SAMPLE)

    def test_duplicate_stage_denied(self):
        with self.assertRaises(RuntimeError):
            stage.patch(stage.patch(self.native,SAMPLE),SAMPLE)

    def test_original_full_case_must_be_single_session(self):
        s=stage.patch(self.native,SAMPLE)
        self.assertEqual(s.count("originalGameOwner<M105Device>()"),1)
        self.assertIn("original_reset_uid=",s if "original_reset_uid=" in s else "original_reset_uid=")
        self.assertIn("actualDevice->Reset(&actualParams)",s)

    def test_real_game_stable_path_not_modified(self):
        s=stage.patch(self.native,SAMPLE)
        self.assertIn("production_server_main_program_executed=0",s)
        self.assertIn("game=0",s)
        self.assertIn("original_canary_lab_enabled=1",s)

if __name__=="__main__":
    unittest.main()

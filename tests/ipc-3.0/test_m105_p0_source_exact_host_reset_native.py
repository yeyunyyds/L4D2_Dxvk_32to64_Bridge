# SPDX-License-Identifier: MIT
"""Strict source fixture guards: actual game's 0xfffc boolean physically run in test."""
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_source_exact_host_reset_native as stage

def mock_game_host():
    # Source scaffold for unit tests ONLY; Windows stage later extracts the
    # actual previously SHA-locked original C53 server/main.cpp case.
    return r'''      case static_cast<Commands::D3D9Command>(0xfffcu):
      {
        const bool m105ResetFrame=m105ResetBytes && m105ResetSize==sizeof(m105ResetOffer);
        const bool m105StopObserved=m105ResetFrame &&
          m105ActualReader.commands->m105HostSeesOriginalResetStop(...);
        const bool m105LoansReturned=m105StopObserved &&
          m105ActualReader.commands->m105OriginalResetStopAndLoansStable(...);
        const auto m105Preflight=m105Owner.inspectOriginalResetDrain(...);
        const bool m105ResetPositiveGateEnabled=false; // still fail closed
        const bool m105ResetAccepted=m105ResetFrame &&
          m105ResetPositiveGateEnabled &&
          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer &&
          m105Owner.receiveOriginalResetDrain(m105ResetOffer,
              uint32_t(currentUID),m105ResetSource,m105StopObserved,
              m105ResetPositiveGateEnabled && m105StopObserved,
              m105LoansReturned,m105ResetAck);
        {
          ServerMessage reply(Commands::Bridge_Response,currentUID);
          reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE));
        }
        break;
      }
      case IDirect3D9Ex_CreateDeviceEx:
'''

class NativeSourceParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n").decode("utf-8")
        cls.existing=stage.base.patch(cls.original)
        cls.decision=stage.extract_decision(mock_game_host())

    def test_exact_original_production_source_expression(self):
        self.assertTrue(self.decision.startswith(stage.DECISION_START))
        self.assertTrue(self.decision.endswith(stage.DECISION_END))
        self.assertIn("M105ResetGate::ReadyForOneWayFinalizer",self.decision)
        self.assertIn("m105ResetPositiveGateEnabled && m105StopObserved",self.decision)

    def test_source_exact_native_injection_unique(self):
        x=stage.inject(self.existing,self.decision)
        self.assertEqual(x.count(self.decision),1)
        self.assertEqual(x.count(stage.MARK),1)
        self.assertIn("false,originalResetStopProved,originalResetPoolProved,true",x)
        self.assertIn("true,false,originalResetPoolProved,true",x)
        self.assertIn("true,originalResetStopProved,false,true",x)
        self.assertIn("true,false,originalResetPoolProved,false",x)
        self.assertIn("true,originalResetStopProved,originalResetPoolProved,true",x)
        self.assertNotIn("makeAcceptAfterVerifiedHostDetach(",x)
        self.assertEqual(x.count("m105Owner.receiveOriginalResetDrain("),1)

    def test_original_default_off_must_remain(self):
        bad=mock_game_host().replace("false; // still fail closed","true; // still fail closed")
        with self.assertRaises(RuntimeError):
            stage.extract_decision(bad)

    def test_unknown_host_stop_must_refuse(self):
        bad=mock_game_host().replace("m105HostSeesOriginalResetStop(","wrongSourceStop(")
        with self.assertRaises(RuntimeError):stage.extract_decision(bad)

    def test_missing_source_owned_pool_scan_must_refuse(self):
        bad=mock_game_host().replace("m105OriginalResetStopAndLoansStable(","fakePoolClean(")
        with self.assertRaises(RuntimeError):stage.extract_decision(bad)

    def test_mismatched_original_ack_must_refuse(self):
        bad=mock_game_host().replace("Commands::Bridge_Response,currentUID","Commands::Bridge_Response,currentUID+1")
        with self.assertRaises(RuntimeError):stage.extract_decision(bad)

    def test_duplicate_reset_head_must_refuse(self):
        with self.assertRaises(RuntimeError):
            stage.extract_decision(mock_game_host()+stage.SOURCE_START)

    def test_unknown_hostowner_receiver_must_refuse(self):
        with self.assertRaises(RuntimeError):
            stage.extract_decision(mock_game_host().replace(
                "m105Owner.receiveOriginalResetDrain(m105ResetOffer,",
                "forgedAck(m105ResetOffer,"))

    def test_duplicate_source_injection_must_refuse(self):
        with self.assertRaises(RuntimeError):
            stage.inject(stage.inject(self.existing,self.decision),self.decision)

if __name__=="__main__":
    unittest.main()

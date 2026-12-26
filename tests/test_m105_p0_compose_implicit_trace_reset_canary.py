# SPDX-License-Identifier: MIT
"""Pure source composition negative tests; full compiled real Host64 in CI."""
import unittest
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_compose_implicit_trace_reset_canary as c

def sample():
    return r'''
#pragma message("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")
#pragma message("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")
      case static_cast<Commands::D3D9Command>(0xfffcu):
      {
        const uint32_t m105ResetSource=rpcHeader.pHandle;
        const bool m105ResetFrame=true;
        const bool m105StopObserved=m105HostSeesOriginalResetStop();
        const bool m105LoansReturned=m105OriginalResetStopAndLoansStable();
        const auto m105Preflight=m105Owner.inspectOriginalResetDrain();
        Logger::info("S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=");
        const bool m105ResetPositiveGateEnabled=false; // still fail closed
        const bool m105ResetAccepted=m105ResetFrame &&
          m105ResetPositiveGateEnabled &&
          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer &&
          m105Owner.receiveOriginalResetDrain(
              m105ResetOffer,uint32_t(currentUID),m105ResetSource,
              m105StopObserved,m105ResetPositiveGateEnabled && m105StopObserved,
              m105LoansReturned,m105ResetAck);
        {
          ServerMessage reply(Commands::Bridge_Response,currentUID);
          reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE));
          if(m105ResetAccepted)reply.send_data(uint32_t(sizeof(m105ResetAck)),&m105ResetAck);
        }
        break;
      }
      case IDirect3D9Ex_CreateDeviceEx:
'''

class Joint(unittest.TestCase):
    def test_trace_precedes_actual_canary_and_reply(self):
        x=c.compose(sample())
        self.assertLess(x.index(c.S1),x.index(c.M))
        self.assertLess(x.index(c.M),x.index("ServerMessage reply("))
        self.assertEqual(x.count(c.M),2)
        self.assertIn("#else\n"+c.canary.ORIGINAL+"\n#endif",x)
    def test_missing_trace_refused(self):
        with self.assertRaises(ValueError):c.compose(sample().replace(c.S1,"MISSING"))
    def test_unclosed_default_gate_refused(self):
        with self.assertRaises(ValueError):c.compose(sample().replace(c.canary.ORIGINAL,"m105ResetPositiveGateEnabled=true"))
    def test_duplicate_trace_refused(self):
        with self.assertRaises(ValueError):c.compose(sample().replace(c.S1,c.S1+c.S1))
    def test_duplicate_fifo_reset_refused(self):
        with self.assertRaises(ValueError):c.compose(sample()+c.RESET_START)
    def test_restage_refused(self):
        with self.assertRaises(ValueError):c.compose(c.compose(sample()))
    def test_fake_host_finalizer_refused(self):
        with self.assertRaises(ValueError):c.compose(sample().replace("m105Owner.receiveOriginalResetDrain(","forgedAck("))

if __name__=="__main__":unittest.main()

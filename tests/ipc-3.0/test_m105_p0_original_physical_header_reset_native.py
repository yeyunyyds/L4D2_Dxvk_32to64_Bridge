# SPDX-License-Identifier: MIT
"""Source-only M105 physical original C53 Host pHandle proof negatives.

MSVC native physical 2-PID runs must independently execute BOTH original
FIFO modes, no gameplay or actual game Host main executable implied.
"""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_original_physical_header_reset_native as stage

# Minimal switch used ONLY for Linux source adapter wiring tests. Windows
# separately extracts/executes the entire true production Host C53 case.
SAMPLE=r'''      case static_cast<Commands::D3D9Command>(0xfffcu):
      {
        const bool m105ResetAccepted=m105Owner.receiveOriginalResetDrain(
          m105ResetOffer,uint32_t(currentUID),m105ResetSource,true,true,true,m105ResetAck);
        ServerMessage reply(Commands::Bridge_Response,currentUID);
        reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE));
        break;
      }
'''

class OriginalHeadPhysicalHandle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src=stage.prior.SOURCE.read_bytes().replace(b"\r\n",b"\n").decode("utf-8")
        cls.native=stage.prior.patch(stage.prior.base.patch(src),SAMPLE)
        cls.realq=(ROOT/"scripts/prepare_pscs_m105_original_upload_transport.py").read_text()

    def test_exact_genuine_queue_head_pHandle_readonly_source(self):
        self.assertEqual(self.realq.count(stage.ORIGINAL_OPCODE),1)
        out=stage.queue_patch(self.realq)
        self.assertIn("m_header.pHandle:0u;",out)
        self.assertIn("!m_writerSide && m_current",out)
        self.assertIn("static_cast<uint16_t>(m_header.command)==0xfffcu",out)
        self.assertEqual(out.count("m105CurrentOriginalResetPHandle()"),1)
        self.assertNotIn("m105CurrentOriginalResetPHandle()",self.realq)
        with self.assertRaises(RuntimeError):stage.queue_patch(out)

    def test_full_actual_game_reset_case_stays_byte_exact(self):
        x=stage.fixture_patch(self.native)
        self.assertIn("const M105OriginalRpcHeader rpcHeader{actualOriginalSourceHandle};",x)
        self.assertNotIn(stage.ORIGINAL_P_HANDLE,x)
        self.assertIn("originalReader.commands->m105CurrentOriginalResetPHandle()",x)
        self.assertIn("actualOriginalSourceHandle==42u",x)
        self.assertIn("M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS",x)
        self.assertEqual(x.count(stage.MARK),1)
        self.assertEqual(x.count("m105Owner.receiveOriginalResetDrain("),1)
        self.assertEqual(x.count("reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE))"),1)
        self.assertEqual(x.count("originalGameOwner<M105Device>()"),1)

    def test_wrong_header_adapter_fails_closed(self):
        with self.assertRaises(RuntimeError):
            stage.fixture_patch(self.native.replace(
              stage.ORIGINAL_P_HANDLE,"const M105OriginalRpcHeader rpcHeader{99u};"))
    def test_source_uid_reply_is_not_replaced_by_new_ack(self):
        x=stage.fixture_patch(self.native)
        self.assertEqual(x.count("M105_P0_REAL_ORIGINAL_HOST64_FULL_RESET_CASE_PHYSICAL_PASS"),1)
        self.assertEqual(x.count("M105_P0_REAL_ORIGINAL_HEADER_PHANDLE_HOST64_PASS"),1)
        self.assertEqual(x.count("ServerMessage reply(Commands::Bridge_Response,currentUID)"),1)
        self.assertIn("M105Device::get_data()",x)
        self.assertIn("M105Device::m105OriginalHeadOpcode()",x)

    def test_double_source_insert_denied(self):
        with self.assertRaises(RuntimeError):stage.fixture_patch(stage.fixture_patch(self.native))
    def test_duplicate_fifo_header_opcode_refused(self):
        with self.assertRaises(RuntimeError):
            stage.queue_patch(self.realq.replace(
              stage.ORIGINAL_OPCODE,stage.ORIGINAL_OPCODE+stage.ORIGINAL_OPCODE))
    def test_no_game_reset_authorization(self):
        x=stage.fixture_patch(self.native)
        self.assertIn("production_server_main_program_executed=0",x)
        self.assertNotIn("original_game_reset_enabled=true",x)

if __name__=="__main__":
    unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/"scripts"))
from prepare_m88_remove_m74_hotlog import patch

OLD="""static int gM85NativeVersionDummy;
gM85NativeVersion.accepted(ldb_m85::Version::TextureV4,true);
Logger::info("M85_NATIVE_RECEIVER_ROUTE_SESSION " + report);
gM75Routes.draw(ldb_m75::Route::Direct,h.uid,device);
const auto command=static_cast<Commands::D3D9Command>(h.opcode);
#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
          if(m74BoundTexture && !m80V5Done &&
             (command==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
              command==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive))
            Logger::info(gC55RealHostResetSeen.load(std::memory_order_acquire)
              ? "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED"
              : "M74_REAL_HOST_PRE_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED");
#endif
"""
class M88FailClosed(unittest.TestCase):
    def test_remove_only_hot_logger(self):
        result=patch(OLD)
        self.assertNotIn("M74_REAL_HOST_",result)
        self.assertIn("gM85NativeVersion.accepted(",result)
        self.assertIn("gM75Routes.draw(",result)
        self.assertIn("const auto command=",result)
    def test_missing_pre_log_refuses(self):
        with self.assertRaisesRegex(ValueError,"markers"):
            patch(OLD.replace("M74_REAL_HOST_PRE_RESET_", "UNKNOWN_"))
    def test_missing_m85_attestation_refuses(self):
        with self.assertRaisesRegex(ValueError,"bounded"):
            patch(OLD.replace("gM85NativeVersion.accepted(","gM85NativeVersion.unknown("))
    def test_two_hot_loggers_refused(self):
        with self.assertRaisesRegex(ValueError,"markers"):
            patch(OLD+OLD)
    def test_changed_command_gate_refused(self):
        with self.assertRaisesRegex(ValueError,"match once"):
            patch(OLD.replace("!m80V5Done","m80V5Done"))
if __name__=="__main__":unittest.main()

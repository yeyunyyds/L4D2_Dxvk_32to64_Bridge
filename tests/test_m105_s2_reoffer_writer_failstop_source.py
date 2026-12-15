# SPDX-License-Identifier: MIT
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_s2_stage_reoffer_failure_writer_stop as stage

class OriginalClientSourceNegatives(unittest.TestCase):
    def test_real_writer_stop_waits_for_other_owner(self):
        s=(
          "m105AdmitOriginalCommandUnderWriterLock(\n"
          "m105-reset-native-publisher-sealed\n"
          "m105OriginalResetWriterBarrier()\n"
          "admitTypedPublicationUnderWriterLock()\n"
          +stage.ANCHOR
        )
        p=stage.patch_util(s)
        method=p[p.index("static bool m105StopOriginalWriterAfterReofferFailure()"):p.index(stage.ANCHOR)]
        self.assertLess(method.index("std::unique_lock<std::mutex> lock("),
                        method.index("m105OriginalResetWriterBarrier().poison()"))
        # The old pre-lock s_commandOwned early-exit would leave Writer Open.
        self.assertNotIn("|| s_commandOwned)return false",method)
        self.assertIn("State::Poisoned",method)
        self.assertEqual(p.count("m105StopOriginalWriterAfterReofferFailure()"),1)
    def test_not_added_to_nonfailure_success_path(self):
        part=stage.FAIL.replace("          ldb_m105_client_lifecycle::poison();",
              "          ldb_m105_client_lifecycle::poison();")
        source="".join(
          "HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+n+"(\n"+
          "requestNextEpochOnOriginalQueue<DeviceBridge>(\n"+
          "M105_M_REAL_CLIENT32_POSTRESET_NEXT_FFFD_CALLED_EXPLICIT_LAB\n"+
          part+"\n"+
          "template<bool EnableSync>\n"
          for n in ("Reset","ResetEx")
        )
        patched=stage.patch_device(source)
        self.assertEqual(patched.count("DeviceBridge::m105StopOriginalWriterAfterReofferFailure()"),2)
        self.assertEqual(patched.count(stage.GUARD),2)
        self.assertEqual(patched.count("m_resetState.failTransport();\\n          ldb_m105_client_lifecycle::poison();"),2)
        with self.assertRaisesRegex(ValueError,"source anchor drift|not real"):
          stage.patch_device(source.replace(stage.FAIL,"",1))
    def test_duplicate_actual_helper_fails_closed(self):
        s=("m105AdmitOriginalCommandUnderWriterLock(\n"
          "m105-reset-native-publisher-sealed\n"
          "m105OriginalResetWriterBarrier()\n"
          "admitTypedPublicationUnderWriterLock()\n"+
          stage.ANCHOR)
        p=stage.patch_util(s)
        with self.assertRaises(ValueError):stage.patch_util(p)

if __name__=="__main__":
    unittest.main()

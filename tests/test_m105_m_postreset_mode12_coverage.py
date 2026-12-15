# SPDX-License-Identifier: MIT
"""Negative source-contract tests for real C53 Reset post-epoch coverage stage."""
import pathlib
import sys
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_postreset_mode12_coverage as sut

CREATE=('originalGameCreateAttempted().exchange('
        'requestOnOriginalQueue<DeviceBridge>'
        'configureOriginalDrawMode(m105Mode)'
        '"client.m105OriginalGameSession",false')

def genuine_shaped_reset(name):
    return (
      "template<bool EnableSync>\n"
      "HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+name+"(x) {\n"
      "  requestResetDrainOnOriginalQueue<DeviceBridge>(test);\n"
      "  m105CompleteOriginalBackendResetAfterReply(test);\n"
      "  return m_resetState.complete(result, [&]() {\n"
      "    initImplicitObjects(presParam);\n"
      "    if(m105ResetBackendExpected) {\n"
      '      Logger::info("'+sut.READY_MARK+' method='+name+' local_implicit_built="+\n'
      "         std::to_string(1)+\n"
      +sut.READY_END+"\n"
      "    }\n"
      "  });\n"
      "}\n"
    )
def program():
    return genuine_shaped_reset("Reset")+genuine_shaped_reset("ResetEx")+"template<bool EnableSync>\n"

class ActualOriginalPostResetCoverage(unittest.TestCase):
    def test_original_tracked_source_still_has_disarm_not_postreset_rearm(self):
        source=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_client_resource_callsites.h").read_text("utf-8")
        self.assertIn("originalBackendResetFinishSource()",source)
        self.assertIn("s.enabled=false;s.identity={};s.authenticatedHostDeviceId=0;",source)
        self.assertIn("s.drawMode.store(0,std::memory_order_release);",source)
        self.assertTrue(sut.assert_real_route_contract(source,CREATE))
    def test_inserts_only_two_reset_and_resetex_snapshots(self):
        code=sut.patch_device(program())
        self.assertEqual(code.count(sut.EVENT),2)
        self.assertEqual(code.count("new_original_offer_verified=0"),2)
        self.assertEqual(code.count("pre_ready_source_scope=1 host_ack_proven=0 pixels_proven=0"),2)
        self.assertEqual(code.count("m105CompleteOriginalBackendResetAfterReply("),2)
        self.assertEqual(code.count("requestResetDrainOnOriginalQueue<DeviceBridge>("),2)
        self.assertNotIn("authorizeOneOriginalCreate(",code)
        self.assertNotIn("m105SubmitOriginalTyped(",code)
    def test_duplicate_stage_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"already inserted"):
            sut.patch_device(sut.patch_device(program()))
    def test_original_ready_fence_absent_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"Ready fence missing"):
            sut.patch_device(program().replace(sut.READY_MARK,"broken"))
    def test_stale_resetex_implicit_stage_rejected(self):
        code=program()
        s=code.index("::ResetEx(")
        code=code[:s]+code[s:].replace("    initImplicitObjects(presParam);","    missingOriginalLink(presParam);",1)
        with self.assertRaisesRegex(RuntimeError,"postbuild drift"):
            sut.patch_device(code)
    def test_actual_backend_reset_authentication_required(self):
        code=program().replace("m105CompleteOriginalBackendResetAfterReply(test);","m105BackendSOKIsEnough(test);",1)
        with self.assertRaisesRegex(RuntimeError,"postbuild drift"):
            sut.patch_device(code)
    def test_no_one_shot_source_means_cannot_claim_mode2_coverage(self):
        source=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_client_resource_callsites.h").read_text("utf-8")
        with self.assertRaisesRegex(RuntimeError,"one-shot"):
            sut.assert_real_route_contract(source,CREATE.replace("originalGameCreateAttempted().exchange(","oldFakeRearm("))
    def test_drifted_postbackend_disarm_rejected(self):
        source=(ROOT/"experiments/ipc-3.0/direct-span/m105_original_client_resource_callsites.h").read_text("utf-8")
        source=source.replace("s.faulted=false;s.drawMode.store(0,std::memory_order_release);","s.faulted=false;s.drawMode.store(2,std::memory_order_release);")
        with self.assertRaisesRegex(RuntimeError,"no longer disarms"):
            sut.assert_real_route_contract(source,CREATE)
    def test_no_new_epoch_implicitly_authorized(self):
        s=(ROOT/"scripts/m105_m_stage_postreset_mode12_coverage.py").read_text("utf-8")
        self.assertNotIn('authorizeOneOriginalCreate(uint32_t(getId())',s)
        self.assertIn('"postreset_typed_draw_requires_fresh_authentic_session":True',s)
        self.assertIn('"postreset_Mode1_Mode2_V2_consumption_proven":False',s)
        self.assertIn('no_fake_rearm=1',s)

if __name__=="__main__":
    unittest.main()

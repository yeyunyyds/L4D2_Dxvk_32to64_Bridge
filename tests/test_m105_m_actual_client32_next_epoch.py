#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Only source-transform unit tests; game compilation is a separate CI job."""
import pathlib
import sys
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_client32_next_epoch as m

def header():
    return (
        '#include "m105_original_reset_drain_protocol.h"\n'
        'namespace ldb_m105_create_device {\n'
        'SourceOpen requestOnOriginalQueue(uint32_t exactOriginalX86Device) {\n'
        '  m105CommitSourceArmAtOriginalWriterFence(0);\n'
        '  return SourceOpen::Armed;\n}\n'
        'OriginalResetOpen requestResetDrainOnOriginalQueue(uint32_t exactOriginalX86Device){\n'
        '  ldb_m105_reset::verifyAccept(offer,ack,reservedUid,true,oldHostKey,&nextEpoch);\n'
        '  m105FinishOriginalResetAfterAck(0);\n'
        '  return OriginalResetOpen::OldEpochDrained;\n}\n}\n'
    )
def original_reset(name):
    return (
       'template<bool EnableSync>\n'
       'HRESULT Direct3DDevice9Ex_LSS<EnableSync>::'+name+'() {\n'
       '  const HRESULT result = receiveResetResponse("'+name+'", currentUID);\n'
       '  if(m105ResetBackendExpected &&\n'
       '     !DeviceBridge::m105CompleteOriginalBackendResetAfterReply(\n'
       '         getId(),currentUID,result==D3D_OK,[](){\n'
       '           return originalBackendResetFinishSource();})) {\n'
       '    return D3DERR_DEVICELOST;\n'
       '  }\n'
       '#endif\n'
       '  return m_resetState.complete(result, [&]() {\n'
       '    initImplicitObjects(presParam);\n'
       '    Logger::info("M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE");\n'
       '    Logger::info("M105_GAME_CLIENT_POSTRESET_DRAW_COVERAGE"\n'
       +m.COVERAGE_END+'\n'
       '  });\n'
       '}\n'
    )
def device():
    return original_reset("Reset")+original_reset("ResetEx")+'template<bool EnableSync>\n'

class NextEpochStage(unittest.TestCase):
    def test_positive_original_header(self):
        s=m.patch_header(header())
        self.assertEqual(s.count("originalClientPostResetRearmGate()"),3)
        self.assertIn("m105ActualOldKey,nextEpoch,true",s)
        self.assertIn("m105InitialRealKey",s)
    def test_duplicate_source_denied(self):
        s=m.patch_header(header())
        with self.assertRaises(ValueError):m.patch_header(s)
    def test_missing_real_uid_verification_denied(self):
        with self.assertRaises(ValueError):
            m.patch_header(header().replace("ldb_m105_reset::verifyAccept(","verifyAcceptFake("))
    def test_missing_real_writer_fence_denied(self):
        with self.assertRaises(ValueError):
            m.patch_header(header().replace("m105CommitSourceArmAtOriginalWriterFence(","fakeCommit("))
    def test_positive_two_real_callbacks(self):
        s=m.patch_device(device())
        self.assertEqual(s.count("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method="),2)
        self.assertEqual(s.count(".onOriginalBackendResult("),2)
        self.assertEqual(s.count(".onRealClientImplicitRebuild(true,true,true)"),2)
        self.assertEqual(s.count("originalBackendResetFinishSource();"),2)
    def test_duplicate_stage_denied(self):
        with self.assertRaises(ValueError):
            m.patch_device(m.patch_device(device()))
    def test_missing_any_actual_source_denied(self):
        s=device().replace("m105CompleteOriginalBackendResetAfterReply(", "bad(",1)
        with self.assertRaises(ValueError):m.patch_device(s)
    def test_missing_true_ready_guard_denied(self):
        s=device().replace("M105_GAME_CLIENT_RESET_POSTREBUILD_READY_FENCE","fake",1)
        with self.assertRaises(ValueError):m.patch_device(s)
    def test_missing_actual_implicit_init_denied(self):
        with self.assertRaises(ValueError):
            m.patch_device(device().replace("initImplicitObjects(presParam);","pretend();",1))
    def test_no_extra_reset_fake(self):
        s=m.patch_device(device())
        self.assertNotIn("authorizeOneOriginalCreate(",s)
        self.assertNotIn("new_original_offer_verified=1",s)
        self.assertNotIn("SetStreamSource",s)

if __name__=="__main__":
    unittest.main()

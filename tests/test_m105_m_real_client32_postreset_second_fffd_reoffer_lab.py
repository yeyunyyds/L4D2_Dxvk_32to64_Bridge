#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Genuine original x86 Client32 Reset/ResetEx post-Reset second Offer guards."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_client32_postreset_second_fffd_reoffer_lab as m

def fixture():
    prefix=(
       "#include <cstdint>\n"
       '#pragma message("M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED")\n'
       "template ldb_m105_create_device::OriginalNextEpochOpen\n"
       "ldb_m105_create_device::requestNextEpochOnOriginalQueue<DeviceBridge>(uint32_t);\n"
    )
    def method(name):
        return (
          "template<bool EnableSync>\n"
          "HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+name+"() {\n"
          "  requestResetDrainOnOriginalQueue<DeviceBridge>(77);\n"
          "  m105ResetBackendExpected=true;\n"
          "  m105CompleteOriginalBackendResetAfterReply(77);\n"
          "  m105ResetBackendExpected=true;\n"
          "  m105ResetBackendExpected=true;\n"
          "  return m_resetState.complete(result, [&]() {\n"
          "    initImplicitObjects(presParam);\n"
          "    const bool m105LocalImplicitRebuilt=true;\n"
          "    const bool m105SourceStillLive=true;\n"
          "    if(!m105LocalImplicitRebuilt || !m105SourceStillLive) {\n"
          "      m_resetState.failTransport();\n"
          "      ldb_m105_client_lifecycle::poison();\n"
          "    }\n"
          "    if(m105LocalImplicitRebuilt && m105SourceStillLive) {\n"
          "      const bool m105NextEpochLocalReady=true;\n"
          "      m105Gate.onRealClientImplicitRebuild(true,true,true);\n"
          "      if(!m105NextEpochLocalReady) {\n"
          "        m_resetState.failTransport();\n"
          "        ldb_m105_client_lifecycle::poison();\n"
          "      }\n"
          '      Logger::info("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method='+name+' valid="+\n'
          '          " new_original_offer_sent=0 host_ack_proven=0 pixels_proven=0");\n'
          "    }\n"
          "  });\n"
          "}\n"
        )
    return prefix+method("Reset")+method("ResetEx")+"template<bool EnableSync>\nvoid after(){}\n"

class TrueResetAndResetExOnce(unittest.TestCase):
    def test_two_true_original_callback_calls_only_after_local_ready(self):
        s=m.patch_device(fixture())
        self.assertEqual(s.count(m.MARK),2)
        self.assertEqual(s.count("requestNextEpochOnOriginalQueue<DeviceBridge>("),3)
        self.assertEqual(s.count("OriginalNextEpochOpen::ArmedAfterNewHostAck"),2)
        self.assertEqual(s.count("configureOriginalDrawMode("),2)
        self.assertEqual(s.count("m105NextOriginalRearmOk=false;"),2)
        for method in m.METHODS:
            a=s.index("HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+method+"(")
            b=s.index("template<bool EnableSync>",a+25)
            section=s[a:b]
            self.assertLess(section.index("requestResetDrainOnOriginalQueue<DeviceBridge>("),
                            section.index("m105CompleteOriginalBackendResetAfterReply("))
            self.assertLess(section.index("m105CompleteOriginalBackendResetAfterReply("),
                            section.index("initImplicitObjects(presParam);"))
            self.assertLess(section.index("initImplicitObjects(presParam);"),
                            section.index("m105Gate.onRealClientImplicitRebuild("))
            self.assertLess(section.index("m105Gate.onRealClientImplicitRebuild("),
                            section.index(m.MARK))
            self.assertLess(section.index(m.MARK),
                            section.index("requestNextEpochOnOriginalQueue<DeviceBridge>("))
            self.assertIn("#if defined(REMIX_BRIDGE_CLIENT) && ",section)
            self.assertIn("defined("+m.LAB+") && "+m.LAB,section)
    def test_ack_then_configured_mode1_or_mode2(self):
        s=m.patch_device(fixture())
        for method in m.METHODS:
            section=s[s.index("HRESULT Direct3DDevice9Ex_LSS<EnableSync>::"+method+"("):]
            self.assertLess(section.index("OriginalNextEpochOpen::ArmedAfterNewHostAck"),
                            section.index('"client.m105OriginalDrawMode",0'))
            self.assertLess(section.index('"client.m105OriginalDrawMode",0'),
                            section.index("configureOriginalDrawMode("))
    def test_new_offer_only_when_old_gate_implicit_ready(self):
        s=m.patch_device(fixture())
        self.assertEqual(s.count("Phase::ImplicitReady"),2)
        self.assertEqual(s.count("previousVerifiedKeyForReoffer()"),2)
        self.assertEqual(s.count("ldb_m105_postreset::valid(m105ActualPrevHostKey)"),2)
        self.assertEqual(s.count("ldb_m105_client_lifecycle::runtime().faulted"),2)
        self.assertEqual(s.count('"client.m105OriginalGameSession",false'),2)
    def test_failstop_without_lambda_hard_hresult_return(self):
        s=m.patch_device(fixture())
        self.assertEqual(s.count("m_resetState.failTransport();"),6)
        self.assertEqual(s.count("ldb_m105_client_lifecycle::poison();"),6)
        self.assertNotIn("return D3DERR_DEVICELOST;",s)
        self.assertNotIn("LegacyHostDeclined",s)
    def test_no_extra_ipc_commands_or_per_draw_logs(self):
        s=m.patch_device(fixture())
        self.assertNotIn("DeviceBridge::Command(",s)
        self.assertNotIn("create_queue(",s)
        self.assertNotIn("new Bridge",s)
        self.assertNotIn("per_draw",s)
        self.assertEqual(s.count("M105_M_REAL_CLIENT32_NEXT_FFFD_REARM method="),2)
    def test_dup_source_rejected(self):
        with self.assertRaises(ValueError):m.patch_device(m.patch_device(fixture()))
    def test_missing_exact_old_host_uid_drains_rejected(self):
        s=fixture().replace("requestResetDrainOnOriginalQueue<DeviceBridge>(77);","badPretendOldAck();",1)
        with self.assertRaises(ValueError):m.patch_device(s)
    def test_missing_true_new_implicit_rebuilt_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_device(fixture().replace("initImplicitObjects(presParam);","fakeSwapchain();",1))
    def test_no_source_sender_instantiation_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_device(fixture().replace("M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED","fakeSender",1))
    def test_wrong_actual_ResetEx_callback_missing_rejected(self):
        with self.assertRaises(ValueError):
            m.patch_device(fixture().replace("m105NextEpochLocalReady=true","fakeLocalReady=true",1))
    def test_no_host_strict_verify_before_mode_in_src(self):
        text=m.SOURCE.read_text("utf-8")
        self.assertLess(text.index("verifyAccept(offer,response"),text.index("m105CommitSourceArmAtOriginalWriterFence("))
        self.assertLess(text.index("m105CommitSourceArmAtOriginalWriterFence("),text.index("onAuthenticatedNewHostAccept("))
        self.assertIn("OriginalBridge::waitForCommand(",text)
        self.assertIn("OriginalBridge::pop_front()",text)
if __name__=="__main__":unittest.main()

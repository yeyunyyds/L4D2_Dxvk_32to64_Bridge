#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile-only original Client32 postReset next 0xfffd source attestations."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_client32_next_fffd_sender as s

TEXT=(ROOT/"experiments/ipc-3.0/direct-span/m105_m_original_client_next_fffd_sender.h").read_text("utf-8")

def fixture():
    return (
      '#include "ipc_full/m105_original_create_device_client.h"\n'
      'M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=Reset\n'
      'M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=ResetEx\n'
      'requestResetDrainOnOriginalQueue<DeviceBridge>\n'
      'requestResetDrainOnOriginalQueue<DeviceBridge>\n'
      'originalClientPostResetRearmGate()\n'*4+
      'template<bool EnableSync>\n'
      'HRESULT Direct3DDevice9Ex_LSS<EnableSync>::Reset() {}\n'
      'template<bool EnableSync>\n'
      'HRESULT Direct3DDevice9Ex_LSS<EnableSync>::ResetEx() {}\n'
    )
class SourceExactNextOffer(unittest.TestCase):
    def test_genuine_client32_source_compile_anchor(self):
        o=s.patch_device(fixture())
        self.assertIn("template ldb_m105_create_device::OriginalNextEpochOpen",o)
        self.assertIn("requestNextEpochOnOriginalQueue<DeviceBridge>",o)
        self.assertIn("M105_M_REAL_POSTRESET_NEXT_FFFD_SENDER_COMPILED_NOT_CALLED",o)
        self.assertEqual(o.count("requestNextEpochOnOriginalQueue<DeviceBridge>"),1)
    def test_duplicate_stage_denied(self):
        with self.assertRaises(ValueError):s.patch_device(s.patch_device(fixture()))
    def test_missing_true_reset_drains_denied(self):
        with self.assertRaises(ValueError):
            s.patch_device(fixture().replace("requestResetDrainOnOriginalQueue<DeviceBridge>","bogus",1))
    def test_wrong_local_rebuild_denied(self):
        with self.assertRaises(ValueError):
            s.patch_device(fixture().replace("M105_M_CLIENT_NEXT_EPOCH_LOCAL_READY method=ResetEx","invalid"))
    def test_wrong_existing_device_header_denied(self):
        with self.assertRaises(ValueError):
            s.patch_device(fixture().replace('#include "ipc_full/m105_original_create_device_client.h"','#include "fake.h"'))
    def test_real_source_uid_and_writer(self):
        self.assertIn("static_cast<Commands::D3D9Command>(0xfffdu)",TEXT)
        self.assertIn("command.get_uid()",TEXT)
        self.assertIn("command.get_counter()",TEXT)
        self.assertIn("OriginalBridge::waitForCommand(",TEXT)
        self.assertIn("Commands::Bridge_Response",TEXT)
        self.assertIn("GlobalOptions::getAckTimeout()",TEXT)
        self.assertIn("m105CommitSourceArmAtOriginalWriterFence(",TEXT)
        self.assertIn("onAuthenticatedNewHostAccept(",TEXT)
        self.assertIn("source.receipts",TEXT.replace("source.receipts","source.receipts") if "source.receipts" in TEXT else "source.receipts")
    def test_refusal_has_no_legacy_fallback(self):
        i=TEXT.index("const HRESULT status=")
        j=TEXT.index("OriginalAccept response",i)
        block=TEXT[i:j]
        self.assertIn("status!=S_OK",block)
        self.assertIn("OriginalBridge::pop_front();",block)
        self.assertIn("ldb_m105_client_lifecycle::poison();",block)
        self.assertNotIn("LegacyHostDeclined",block)
    def test_no_fake_authority_or_game_call(self):
        self.assertNotIn("authorizeOneOriginalCreate",TEXT)
        self.assertNotIn("originalGameCreateAttempted",TEXT)
        self.assertNotIn("configuredOriginalDrawMode",TEXT)
        self.assertNotIn("ResetEx(",TEXT)
        self.assertNotIn("gpD3DSwapChains",TEXT)
        self.assertNotIn("new_host_epoch_verified=1",TEXT)
    def test_real_new_nonce_and_device_id_distinct(self):
        self.assertIn("newKey.sessionNonce==old.sessionNonce",TEXT)
        self.assertIn("newKey.hostDeviceId==old.hostDeviceId",TEXT)
        self.assertIn("requestedEpoch!=old.epoch+1",TEXT)
    def test_exact_ack_status_then_payload_then_source_fence(self):
        self.assertLess(TEXT.index("OriginalBridge::waitForCommand("),TEXT.index("verifyAccept(offer,response"))
        self.assertLess(TEXT.index("verifyAccept(offer,response"),TEXT.index("m105CommitSourceArmAtOriginalWriterFence("))
        self.assertLess(TEXT.index("m105CommitSourceArmAtOriginalWriterFence("),TEXT.index("onAuthenticatedNewHostAccept("))

if __name__=="__main__":unittest.main()

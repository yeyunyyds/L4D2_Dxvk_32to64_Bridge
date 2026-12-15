# SPDX-License-Identifier: MIT
"""M P0 source-locked original S3 atomic read-only Host preflight.

This asserts imported S3 #134 lock ordering, explicit production source pins,
and no new game Reset authorization. Native C++ execution is independent.
"""
import hashlib
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_original_s3_verified_host as stage

class M105S3AtomicOriginalSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header=(stage.SRC/"m102_verified_device.h").read_text()
    def test_production_source_exact_new_m_host_sha_lock(self):
        data=(stage.SRC/"m102_verified_device.h").read_bytes().replace(b"\r\n",b"\n")
        actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        self.assertEqual(actual,stage.LOCK["m102_verified_device.h"])
    def test_lock_is_held_across_actual_registry_private_preflight(self):
        s=self.header
        a=s.index("Status preflightOriginalHostRevocation(")
        b=s.index("void deviceLost() noexcept",a)
        code=s[a:b]
        self.assertIn("std::lock_guard<std::mutex> lock(mutex_);",code)
        self.assertIn("return registry_.preflightHostEpochRevocation(expectedOld.deviceEpoch);",code)
        self.assertEqual(code.count("lock(mutex_)"),1)
        self.assertNotIn("}\n    return registry_.preflightHostEpochRevocation",code)
        self.assertLess(code.index("if(resetting_||activeOperations_)"),
                        code.index("return registry_.preflightHostEpochRevocation"))
    def test_existing_original_reader_oneway_fence_not_weakened(self):
        owner=(stage.SRC/"m105_original_create_device_host.h").read_text()
        for part in ("receiveOriginalResetDrain(","loanFence_->closeToNewBorrows();",
                     "s3_->canBeginOriginalHostEpochRevocation()",
                     "session_->canRevokeHostRegistrationsAtOriginalReset",
                     "OriginalDrainAccept& response"):
            self.assertIn(part,owner)
    def test_default_game_host_reset_still_refuse_only(self):
        game=(ROOT/"scripts/prepare_m105_original_create_device_runtime.py").read_text()
        self.assertIn("const bool m105ResetPositiveGateEnabled=false; // still fail closed",game)
        self.assertIn("m105Owner.receiveOriginalResetDrain(",game)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",game)
    def test_compilation_proof_requires_real_inner_registry(self):
        actual=(ROOT/"tests/ipc-3.0/direct-span/test_m105_m_atomic_s3_original_preflight.cpp").read_text()
        self.assertIn('#include "m102_verified_device.h"',actual)
        self.assertIn("VerifiedDeviceRegistry verified(Old,{addRef,releaseRef},8)",actual)
        self.assertIn("preflightOriginalHostRevocation(Old)",actual)
        self.assertIn("obj.releaseWait.arrived()",actual)
        self.assertIn("verified.deviceLost()",actual)
        self.assertNotIn("preflightOriginalHostLostOwnershipDrained(",actual)
    def test_only_original_registry_blob_remains(self):
        self.assertEqual(stage.LOCK["m102_registry.h"],
                          "29bf2853bbdc6b390b2131d4b6a6c36c8ececcb5")
        self.assertEqual(stage.LOCK["m102_registry.cpp"],
                          "b28e6c0443dbd2af2f6ebf3da824535336d51cff")

if __name__=="__main__":
    unittest.main()

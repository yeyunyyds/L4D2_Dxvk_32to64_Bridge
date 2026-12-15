# SPDX-License-Identifier: MIT
"""Fail-closed source contract for actual original Client32/Host64 HostOwner.

This is source-only and does NOT claim live game HostOwner or screen pixels.
Windows CI must separately run TWO authentic x86/x64 C53 FIFO sessions.
"""
import hashlib
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_original_physical_full_hostowner_fixture as stage

class PhysicalFullOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=stage.SOURCE.read_text(encoding="utf-8")
        cls.staged=stage.patch(cls.original)

    def test_real_original_control_and_order(self):
        s=self.staged
        calls=[
            "requestOnOriginalQueue<M105Device>(42u)",
            "owner.receiveOriginalOffer(",
            "originalCreateResponse<M105Device>(",
            "m105SealOriginalWriterForReset(",
            "m105StampOriginalStopInsideCommand(",
            "m105HostSeesOriginalResetStop(",
            "m105OriginalResetStopAndLoansStable(",
            "owner.receiveOriginalResetDrain(",
            "actualDevice->Reset(&actualParams)",
            "m105CompleteOriginalBackendResetAfterReply(",
        ]
        for item in calls:
            self.assertIn(item,s)
        self.assertLess(s.index("owner.receiveOriginalOffer("),
                        s.index("owner.receiveOriginalResetDrain("))
        self.assertLess(s.index("m105StampOriginalStopInsideCommand("),
                        s.index("m105CompleteOriginalBackendResetAfterReply("))
        self.assertEqual(s.count("owner.receiveOriginalOffer("),1)
        self.assertEqual(s.count("owner.receiveOriginalResetDrain("),1)

    def test_full_owner_uses_actual_key_and_uid_not_fake(self):
        s=self.staged
        for text in (
          "m105_original_create_device_host.h",
          "SourceOpen::Armed",
          "installedHostDeviceKey(",
          "const ldb_m105::DeviceKey oldHostKey=negotiatedHostKey;",
          "ownerAccept.hostSessionNonce",
          "ownerAccept.hostDeviceId",
          "originalCreateHintRequired(42u)",
          "observeOriginalControlHint(",
          "onOriginalCreated(",
          "M105_FULL_HOSTOWNER_REGISTER_LIVE_VB_HOST64_PASS",
          "M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",
          "M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",
          "OwnerResetGate::ReadyForOneWayFinalizer",
          "OwnerResetGate::SourceStopMissing",
          "OwnerResetGate::PoolOrReaderBusy",
          "OwnerResetGate::MissingSession",
          "originalResetHostEpochRevokedAfterAck()",
          "originalBackendResetFinishSource()",
        ):
          self.assertIn(text,s)
        self.assertNotIn("testOnlyOwnerAbsent",s)
        self.assertNotIn("makeAcceptAfterVerifiedHostDetach(",s)
        self.assertNotIn("Host publishes original UID-correlated S_FALSE",s)
        self.assertNotIn("M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",s)
        self.assertNotIn("M105_ORIGINAL_CREATEDEVICE_INBAND_CLIENT32_DECLINE_PASS",s)
        self.assertNotIn("M105_C53_REAL_S3_AFTER_PHYSICAL_STOP_PASS",s)
        self.assertNotIn("test_only_ack=1",s)
        self.assertIn("M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_HOST64_ACCEPT_PASS",s)
        self.assertIn("M105_FULL_HOSTOWNER_CREATEDEVICE_INBAND_CLIENT32_ACCEPT_PASS",s)
        self.assertIn("owner_ack_verified=1",s)
        self.assertIn("M105_FULL_HOSTOWNER_INDEPENDENT_S3_AFTER_PHYSICAL_STOP_PASS",s)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",s)

    def test_full_owner_com_and_dll_native_lifetime(self):
        s=self.staged
        self.assertIn("realS3.reset();",s)
        self.assertLess(s.index("realS3.reset();"),
                        s.index("FreeLibrary(officialModule)"))
        self.assertLess(s.index("owner.receiveOriginalResetDrain("),
                        s.index("FreeLibrary(officialModule)"))
        self.assertIn("backend_dxvk261_reset_real=1",s)
        self.assertIn("hostowner_session=1 game_reset=0",s)
        self.assertIn("hostowner_session=1 game_pixels=0",s)

    def test_independent_native_runner_not_predecessor_marker(self):
        runner=(ROOT/"scripts"/"run_m105_original_physical_full_hostowner_test.py").read_text("utf-8")
        self.assertIn("def physical_full_owner_pair(paths,first):",runner)
        self.assertNotIn("physical_pair_with_exit_diagnostics",runner)
        self.assertIn("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS",runner)
        self.assertIn("M105_FULL_HOSTOWNER_PHYSICAL_STOP_S3_DETACH_HOST64_PASS",runner)
        self.assertIn("M105_FULL_HOSTOWNER_CREATE_AND_S3_RECEIPT_CLIENT32_PASS",runner)
        self.assertIn("owner_ack_verified=1",runner)
        self.assertIn("host64_and_client32_exit0",runner)
        self.assertIn("original_first_uid",runner)
        self.assertIn("test_only_ack=1",runner) # forbidden-list entry, NEVER positive proof
        self.assertNotIn('"M105_C53_REAL_PHYSICAL_STOP_AND_OFFICIAL261_S3_BACKEND_TWO_MODES_PASS" in',runner)

    def test_no_untrusted_original_fixture_drift(self):
        raw=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        self.assertEqual(sha,stage.prior.parent.EXPECTED_BLOB)
        with self.assertRaises((RuntimeError,ValueError)):
            stage.patch(self.original.replace(stage.HOST_OFFER_START,""))
        with self.assertRaises((RuntimeError,ValueError)):
            stage.patch(self.original.replace(stage.prior.HOST_CREATE_ANCHOR,""))

if __name__=="__main__":
    unittest.main()

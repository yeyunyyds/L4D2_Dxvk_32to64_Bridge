#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 actual M C53 pinned-source AFTER-stage DeviceLost proof negatives."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_s3_lost_ledger_host64_postsource as m

class MPostStageS3DeviceLost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old=(m.BASE/"m105_original_create_device_host.h").read_text("utf-8")
        cls.owner=m.before.patch_owner(m.before.prior.patch_owner(old))
    def test_exact_old_host_callback_uses_real_verified_registry(self):
        s=m.patch_owner(self.owner)
        self.assertIn("m105S3ReallyAlreadyLost",s)
        self.assertIn("s3_->canReconcileOriginalHostLostLedger()",s)
        self.assertIn("session_->reconcileAlreadyLostOriginalHostRegistrations(",s)
        self.assertIn("session_->revokeOriginalHostRegistrations(true,true)",s)
        self.assertIn("m105HostPostresetAdmission_.onRealHostOldEpochDetached(",s)
        self.assertIn("m105InspectOriginalNextOffer(",s)
        self.assertIn("tryOneFinalDrainClassified(",s)
        self.assertEqual(s.count("detachAfterRealDrain(request.nextEpoch,true,true)"),1)
    def test_against_pinned_canonical(self):
        for name,expected in m.LOCK.items():
            old=(m.BASE/name).read_bytes().replace(b"\r\n",b"\n")
            new=(m.VAR/name).read_bytes().replace(b"\r\n",b"\n")
            self.assertNotEqual(old,new)
            self.assertEqual(m.blob(new),expected)
    def test_no_direct_pr163_canonical_host_source_migration(self):
        original=(m.BASE/"m105_original_create_device_host.h").read_text("utf-8")
        self.assertNotIn("canReconcileOriginalHostLostLedger()",original)
        self.assertNotIn("m105S3ReallyAlreadyLost",original)
    def test_does_not_allow_fake_second_original_offer(self):
        s=m.patch_owner(self.owner)
        self.assertIn("offer.expectedDeviceEpoch!=1u",s)
        self.assertNotIn("receiveOriginalNextOffer(",s)
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("m105S3NewlyAttached=true",s)
    def test_require_real_original_host_fifo_stop(self):
        bad=self.owner.replace("tryOneFinalDrainClassified(","fakeResetRevoke(",1)
        with self.assertRaises(ValueError):m.patch_owner(bad)
    def test_wrong_original_host_session_refuses(self):
        bad=self.owner.replace("revokeOriginalHostRegistrations(","fakeRevoke(",1)
        with self.assertRaises(ValueError):m.patch_owner(bad)
    def test_no_double_stage(self):
        with self.assertRaises(ValueError):m.patch_owner(m.patch_owner(self.owner))
    def test_requires_real_original_oneway_detach(self):
        bad=self.owner.replace("detachAfterRealDrain(request.nextEpoch,true,true)","assumeOldComEmpty()",1)
        with self.assertRaises(ValueError):m.patch_owner(bad)

if __name__=="__main__":unittest.main()

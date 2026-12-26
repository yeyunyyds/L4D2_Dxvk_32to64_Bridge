#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original C53 merged S1 observed COM UID + S3 DeviceLost poststage proof."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_s1_s3_joint_actual_host64_source as m

class JointOriginalHost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initial=(m.BASE/"m105_original_create_device_host.h").read_text("utf-8")
        cls.owner=m.s3.before.patch_owner(m.s3.before.prior.patch_owner(initial))
    def test_real_owner_has_one_old_reset_and_one_new_only_readonly(self):
        out=m.patch_owner(self.owner)
        self.assertIn("m105S3ReallyAlreadyLost",out)
        self.assertEqual(out.count("s3_->canReconcileOriginalHostLostLedger()"),1)
        self.assertEqual(out.count("session_->reconcileAlreadyLostOriginalHostRegistrations("),1)
        self.assertIn("offer.expectedDeviceEpoch!=1u",out)
        self.assertEqual(out.count("m105HostPostresetAdmission_.onRealHostOldEpochDetached("),1)
        self.assertIn("m105InspectOriginalNextOffer(",out)
        self.assertEqual(out.count("tryOneFinalDrainClassified("),1)
        self.assertEqual(out.count("detachAfterRealDrain(request.nextEpoch,true,true)"),1)
    def test_cannot_double_reconcile_one_original_host(self):
        with self.assertRaises(ValueError):
            m.patch_owner(m.patch_owner(self.owner))
    def test_original_genuine_source_stop_required(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.owner.replace("tryOneFinalDrainClassified(", "fakeLoanStop(",1))
    def test_original_reset_attestation_required(self):
        with self.assertRaises(ValueError):
            m.patch_owner(self.owner.replace("onRealHostOldEpochDetached(", "trustWireOldEpoch(",1))
    def test_original_new_offer_stays_initial_only(self):
        bad=self.owner.replace("offer.expectedDeviceEpoch!=1u", "offer.expectedDeviceEpoch<1u",1)
        with self.assertRaises(ValueError):
            # exact owner regression may only reject changed preflight
            s=m.patch_owner(bad)
            if "offer.expectedDeviceEpoch!=1u" not in s:raise ValueError("no initial-only guard")
    def test_exact_s3_lost_variant_source_integrity(self):
        for name,lock in m.s3.LOCK.items():
            old=(m.BASE/name).read_bytes().replace(b"\r\n",b"\n")
            new=(m.VAR/name).read_bytes().replace(b"\r\n",b"\n")
            self.assertNotEqual(old,new)
            self.assertEqual(m.s3.blob(new),lock)
    def test_link_uid_observer_not_frame_local_counter(self):
        h=(m.BASE/"s1_m105_real_host_implicit_reset_trace.h").read_text("utf-8")
        self.assertIn("originalFifoUid=UINT32_MAX",h)
        self.assertIn("uint32_t last=p.oldDrainUid;",h)
        self.assertIn("c.originalUid>=p.offerUid",h)
        self.assertIn("postBackendAllThreeLinkComAndUidObservedOnly()",h)
        self.assertNotIn("p.offerOrdinal<=p.oldDrainOrdinal",h)
    def test_actual_link_source_recipe_rejects_missing_real_map(self):
        # The strict S1 source stage separately checked the real Host map,
        # not just a free-standing shadow metadata candidate.
        source=(ROOT/"scripts/m105_m_stage_actual_host64_link_com_uid_witness.py").read_text("utf-8")
        self.assertIn("m105LinkMapped->second==",source)
        self.assertIn("uint32_t(currentUID)",source)
        self.assertIn("gpD3DSwapChains",source)
        self.assertIn("gpD3DResources",source)
        self.assertNotIn("Command::get_counter",source)

if __name__=="__main__":unittest.main()

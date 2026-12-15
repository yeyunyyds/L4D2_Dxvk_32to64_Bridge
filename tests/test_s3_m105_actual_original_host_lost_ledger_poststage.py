#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 exact current-M original source locks + after-M#164 Owner composition."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s3_m105_stage_actual_original_host_lost_ledger_reconcile as s3
import m105_m_stage_actual_host64_next_epoch as m159
import m105_m_stage_real_host64_next_offer_readonly_preflight as m164


class ActualOriginalLostLedgerPoststage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files,cls.owner=s3.load_edits()

    def test_canonical_all_original_M_sha_locks_survive(self):
        s3.canonical_source_lock(self.files,self.owner)

    def test_six_disposable_real_host_edits_reconstruct_exact_git_blobs(self):
        for name, patch in self.files.items():
            with self.subTest(name=name):
                before=(s3.SRC/name).read_bytes().replace(b"\r\n",b"\n")
                new=s3.apply_exact(before,patch,name)
                self.assertEqual(s3.gitblob(new),patch["after_gitblob"])
                self.assertNotEqual(new,before)

    def test_six_real_host_edits_fail_closed_on_stale_preimage(self):
        for name,patch in self.files.items():
            with self.subTest(name=name):
                original=(s3.SRC/name).read_bytes().replace(b"\r\n",b"\n")
                with self.assertRaisesRegex(ValueError,"preimage mismatch"):
                    s3.apply_exact(original+b" ",patch,name)
                if patch["edits"]:
                    malicious=dict(patch)
                    malicious["edits"]=[dict(change) for change in patch["edits"]]
                    malicious["edits"][0]["new"]+=" "  # wrong post SHA
                    with self.assertRaisesRegex(ValueError,"modified C\\+\\+"):
                        s3.apply_exact(original,malicious,name)

    def test_real_original_owner_after_both_M_stages_accepted_once(self):
        original=(s3.SRC/s3.OWNER).read_text("utf-8")
        m159owner=m159.patch_owner(original)
        m164owner=m164.patch_owner(m159owner)
        patched=s3.apply_owner(m164owner.encode(),self.owner).decode()
        self.assertEqual(patched.count("authenticS3AlreadyLost"),3)
        self.assertIn("reconcileAlreadyLostOriginalHostRegistrations(",patched)
        self.assertIn("m105InspectOriginalNextOffer(",patched)
        self.assertIn("m105HostPostresetAdmission_.onRealHostOldEpochDetached(",patched)
        self.assertEqual(patched.count("receiveOriginalResetDrain("),1)
        with self.assertRaisesRegex(ValueError,"prepared M Host owner"):
            s3.apply_owner(patched.encode(),self.owner)

    def test_raw_canonical_owner_must_not_be_patched_before_M_stages(self):
        original=(s3.SRC/s3.OWNER).read_bytes()
        with self.assertRaisesRegex(ValueError,"prepared M Host owner finalizer changed"):
            s3.apply_owner(original,self.owner)

    def test_old_recovery_never_activates_new_offer(self):
        original=(s3.SRC/s3.OWNER).read_text("utf-8")
        patched=s3.apply_owner(
            m164.patch_owner(m159.patch_owner(original)).encode(),self.owner)
        self.assertIn(b"revokeOriginalHostRegistrations(true,true)",patched)
        self.assertIn(b"canReconcileOriginalHostLostLedger()",patched)
        self.assertNotIn(b"onActualNewS3AndDxvkInstalled(",patched)
        self.assertNotIn(b"originalClientPostResetRearmGate().onAuthenticatedNewHostAccept",patched)


if __name__=="__main__":
    unittest.main()

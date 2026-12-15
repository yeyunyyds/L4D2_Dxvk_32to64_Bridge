# SPDX-License-Identifier: MIT
import hashlib
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import s4_m105_real_game_result5_evidence as m

UID=30290
HOST=(
    "[Host] M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY"
    " result=5 eligible_for_future_COM_promotion=0 real_original_uid=30290"
    " expected_epoch=2 original_host_new_S3=0 fresh_0xfffd_ACK=0 pixels=0\n"
).encode()
CLIENT=("[Client] M105_M_REAL_CLIENT32_NEXT_FFFD_REARM verified=0\n").encode()
ROOT=(
    "[Host] M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION uid=30290"
    " snapshot_ready=1 link_uid_order=1 root_result=2 owned_count=4"
    " no_gate_override=1\n"
).encode()
FINGERPRINT=(
    "[Host] M105_M_GAME_HOST_NEXT_FFFD_RESULT5_FINGERPRINT uid=30290"
    " backend_seen=1 shadow_unverified=1 chain=1 backbuffer=1 depth=1"
    " shadow_poison=0 mapped_input=0 phase=2"
    " x86_next_offer_published=1 ack=0 no_gate_override=1\n"
).encode()
SCOPE=(
    "[Host] M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE uid=30290"
    " shape_valid=1 inventory_complete=1 root_matches=3"
    " root_map_missing=0 root_map_changed=0 root_owned_wrong=0"
    " current_chain_child_matches=1 current_chain_child_wrong=0"
    " extra_unscoped=0 extra_other_owner=0 no_gate_override=1\n"
).encode()
def receipt(h=HOST,c=CLIENT):
    return {"schema":m.SCHEMA,"field_session_kind":"actual_original_game_Mode0",
            "client_log_sha256":hashlib.sha256(c).hexdigest(),
            "host_log_sha256":hashlib.sha256(h).hexdigest(),
            "mode":0,"user_observed_frozen":True,
            "user_observed_motion_after_reset":False,
            "reset_api":"Reset","backend_reset_succeeded":True,
            "present_s_ok_before_reset":True,"next_offer_uid":UID}

class Field(unittest.TestCase):
    def test_real_archived_core_and_unknown_future_root(self):
        r=m.audit(receipt(),CLIENT,HOST)
        self.assertEqual(r["host_preflight_result"],5)
        self.assertEqual(r["owned_root_diagnostic"],"NOT_OBSERVED")
        self.assertFalse(r["specific_subpredicate_root_cause_proven"])
        self.assertFalse(r["mode2_allowed"])
    def test_future_bounded_diagnostic_cannot_prove_pixels(self):
        host=HOST+ROOT+FINGERPRINT
        x=m.audit(receipt(host),CLIENT,host)
        self.assertEqual(x["owned_root_diagnostic"],"UNEXPECTED_OWNED_COUNT")
        self.assertFalse(x["api_present_s_ok_proves_displayed_pixels"])
    def test_new_scope_explicit_healthy_roots_but_extra_child_not_causal(self):
        h=HOST+ROOT+FINGERPRINT+SCOPE
        r=m.audit(receipt(h),CLIENT,h)
        self.assertEqual(r["owned_root_scope"]["root_matches"],3)
        self.assertEqual(r["owned_root_scope"]["current_chain_child_matches"],1)
        self.assertTrue(r["global_owned_count_not_root_identity_proof"])
        self.assertFalse(r["specific_subpredicate_root_cause_proven"])
    def test_scope_not_seen_in_original_old_build(self):
        r=m.audit(receipt(),CLIENT,HOST)
        self.assertIsNone(r["owned_root_scope"])
    def test_scope_without_root_rejection_refused(self):
        h=HOST+SCOPE
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_scope_wrong_original_uid_refused(self):
        h=HOST+ROOT+SCOPE.replace(b"uid=30290",b"uid=5")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_scope_bad_three_root_sum_refused(self):
        h=HOST+ROOT+SCOPE.replace(b"root_matches=3",b"root_matches=4")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_scope_missing_root_attestation_not_forged(self):
        h=HOST+ROOT+SCOPE.replace(b"root_matches=3",b"root_matches=2")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_scope_false_gate_override_refused(self):
        h=HOST+ROOT+SCOPE.replace(b"no_gate_override=1",b"no_gate_override=0")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_tampered_host_hash_fails(self):
        with self.assertRaises(ValueError):m.audit(receipt(),CLIENT,HOST+b"tampered")
    def test_wrong_uid_fails(self):
        x=receipt();x["next_offer_uid"]=30291
        with self.assertRaises(ValueError):m.audit(x,CLIENT,HOST)
    def test_wrong_epoch_fails(self):
        h=HOST.replace(b"expected_epoch=2",b"expected_epoch=3")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_fake_success_fails(self):
        h=HOST.replace(b"result=5",b"result=0")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_client_new_epoch_accepted_fails(self):
        c=CLIENT.replace(b"verified=0",b"verified=1")
        with self.assertRaises(ValueError):m.audit(receipt(HOST,c),c,HOST)
    def test_replayed_host_preflight_fails(self):
        h=HOST+HOST
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_host_ack_claim_fails(self):
        h=HOST.replace(b"fresh_0xfffd_ACK=0",b"fresh_0xfffd_ACK=1")
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_false_positive_owned_root_match_fails(self):
        root=ROOT.replace(b"root_result=2",b"root_result=0")
        h=HOST+root
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_mismatched_root_uid_fails(self):
        root=ROOT.replace(b"uid=30290",b"uid=1")
        h=HOST+root
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_mixed_mode_fails(self):
        x=receipt();x["mode"]=2
        with self.assertRaises(ValueError):m.audit(x,CLIENT,HOST)
    def test_moving_screen_contradiction_fails(self):
        x=receipt();x["user_observed_motion_after_reset"]=True
        with self.assertRaises(ValueError):m.audit(x,CLIENT,HOST)
    def test_later_result5_diagnostic_wrong_ack_fails(self):
        f=FINGERPRINT.replace(b"ack=0",b"ack=1")
        h=HOST+f
        with self.assertRaises(ValueError):m.audit(receipt(h),CLIENT,h)
    def test_root_result_unobserved_source_not_invented(self):
        h=HOST+FINGERPRINT
        r=m.audit(receipt(h),CLIENT,h)
        self.assertIsNone(r["owned_root_rejection"])
    def test_bad_host_sha_claim_fails(self):
        x=receipt();x["host_log_sha256"]="f"*64
        with self.assertRaises(ValueError):m.audit(x,CLIENT,HOST)

if __name__=="__main__":unittest.main()

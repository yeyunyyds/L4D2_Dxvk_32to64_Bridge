# SPDX-License-Identifier: MIT
import hashlib
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import s4_m105_current_child_admission_review as m

UID=30365
PREFLIGHT=(
    "M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY"
    " result=6 eligible_for_future_COM_promotion=1"
    " real_original_uid=30365 expected_epoch=2"
    " original_host_new_S3=0 fresh_0xfffd_ACK=0 pixels=0\n")
ROOT=(
    "M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION uid=30365"
    " snapshot_ready=1 link_uid_order=1 root_result=2 owned_count=4"
    " no_gate_override=1\n")
SCOPE=(
    "M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE uid=30365"
    " shape_valid=1 inventory_complete=1 root_matches=3"
    " root_map_missing=0 root_map_changed=0 root_owned_wrong=0"
    " current_chain_child_matches=1 current_chain_child_wrong=0"
    " extra_unscoped=0 extra_other_owner=0 no_gate_override=1\n")
CHILD=(
    "M105_M_GAME_HOST_NEXT_FFFD_CURRENT_CHILD_ADMITTED uid=30365"
    " roots=3 children=1 old_drain_required=1 ack=0 pixels=0\n")
CLIENT="M105_M_REAL_CLIENT32_NEXT_FFFD_REARM verified=0\n"
def sample():
    h=(ROOT+SCOPE+CHILD+PREFLIGHT).encode()
    c=CLIENT.encode()
    return {
        "schema":m.SCHEMA,"mode":0,"actual_original_game_session":True,
        "next_offer_uid":UID,"host_log_sha256":hashlib.sha256(h).hexdigest(),
        "client_log_sha256":hashlib.sha256(c).hexdigest()
    },c,h
def test_case(change=None,modify_receipt=None):
    doc,client,host=sample()
    if change:host=change(host);doc["host_log_sha256"]=hashlib.sha256(host).hexdigest()
    if modify_receipt:modify_receipt(doc)
    return m.audit(doc,client,host)
class Gate(unittest.TestCase):
    def test_valid_candidate_still_no_ack_or_pixels(self):
        r=test_case()
        self.assertEqual(r["status"],"ACTUAL_LOG_SOURCE_CHILD_CANDIDATE_ONLY")
        self.assertFalse(r["client_rearm_independently_authenticated"])
        self.assertFalse(r["actual_game_postreset_pixels_proven"])
        self.assertFalse(r["mode2_allowed"])
    def test_non_source_member_uid_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"uid=30365",b"uid=30366",1))
    def test_wrong_child_count_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"children=1",b"children=2"))
    def test_wrong_strict_root_verdict_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"root_result=2",b"root_result=0"))
    def test_missing_root_scope_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(SCOPE.encode(),b""))
    def test_incomplete_inventory_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"inventory_complete=1",b"inventory_complete=0"))
    def test_foreign_owned_entries_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"extra_other_owner=0",b"extra_other_owner=1"))
    def test_required_root_wrong_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"root_owned_wrong=0",b"root_owned_wrong=1"))
    def test_host_ack_overclaim_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"fresh_0xfffd_ACK=0",b"fresh_0xfffd_ACK=1"))
    def test_host_child_claims_pixels_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"pixels=0",b"pixels=1",1))
    def test_wrong_preflight_gate_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"result=6",b"result=5"))
    def test_fake_original_log_hash_fails(self):
        with self.assertRaises(ValueError):
            test_case(modify_receipt=lambda x:x.update(host_log_sha256="0"*64))
    def test_missing_admission_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(CHILD.encode(),b""))
    def test_wrong_phase_old_epoch_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v.replace(b"expected_epoch=2",b"expected_epoch=1"))
    def test_client_marker_is_not_proof(self):
        r=test_case()
        self.assertEqual(r["client_verified_flag_if_present"],0)
        self.assertFalse(r["host_new_80b_ack_proven_by_this_marker"])
    def test_duplicate_admission_fails(self):
        with self.assertRaises(ValueError):
            test_case(lambda v:v+CHILD.encode())
if __name__=="__main__":unittest.main()

# SPDX-License-Identifier: MIT
"""Synthetic log contract tests, not another runtime Reset fixture."""
import hashlib
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import s2_m105_client_rebuild_capture_review as review
import s1_m105_p0_reset_epoch_log_join as s1

D="M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED method=Reset\n"
L="M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=20 source_scope_closed=1 host_delivered=0\n"
F=review.MARK+" method=Reset local_implicit_built=1 source_alive=1 backend_s_ok_not_host_link_ack=1 game_pixels=0\n"
P="S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=3 original_uid=25 source_scope_closed=1 host_delivered=0\n"
C=D+L+F+P
H="event=reset_backend_result api=Reset object_id=0x1234 uid=18 hresult=0x00000000\n"
POS="CLIENT_LOCAL_PRE_READY_FENCE_AND_LATER_PRESENT_SOURCE_SCOPE_OBSERVED"

def cap(c,h):
    return dict(schema=s1.INPUT_SCHEMA,same_launch_checked_by_m=True,
                client_log_sha256=hashlib.sha256(c.encode()).hexdigest(),
                host_log_sha256=hashlib.sha256(h.encode()).hexdigest(),
                client_binary_sha256="a"*64,host_binary_sha256="b"*64,
                dxvk261_binary_sha256="c"*64,launch_receipt_sha256="d"*64)

class ClientCapture(unittest.TestCase):
    def audit(self,c=C,h=H,m=None):
        return review.audit(c,h,cap(c,h) if m is None else m)
    def test_positive_marker_is_not_ready_or_host_or_display_proof(self):
        for c,h in ((C,H),(C.replace("Reset","ResetEx"),H.replace("Reset","ResetEx"))):
            x=self.audit(c,h)
            self.assertEqual(x["assessment"],POS)
            self.assertTrue(x["client_rebuild_positive_marker_observed"])
            for k in ("actual_client_ready_store_observed","host_link_ack_proven",
                      "display_motion_proven","release_approved","reset_authorized"):
                self.assertFalse(x[k])
    def test_first_missing_and_failed_steps(self):
        for c,h,reason in (
          ("",H,"CLIENT_DRAIN_SUCCESS_NOT_OBSERVED"),
          (C,"","HOST_BACKEND_RESULT_NOT_OBSERVED"),
          (C,H.replace("00000000","88760868"),"HOST_BACKEND_RESET_FAILED"),
          (D+L+P,H,"CLIENT_POSTREBUILD_FENCE_NOT_OBSERVED"),
          (C.replace("local_implicit_built=1","local_implicit_built=0"),H,"CLIENT_POSTREBUILD_FENCE_REJECTED"),
          (C.replace("source_alive=1","source_alive=0"),H,"CLIENT_POSTREBUILD_FENCE_REJECTED"),
          (D+F+P,H,"CLIENT_NEW_LINK_NOT_OBSERVED"),
          (D+L+F,H,"LOCAL_REBUILD_FENCE_POSITIVE_NO_LATER_PRESENT_WITNESS"),
          (D+L+P+F,H,"UNEXPECTED_POSTDRAIN_PRESENT_BEFORE_REBUILD_FENCE"),
          (C+"M105_GAME_CLIENT_RESET_BLOCKED method=Reset\n",H,"CLIENT_DRAIN_BLOCKED_OR_MIXED_CAPTURE")):
            with self.subTest(reason=reason):
                self.assertEqual(self.audit(c,h)["assessment"],reason)
    def test_reject_inconsistent_source(self):
        for c,h,reason in (
          (C+F,H,"MULTIPLE_OR_AMBIGUOUS_RESET_CYCLES"),
          (C.replace("source_alive=1","source_alive=2"),H,"MALFORMED"),
          (C.replace("method=Reset local","method=ResetEx local"),H,"FENCE_WRONG_METHOD_OR_ORDER"),
          (D+F+L+P,H,"NEW_LINK_NOT_BEFORE_REBUILD_FENCE"),
          (C.replace("uid=20","uid=18"),H,"STALE_OR_WRAPPED_NEW_LINK_UID"),
          (C.replace("uid=25","uid=19"),H,"STALE_OR_WRAPPED_POSTREBUILD_PRESENT_UID"),
          (C,H.replace("api=Reset","api=ResetEx"),"CLIENT_HOST_METHOD_MISMATCH")):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError,reason):
                    self.audit(c,h)
    def test_capture_hash(self):
        m=cap(C,H);m["client_log_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"client_log_hash_drift"):
            self.audit(m=m)
if __name__=="__main__":
    unittest.main()

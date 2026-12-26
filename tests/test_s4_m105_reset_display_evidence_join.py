# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_reset_display_evidence_join.py"
spec=importlib.util.spec_from_file_location("s4join",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def fixture():
 h=lambda x:hashlib.sha256(x.encode()).hexdigest()
 return {"schema":m.SCHEMA,"runs":[{"run_id":"same-package-1","mode":"mode0",
   "source":{"client_build_sha256":h("client"),"host_build_sha256":h("host"),
     "host_d3d9_sha256":h("dxvk"),"client_session":"sess-a","host_session":"sess-a",
     "source_device":"device-a","host_device":"device-a"},
   "reset":{x:True for x in ("offer_seen","host_stop_authenticated","host_pool_drained",
       "s3_owner_retired","ack_verified","backend_reset_once","backend_success_reply_authenticated",
       "source_legacy_reopened")},
   "display":dict({x:True for x in ("user_observed_motion","display_capture_process_attributed",
       "display_capture_swapchain_attributed","device_identity_verified",
       "continuous_motion_interval_verified")},
       user_observed_frozen=False,physical_display_samples=8,physical_digest_changes=5,
       host_present_enter=600,host_present_return=600,
       client_present_enter=600,client_present_return=600)}]}
class Join(unittest.TestCase):
 def status(self,f):
  d=fixture();f(d["runs"][0]);return m.audit(d)["runs"][0]
 def test_even_all_claims_never_promote(self):
  x=self.status(lambda r:None)
  self.assertEqual(x["stage"],"SUBMITTED_RESET_AND_DISPLAY_EVIDENCE_REQUIRES_INDEPENDENT_REVIEW")
  self.assertFalse(x["reset_in_game_independently_proven"])
  self.assertFalse(x["visible_motion_independently_proven"])
  self.assertFalse(x["fps_eligible"])
 def test_static_picture_host_return_600(self):
  x=self.status(lambda r:r["display"].update(user_observed_frozen=True,user_observed_motion=False,
                                               physical_digest_changes=0))
  self.assertEqual(x["stage"],"VISIBLE_FREEZE_CONFIRMED")
 def test_cross_session_cannot_join(self):
  x=self.status(lambda r:r["source"].update(host_session="old-run"))
  self.assertEqual(x["stage"],"SAME_SESSION_NOT_PROVEN")
 def test_missing_dll(self):
  x=self.status(lambda r:r["source"].update(host_d3d9_sha256=None))
  self.assertEqual(x["stage"],"MATCHED_BINARY_BUILD_UNKNOWN")
 def test_wrong_owner_even_if_presents_returned(self):
  x=self.status(lambda r:r["source"].update(host_device="unrelated"))
  self.assertEqual(x["stage"],"SAME_DISPLAY_DEVICE_NOT_PROVEN")
 def test_device_proof_unknown(self):
  x=self.status(lambda r:r["display"].update(device_identity_verified=None))
  self.assertEqual(x["stage"],"SAME_DISPLAY_DEVICE_NOT_PROVEN")
 def test_ack_without_backend(self):
  x=self.status(lambda r:r["reset"].update(backend_reset_once=False))
  self.assertEqual(x["stage"],"RESET_FULL_CHAIN_NOT_PROVEN")
 def test_reset_not_wired_current_m(self):
  x=self.status(lambda r:r["reset"].update(host_stop_authenticated=False,s3_owner_retired=None))
  self.assertEqual(x["stage"],"RESET_FULL_CHAIN_NOT_PROVEN")
 def test_good_reset_missing_dynamic_frames(self):
  x=self.status(lambda r:r["display"].update(physical_digest_changes=None))
  self.assertEqual(x["stage"],"PRESENT_OR_ACK_NOT_VISUAL_CONTINUITY")
 def test_good_reset_missing_provenance(self):
  x=self.status(lambda r:r["display"].update(display_capture_swapchain_attributed=None))
  self.assertEqual(x["stage"],"PRESENT_OR_ACK_NOT_VISUAL_CONTINUITY")
 def test_more_returns_than_enters_invalid(self):
  d=fixture();d["runs"][0]["display"]["host_present_return"]=601
  with self.assertRaises(m.Invalid):m.audit(d)
 def test_invalid_digest_sha(self):
  d=fixture();d["runs"][0]["source"]["host_build_sha256"]="placeholder"
  with self.assertRaises(m.Invalid):m.audit(d)
 def test_conflicting_user_observation(self):
  d=fixture();d["runs"][0]["display"]["user_observed_frozen"]=True
  with self.assertRaises(m.Invalid):m.audit(d)
 def test_excess_display_digest_changes(self):
  d=fixture();d["runs"][0]["display"]["physical_digest_changes"]=9
  with self.assertRaises(m.Invalid):m.audit(d)
 def test_off_session_unknown_never_eligible(self):
  d=fixture();d["runs"][0]["mode"]="off";d["runs"][0]["reset"]={}
  self.assertFalse(m.audit(d)["runs"][0]["fps_eligible"])
 def test_two_sessions_not_combined(self):
  d=fixture();another=copy.deepcopy(d["runs"][0]);another["run_id"]="second"
  another["source"]["host_session"]="different"
  d["runs"].append(another);rows=m.audit(d)["runs"]
  self.assertEqual(rows[0]["stage"],"SUBMITTED_RESET_AND_DISPLAY_EVIDENCE_REQUIRES_INDEPENDENT_REVIEW")
  self.assertEqual(rows[1]["stage"],"SAME_SESSION_NOT_PROVEN")
class LatestMResetAdversarial(unittest.TestCase):
 def stage(self,mutate):
  d=fixture();mutate(d["runs"][0])
  return m.audit(d)["runs"][0]
 def test_empty_frozen_not_legacy_open(self):
  x=self.stage(lambda r:r["reset"].update(source_reset_phase="Frozen",
       source_active_resources=0,source_legacy_reopened=True))
  self.assertEqual(x["stage"],"FROZEN_EMPTY_PREMATURE_LEGACY_REOPEN")
  self.assertFalse(x["full_reset_claim_chain_present"])
 def test_empty_host_revoked_not_legacy_open(self):
  x=self.stage(lambda r:r["reset"].update(source_reset_phase="HostRevoked",
       source_active_resources=0,source_legacy_reopened=True))
  self.assertTrue(x["frozen_empty_reopen_contradiction"])
 def test_empty_normal_after_real_backend_submitted(self):
  x=self.stage(lambda r:r["reset"].update(source_reset_phase="Normal",
       source_active_resources=0,source_legacy_reopened=True))
  self.assertFalse(x["frozen_empty_reopen_contradiction"])
  self.assertEqual(x["stage"],"SUBMITTED_RESET_AND_DISPLAY_EVIDENCE_REQUIRES_INDEPENDENT_REVIEW")
  self.assertFalse(x["reset_in_game_independently_proven"])
 def test_zero_public_still_original_ticket_outstanding(self):
  x=self.stage(lambda r:r["reset"].update(host_public_resources=0,
       host_outstanding_original_loans=1,s3_owner_retired=True))
  self.assertEqual(x["stage"],"PUBLIC_ZERO_PENDING_RETURN_PREMATURE_S3_RETIRE")
 def test_zero_public_still_native_com_release_callback(self):
  x=self.stage(lambda r:r["reset"].update(host_public_resources=0,
       host_pending_native_com_callbacks=1,s3_owner_retired=True))
  self.assertTrue(x["public_zero_pending_return_contradiction"])
 def test_missing_native_callback_number_is_not_zero(self):
  x=self.stage(lambda r:r["reset"].update(host_public_resources=0,
       host_pending_native_com_callbacks=None,s3_owner_retired=True))
  self.assertFalse(x["public_zero_pending_return_contradiction"])
  self.assertFalse(x["reset_in_game_independently_proven"])
 def test_s1_owner_only_not_screen_motion(self):
  x=self.stage(lambda r:r["display"].update(s1_present_owner_authenticated=True,
       physical_digest_changes=0))
  self.assertEqual(x["stage"],"PRESENT_OR_ACK_NOT_VISUAL_CONTINUITY")
  self.assertTrue(x["s1_present_owner_authenticated"])
 def test_invalid_pending_negative(self):
  d=fixture();d["runs"][0]["reset"]["host_pending_native_com_callbacks"]=-1
  with self.assertRaises(m.Invalid):m.audit(d)
if __name__=="__main__":unittest.main()

# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,pathlib,unittest
path=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_visual_continuity_gate.py"
spec=importlib.util.spec_from_file_location("freeze_gate",path)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def h(v):return hashlib.sha256(v.encode()).hexdigest()
def sample():
 d=m.template()
 for e in d["runs"]:
  e["configuration"]["effective_session_enabled"]= e["mode"]!="off"
  e["proof"].update(client_present_enter=600,client_present_return=600,
     host_present_enter=600,host_present_return=600,first_v2_blocks=0,
     typed_draw_blocks=0,original_native_draws=600,capture_missing_samples=0,
     display_frames=[dict(frame_id=i+1,timestamp_ms=t,visual_digest=h(str(i)))
        for i,t in enumerate((0,200,400,600))])
  e["observation"].update(user_saw_picture_move=True,
     user_audio_interactive=True,present_capture_attributed=True,
     original_game_run_authenticated=True,active_motion_interval_ms=[100,500])
 return d
class FreezeAudit(unittest.TestCase):
 def bad(self,fn):
  d=sample();fn(d)
  with self.assertRaises(m.Rejected):m.run(d)
 def test_motion_claim_never_promotes_game(self):
  x=m.run(sample())
  self.assertEqual(x["runs"][1]["classification"],"DISPLAY_CONTINUITY_EVIDENCED")
  self.assertFalse(x["runs"][1]["playable_proven"])
  self.assertFalse(x["performance_ranking_allowed"])
 def test_frozen_audio_remains_freeze_even_with_present_return(self):
  d=sample();d["runs"][1]["observation"]["user_saw_picture_move"]=False
  self.assertEqual(m.run(d)["runs"][1]["classification"],"DISPLAY_FROZEN_REPORTED")
 def test_mode0_typed_draw_forbidden(self):
  self.bad(lambda d:d["runs"][1]["proof"].update(typed_draw_blocks=1))
 def test_mode0_first_v2_forbidden(self):
  self.bad(lambda d:d["runs"][1]["proof"].update(first_v2_blocks=1,typed_draw_blocks=1))
 def test_original_off_must_not_hit_v2(self):
  self.bad(lambda d:d["runs"][0]["proof"].update(typed_draw_blocks=1))
 def test_host_return_must_not_exceed_enter(self):
  self.bad(lambda d:d["runs"][1]["proof"].update(host_present_return=601))
 def test_no_sample_cannot_claim_continuity(self):
  d=sample();d["runs"][1]["proof"]["capture_missing_samples"]=3
  self.assertEqual(m.run(d)["runs"][1]["classification"],"USER_MOTION_ONLY_CAPTURE_UNKNOWN")
 def test_audio_does_not_prove_present(self):
  d=sample();d["runs"][1]["proof"].update(client_present_enter=None,client_present_return=None,
      host_present_enter=None,host_present_return=None)
  d["runs"][1]["observation"]["user_saw_picture_move"]=None
  self.assertEqual(m.run(d)["runs"][1]["classification"],"CLIENT_PRESENT_UNKNOWN")
 def test_client_present_wait_class(self):
  d=sample();d["runs"][1]["observation"]["user_saw_picture_move"]=None
  d["runs"][1]["proof"].update(client_present_return=0)
  self.assertEqual(m.run(d)["runs"][1]["classification"],"CLIENT_PRESENT_WAIT_POSSIBLE")
 def test_host_present_wait_class(self):
  d=sample();d["runs"][1]["observation"]["user_saw_picture_move"]=None
  d["runs"][1]["proof"].update(host_present_return=0)
  self.assertEqual(m.run(d)["runs"][1]["classification"],"HOST_PRESENT_WAIT_POSSIBLE")
 def test_digest_constant_never_continuity(self):
  d=sample()
  for f in d["runs"][1]["proof"]["display_frames"]:f["visual_digest"]=h("still")
  self.assertEqual(m.run(d)["runs"][1]["classification"],"USER_MOTION_ONLY_CAPTURE_UNKNOWN")
 def test_fake_out_of_order_display(self):
  self.bad(lambda d:d["runs"][1]["proof"]["display_frames"][2].update(timestamp_ms=0))
 def test_mode1_requires_mode0_control(self):
  d=sample();d["runs"]=[copy.deepcopy(d["runs"][1])]
  d["runs"][0]["mode"]="mode1";d["runs"][0]["configuration"]["effective_draw_mode"]=1
  with self.assertRaises(m.Rejected):m.run(d)
 def test_mode1_more_than_one_typed_draw_forbidden(self):
  d=sample();e=copy.deepcopy(d["runs"][1]);e["mode"]="mode1";e["run_id"]="M1"
  e["configuration"]["effective_draw_mode"]=1;e["proof"]["typed_draw_blocks"]=2
  d["runs"].append(e)
  with self.assertRaises(m.Rejected):m.run(d)
 def test_mode1_one_attempt_review_only(self):
  d=sample();e=copy.deepcopy(d["runs"][1]);e["mode"]="mode1";e["run_id"]="M1"
  e["configuration"]["effective_draw_mode"]=1;e["proof"].update(typed_draw_blocks=1,first_v2_blocks=1)
  d["runs"].append(e)
  x=m.run(d)
  self.assertFalse(x["mode2_allowed"])
  self.assertEqual(x["runs"][2]["typed_draw_blocks"],1)
if __name__=="__main__":unittest.main()

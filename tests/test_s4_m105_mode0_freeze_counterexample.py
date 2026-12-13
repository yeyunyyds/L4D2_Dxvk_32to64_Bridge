# SPDX-License-Identifier: MIT
import copy,importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_mode0_freeze_counterexample.py"
spec=importlib.util.spec_from_file_location("mode0negative",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def fixture():
    es=[]
    def ev(t,kind,**kw):es.append({"elapsed_ms":t,"kind":kind,**kw})
    ev(0,"client_draw_route",route=0,mode=0)
    ev(12,"client_swap_present_enter",sample_count=1)
    ev(13,"client_swap_present_return",sample_count=1)
    ev(16,"host_swap_present_enter",sample_count=1)
    ev(50,"host_swap_present_return",sample_count=1)
    ev(9752,"client_swap_present_enter",sample_count=2)
    ev(9753,"client_swap_present_return",sample_count=2)
    ev(9754,"host_swap_present_enter",sample_count=2)
    ev(9758,"host_swap_present_return",sample_count=2)
    ev(9972,"client_reset_blocked",method="Reset",draw_mode=0)
    ev(9999,"host_swap_present_enter",sample_count=3)
    ev(10001,"host_swap_present_return",sample_count=3)
    ev(10100,"host_swap_present_enter",sample_count=16)
    ev(10102,"host_swap_present_return",sample_count=16)
    ev(14000,"host_swap_present_enter",sample_count=600)
    ev(14005,"host_swap_present_return",sample_count=600)
    return {"schema":m.SCHEMA,"session_id":"known-2026-12-12-main-menu-mode0",
      "effective_game_session":True,"effective_draw_mode":0,
      "user_observed_frozen":True,"audio_input_responsive":True,"events":es}
class Frozen(unittest.TestCase):
 def bad(self,op):
    d=fixture();op(d)
    with self.assertRaises(m.Invalid):m.audit(d)
 def test_known_real_observation_pattern(self):
    x=m.audit(fixture())
    self.assertEqual(x["first_two_client_swap_present_gap_ms"],9740)
    self.assertTrue(x["client_reset_blocked_observed"])
    self.assertEqual(x["host_swap_present_return_after_reset_samples"],3)
    self.assertEqual(x["client_swap_present_enter_after_reset_samples"],0)
    self.assertFalse(x["host_present_return_implies_moving_pixels"])
    self.assertFalse(x["fps_p99_eligible"])
 def test_unknown_after_reset_is_not_no_frames(self):
    self.assertTrue(m.audit(fixture())["client_present_trace_missing_after_fault_is_not_no_frames"])
 def test_reset_not_required_for_pre_reset_freeze(self):
    d=fixture();d["events"]=[x for x in d["events"] if x["kind"]!="client_reset_blocked"]
    self.assertFalse(m.audit(d)["client_reset_blocked_observed"])
 def test_not_allowed_mode1(self):
    self.bad(lambda d:d.update(effective_draw_mode=1))
 def test_must_be_reported_frozen(self):
    self.bad(lambda d:d.update(user_observed_frozen=False))
 def test_mode0_nonlegacy_draw_rejected(self):
    self.bad(lambda d:d["events"][0].update(route=1))
 def test_v2_forbidden(self):
    self.bad(lambda d:d["events"][0].update(kind="host_v2_block"))
 def test_cross_path_return_cannot_pair(self):
    self.bad(lambda d:d["events"].append({"elapsed_ms":16000,"kind":"host_device_present_return","sample_count":1}))
 def test_return_count_cannot_exceed_enter(self):
    self.bad(lambda d:d["events"][5].update(sample_count=10))
 def test_out_of_order_time(self):
    self.bad(lambda d:d["events"][6].update(elapsed_ms=3))
 def test_duplicate_host_present(self):
    self.bad(lambda d:d["events"][15].update(sample_count=3))
 def test_no_sample_infers_no_motion(self):
    d=fixture();d["events"]=[e for e in d["events"] if "present" not in e["kind"]]
    x=m.audit(d)
    self.assertIsNone(x["first_two_client_swap_present_gap_ms"])
    self.assertFalse(x["real_display_motion_verified"])
if __name__=="__main__":unittest.main()

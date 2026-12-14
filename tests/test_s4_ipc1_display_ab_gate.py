# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_display_ab_gate.py"
spec=importlib.util.spec_from_file_location("s4ab",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def sample(arm,scene="horde_lights_on"):
 h=lambda x:hashlib.sha256(x.encode()).hexdigest()
 return {"run_id":arm+str(len(arm)),"arm":arm,"scene":scene,
 "dxvk_version":"2.6.1","dxvk_git_commit":"9aa74f8dfad2188efbd0f717c64d9f8fa909787e",
 "dxvk_binary_sha256":h("dxvk261"),"game_quality_profile":"identical-high",
 "mods_fingerprint":h("mods"),"game_map":"c1m1","game_version":"v138",
 "client_build_sha256":h("client-"+arm),"host_build_sha256":h("host-"+arm),
 "host_process_bitness":64,"client_process_bitness":32,
 "native_fastpath_enabled":False,
 "observed_execution_paths":{"legacy_command":80,"public_v2":0,"internal_direct":0,"native_shortcut":0},
 "display_continuity_verified":True,"native_command_correctness_verified":True,
 "source_provenance_verified":True,"game_stable":True,"frame_capture_clock":"presentmon-visible",
 "display_frame_ms":[20.,21.,22.,55.,19.,18.,20.,21.,20.,21.]*300,
 "client_cpu_percent":42.0,"host_cpu_percent":37.0,"ipc_wait_mean_ms":1.5}
def fixture():
 runs=[sample(x) for x in ("A_v138","B_ipc1","B_ipc1","A_v138")]
 for i,x in enumerate(runs):x["run_id"]=str(i)
 return {"schema":m.SCHEMA,"runs":runs}
class Gate(unittest.TestCase):
 def test_abba_eligible_not_proven(self):
  d=m.audit(fixture());s=d["scenes"]["horde_lights_on"]
  self.assertTrue(s["comparison_eligible"])
  self.assertFalse(d["performance_claim_authorized"])
  self.assertAlmostEqual(s["paired_fps_delta_pct"],0)
 def test_p99_and_longframe_uses_display_times(self):
  d=m.audit(fixture());v=d["runs"][0]
  self.assertEqual(v["display_frame_p99_ms"],55)
  self.assertGreater(v["over_50ms_per_min"],0)
 def test_native_shortcut_confounded(self):
  x=fixture();x["runs"][0]["native_fastpath_enabled"]=True
  z=m.audit(x)["scenes"]["horde_lights_on"]
  self.assertEqual(z["reason"],"NATIVE_FASTPATH_CONFOUND")
 def test_wrong_mods(self):
  x=fixture();x["runs"][2]["mods_fingerprint"]="a"*64
  self.assertEqual(m.audit(x)["scenes"]["horde_lights_on"]["reason"],"SCENE_MODS_DXVK_OR_CAPTURE_MISMATCH")
 def test_wrong_dxvk(self):
  x=fixture();x["runs"][0]["dxvk_git_commit"]="different"
  self.assertFalse(m.audit(x)["scenes"]["horde_lights_on"]["comparison_eligible"])
 def test_freeze_excluded(self):
  x=fixture();x["runs"][2]["display_continuity_verified"]=False
  self.assertEqual(m.audit(x)["scenes"]["horde_lights_on"]["reason"],"FROZEN_UNSTABLE_OR_COMMAND_MISMATCH")
 def test_command_lost_excluded(self):
  x=fixture();x["runs"][2]["native_command_correctness_verified"]=False
  self.assertFalse(m.audit(x)["scenes"]["horde_lights_on"]["comparison_eligible"])
 def test_wrong_pair_order(self):
  x=fixture();x["runs"][1]["arm"]="A_v138"
  self.assertFalse(m.audit(x)["scenes"]["horde_lights_on"]["comparison_eligible"])
 def test_missing_run(self):
  x=fixture();x["runs"]=x["runs"][:3]
  self.assertFalse(m.audit(x)["scenes"]["horde_lights_on"]["comparison_eligible"])
 def test_negative_display_frame_refused(self):
  x=fixture();x["runs"][0]["display_frame_ms"][0]=-1
  with self.assertRaises(ValueError):m.audit(x)
 def test_nonnumeric_display_refused(self):
  x=fixture();x["runs"][0]["display_frame_ms"][0]="16"
  with self.assertRaises(ValueError):m.audit(x)
 def test_counterfeit_fps_ignored(self):
  x=fixture();x["runs"][0]["fake_fps"]=999999
  self.assertLess(m.audit(x)["runs"][0]["mean_display_fps"],100)
 def test_two_scenes_only_light_scene_reported(self):
  x=fixture()
  self.assertEqual(m.audit(x)["scenes"]["empty"]["reason"],"MISSING_ALTERNATED_SAME_CONDITION_PAIR")
 def test_native_off_same_on_all_not_a_win(self):
  x=fixture();self.assertFalse(m.audit(x)["high_pressure_fps_improvement_proven"])
 def test_cpu_range_refuses(self):
  x=fixture();x["runs"][0]["host_cpu_percent"]=100.1
  with self.assertRaises(ValueError):m.audit(x)
 def test_actual_display_source_must_be_present(self):
  x=fixture();del x["runs"][0]["frame_capture_clock"]
  with self.assertRaises(ValueError):m.audit(x)
class StrictAB(unittest.TestCase):
 def test_short_microtest_no_performance_comparison(self):
  d=fixture()
  for r in d["runs"]:r["display_frame_ms"]=[20.,20.,55.]
  self.assertEqual(m.audit(d)["scenes"]["horde_lights_on"]["reason"],
                   "INSUFFICIENT_DISPLAY_CAPTURE_DURATION")
 def test_a_repeat_binary_hash_drift_rejected(self):
  d=fixture();d["runs"][3]["client_build_sha256"]="e"*64
  self.assertEqual(m.audit(d)["scenes"]["horde_lights_on"]["reason"],
                   "SAME_ARM_BUILD_HASH_DRIFT")
 def test_b_repeat_host_binary_hash_drift_rejected(self):
  d=fixture();d["runs"][2]["host_build_sha256"]="d"*64
  self.assertEqual(m.audit(d)["scenes"]["horde_lights_on"]["reason"],
                   "SAME_ARM_BUILD_HASH_DRIFT")
 def test_wrong_dxvk_minor_fails(self):
  d=fixture();d["runs"][0]["dxvk_version"]="2.6.0"
  with self.assertRaises(ValueError):m.audit(d)
 def test_valid_one_minute_abba(self):
  d=fixture()
  self.assertTrue(m.audit(d)["scenes"]["horde_lights_on"]["comparison_eligible"])
class PathHitAudit(unittest.TestCase):
 def test_no_path_counter_never_eligible(self):
  d=fixture();del d["runs"][0]["observed_execution_paths"]
  with self.assertRaises(ValueError):m.audit(d)
 def test_zero_path_hints_refused(self):
  d=fixture();d["runs"][0]["observed_execution_paths"]["legacy_command"]=0
  with self.assertRaises(ValueError):m.audit(d)
 def test_native_shortcut_disabled_but_used_refused(self):
  d=fixture();d["runs"][0]["observed_execution_paths"]["native_shortcut"]=1
  with self.assertRaises(ValueError):m.audit(d)
 def test_legacy_only_not_internal_architecture(self):
  d=fixture();v=m.audit(d)
  self.assertTrue(v["scenes"]["horde_lights_on"]["candidate_legacy_renderer_only"])
  self.assertFalse(v["scenes"]["horde_lights_on"]["candidate_internal_direct_observed"])
 def test_new_internal_hit_distinguished_without_claiming_game(self):
  d=fixture()
  for i in (1,2):
   d["runs"][i]["observed_execution_paths"]["internal_direct"]=8
   d["runs"][i]["observed_execution_paths"]["legacy_command"]=72
  v=m.audit(d)
  self.assertTrue(v["scenes"]["horde_lights_on"]["candidate_internal_direct_observed"])
  self.assertFalse(v["performance_claim_authorized"])
 def test_public_v2_not_internal_direct(self):
  d=fixture()
  for i in (1,2):
   d["runs"][i]["observed_execution_paths"]["public_v2"]=12
  v=m.audit(d)
  self.assertFalse(v["scenes"]["horde_lights_on"]["candidate_internal_direct_observed"])
  self.assertFalse(v["scenes"]["horde_lights_on"]["candidate_legacy_renderer_only"])
if __name__=="__main__":unittest.main()

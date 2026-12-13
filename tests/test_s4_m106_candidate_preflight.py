# SPDX-License-Identifier: MIT
import copy,hashlib,importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m106_candidate_preflight.py"
spec=importlib.util.spec_from_file_location("s4m106",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def doc():
    d=m.template()
    for x in d["sessions"]:
        x["run_id"]="test-"+x["mode"]
        x["configuration"]["default_off"]=True
        x["configuration"]["requested_enabled"]=False
        x["route"]["original_fast_calls"]=0
        x["route"]["v2_consumed_blocks"]=0
    return d
def active():
    d=doc()
    s=d["sessions"][-1]
    s["configuration"].update(default_off=False,requested_enabled=True,
        capability_negotiated=True,session_ack=True,
        original_fifo_barrier=True,device_epoch_bound=True)
    s["route"].update(original_fast_calls=6,original_legacy_calls=2,
        v2_consumed_blocks=1,uid_verified_records=6,
        original_published_blocks=1,original_ack_blocks=1,
        replay_after_unknown=False)
    return d
class Preflight(unittest.TestCase):
    def test_template_unknown_no_invented_fps(self):
        d=doc();result=m.audit(d)
        self.assertEqual(result["modes_missing"],[])
        self.assertFalse(result["m106_approved"])
        self.assertEqual(result["sessions"][2]["state"],"DEFAULT_OFF")
        self.assertIsNone(result["sessions"][2]["scene_metrics"]["crowd-on"]["P99_ms"])
    def test_negotiation_failure_is_not_zero_hit(self):
        d=doc();s=d["sessions"][2];s["configuration"].update(default_off=False,
              requested_enabled=True,capability_negotiated=False)
        self.assertEqual(m.audit(d)["sessions"][2]["state"],"NEGOTIATION_FAILED")
    def test_enabled_zero_hit(self):
        d=active();s=d["sessions"][2];s["route"]["original_fast_calls"]=0
        s["route"]["v2_consumed_blocks"]=0
        self.assertEqual(m.audit(d)["sessions"][2]["state"],"ENABLED_ZERO_HIT")
    def test_v2_hit_claim_is_not_game_proof(self):
        x=m.audit(active())["sessions"][2]
        self.assertEqual(x["state"],"V2_HIT_CLAIM")
        self.assertFalse(x["game_v2_runtime_proven"])
    def test_missing_original_ack_fails(self):
        d=active();d["sessions"][2]["route"]["original_ack_blocks"]=0
        with self.assertRaises(m.Invalid):m.audit(d)
    def test_publish_unknown_replay_fails(self):
        d=active();d["sessions"][2]["route"]["replay_after_unknown"]=True
        with self.assertRaises(m.Invalid):m.audit(d)
    def test_disabled_must_not_hit(self):
        d=doc();d["sessions"][2]["route"]["original_fast_calls"]=1
        with self.assertRaises(m.Invalid):m.audit(d)
    def test_baseline_cannot_claim_v2(self):
        d=doc();d["sessions"][0]["route"]["v2_consumed_blocks"]=1
        with self.assertRaises(m.Invalid):m.audit(d)
    def test_source_with_no_etw_unknown_p99(self):
        d=active();s=d["sessions"][2]
        s["capture"].update(present_source="unverified",pid_swapchain_bound=True,
            etw_lost_events=0,etw_total_events=3,
            frames=[{"scene":"crowd-on","displayed_ms":60}])
        x=m.audit(d)["sessions"][2]
        self.assertIsNone(x["scene_metrics"]["crowd-on"]["P99_ms"])
    def test_valid_capture_computes_displayed_p99_and_long_frame_rate(self):
        d=active();s=d["sessions"][2]
        s["process"].update(client_pid=123,host_pid=456,loaded_module_verified=True,
            client_sha256=h("client"),host_sha256=h("host"),dxvk261_sha256=h("dxvk"))
        s["capture"].update(present_source="PresentMon-displayed",pid_swapchain_bound=True,
           etw_lost_events=0,etw_total_events=100,
           frames=[{"scene":"crowd-on","displayed_ms":40},{"scene":"crowd-on","displayed_ms":60}])
        x=m.audit(d)["sessions"][2]
        self.assertTrue(x["actual_display_capture_preflight_pass"])
        self.assertEqual(x["scene_metrics"]["crowd-on"]["P99_ms"],60)
        self.assertEqual(x["scene_metrics"]["crowd-on"]["long_frames_gt_50ms_per_min"],600)
        self.assertFalse(x["game_v2_runtime_proven"])
    def test_etw_loss_downgrades(self):
        d=active();s=d["sessions"][2]
        s["process"].update(client_pid=123,host_pid=456,loaded_module_verified=True,
            client_sha256=h("client"),host_sha256=h("host"),dxvk261_sha256=h("dxvk"))
        s["capture"].update(present_source="PresentMon-displayed",pid_swapchain_bound=True,
           etw_lost_events=1,etw_total_events=100,
           frames=[{"scene":"crowd-on","displayed_ms":60}])
        self.assertIsNone(m.audit(d)["sessions"][2]["scene_metrics"]["crowd-on"]["P99_ms"])
    def test_duplicate_mode_fails(self):
        d=doc();d["sessions"].append(copy.deepcopy(d["sessions"][0]))
        with self.assertRaises(m.Invalid):m.audit(d)
    def test_negative_frame_fails(self):
        d=doc();d["sessions"][0]["capture"]["frames"]=[{"scene":"empty","displayed_ms":-5}]
        with self.assertRaises(m.Invalid):m.audit(d)
if __name__=="__main__":unittest.main()

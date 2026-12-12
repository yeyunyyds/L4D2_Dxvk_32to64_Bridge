import importlib.util, unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("m95",Path(__file__).parents[2]/"scripts"/"s3_m95_pair_gate.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def sample(i):
    a={"schema":"ldb.s3.m90.path-attribution.v1","route":{"direct":5},"problems":[],"session_id":f"s{i}","host_pid":100+i,"m74_hotpath_text_lines":0}
    b={"host_session_id":f"s{i}","host_pid":100+i,"build_id":"b","dxvk_sha256":"d"*64,"scene_fingerprint":"exact-workload","graphics_fingerprint":"g","device_behavior_flags":"SWVP+MT","observer_config":"off","frame_provenance":"presented-physical","presented_p99_ms":50-i,"long_frames_per_min":3-i,"sample_count":5000}
    return a,b
class Gate(unittest.TestCase):
    def setUp(self):self.a,self.ma=sample(1);self.b,self.mb=sample(2)
    def check(self):return m.gate(self.a,self.b,self.ma,self.mb)
    def test_valid_not_causal(self):
        v=self.check();self.assertTrue(v["eligible_for_same_load_comparison"]);self.assertFalse(v["causal_speedup_established"])
    def test_missing_flags(self):self.mb["device_behavior_flags"]=None;self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_workload_mismatch(self):self.mb["scene_fingerprint"]="other";self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_wrong_host(self):self.mb["host_pid"]=99;self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_missing_p99(self):self.mb["presented_p99_ms"]=None;self.assertIsNone(self.check()["p99_delta_ms_b_minus_a"])
    def test_old_logging(self):self.b["m74_hotpath_text_lines"]=1;self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_repeat_session(self):self.b["session_id"]=self.a["session_id"];self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_bad_count(self):self.mb["sample_count"]=True;self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_observer_mismatch(self):self.mb["observer_config"]="on";self.assertFalse(self.check()["eligible_for_same_load_comparison"])
    def test_not_presented(self):self.mb["frame_provenance"]="present-call";self.assertFalse(self.check()["eligible_for_same_load_comparison"])
if __name__=="__main__":unittest.main()

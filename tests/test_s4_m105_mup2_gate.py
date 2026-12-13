# SPDX-License-Identifier: MIT
import copy, hashlib, importlib.util, pathlib, unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_mup2_gate.py"
spec=importlib.util.spec_from_file_location("mup2_gate",p)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def h(x):return hashlib.sha256(x.encode()).hexdigest()
def sample(protocol):
    first=protocol=="MUP1"
    return dict(protocol=protocol,source_sha=h("build"),client_sha=h("client"),
      host_sha=h("host"),dxvk_sha=h("dxvk"),original_inputs_sha=h("input"),
      pixels_sha=h("pixels"),replies_sha=h("replies"),uid_order_sha=h("uids"),
      record_layout_sha=h("records"),origin="isolated_native_fixture",
      dxvk_entry="public-v2",registry="original",writer="original",
      original_queue_ordered=True,uid_source_authorized=True,
      pixels_replies_state_equal=True,epoch_stable=True,reply_barriers_ordered=True,
      draw_count=1,record_count=6,blocks=1,
      physical_bytes=392 if first else 624,granted_bytes=4096,
      record_counts=[6],block_body_bytes=[304],k_capacity=[6 if first else 64],
      original_queue_publications=1,ack_count=1,
      client_cpu_ns=120 if first else 90,host_cpu_ns=200,dxvk_cpu_ns=300,
      registry_cpu_ns=10,wait_ns=None,oldest_queue_ns=None,
      input_latency_ns=None,va_largest_free_bytes=None,cpu_disjoint=True)
def document():
    return dict(schema=mod.SCHEMA,m100_header_sha256=mod.WIRE,
      pairs=[dict(batch_bin=1,workload="static",pair_id="p1",
                  runs=[sample("MUP1"),sample("MUP2")])])
class Review(unittest.TestCase):
    def test_true_bytes_and_unknown_game_p99(self):
        row=mod.audit(document())["pairs"][0]
        self.assertEqual((row["physical_bytes_per_draw_mup1"],
                          row["physical_bytes_per_draw_mup2"],row["mup2_padding_bytes"]),(392,624,232))
        self.assertEqual(row["exclusive_cpu_saved_ns_per_1000_draw"],30000)
        self.assertFalse(row["game_speedup_proven"])
        self.assertIsNone(row["displayed_p99_ms"])
    def test_bad_bytes_rejected(self):
        d=document();d["pairs"][0]["runs"][1]["physical_bytes"]=392
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_bad_grant_rejected(self):
        d=document()
        for r in d["pairs"][0]["runs"]:r["granted_bytes"]=400
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_oversubscribed_k(self):
        d=document();d["pairs"][0]["runs"][1]["k_capacity"]=[4]
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_source_or_uid_mismatch(self):
        for key in ("source_sha","uid_order_sha","pixels_sha"):
            d=document();d["pairs"][0]["runs"][1][key]=h("changed")
            self.assertRaises(mod.Rejected,mod.audit,d)
    def test_wrong_ack_or_second_toggle(self):
        d=document();d["pairs"][0]["runs"][1]["ack_count"]=2
        self.assertRaises(mod.Rejected,mod.audit,d)
        d=document();d["pairs"][0]["runs"][1]["registry"]="checked"
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_cpu_overlap_fail_closed(self):
        d=document();d["pairs"][0]["runs"][1]["cpu_disjoint"]=False
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_unknown_cpu_is_null_not_zero(self):
        d=document()
        for r in d["pairs"][0]["runs"]:
            r["cpu_disjoint"]=None
            for key in ("client_cpu_ns","host_cpu_ns","dxvk_cpu_ns","registry_cpu_ns"):r[key]=None
        self.assertIsNone(mod.audit(d)["pairs"][0]["exclusive_cpu_saved_ns_per_1000_draw"])
    def test_mup1_dynamic_k_only(self):
        d=document();d["pairs"][0]["runs"][0]["k_capacity"]=[64]
        self.assertRaises(mod.Rejected,mod.audit,d)
    def test_fixture_never_authorizes_m106(self):
        result=mod.audit(document())
        self.assertIsNone(result["physical_display_p99_ms"])
        self.assertFalse(result["m106_approved"])
if __name__=="__main__":unittest.main()

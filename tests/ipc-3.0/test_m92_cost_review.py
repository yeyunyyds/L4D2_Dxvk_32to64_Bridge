#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M92 negative controls; all records FICTIONAL, not measured game data."""
import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from m92_review_v5_fastgate_cost import review_cost,Reject,WORKLOADS
def rows():
    out=[]
    for name in WORKLOADS:
        ids=2 if name.endswith("_sparse") else 24
        is_v5=name.startswith("v5_")
        for round in range(6):
            for index in range(2):
                optimized=bool(round%2) if index==0 else not bool(round%2)
                out.append({
                    "workload":name,"round":round,"order":index,
                    "variant":"M89_fastgate" if optimized else "M88_original",
                    "v5_hit":is_v5,"records":ids*2+int(is_v5),
                    "iterations":6000,
                    "elapsed_us":(120.0 if optimized else 130.0)+round,
                    "map_find_calls":ids*6000*(1 if is_v5 or optimized else 2),
                    "result_fingerprint":"7a34",
                    "total_host_cpu_us":None,"game_p99_ms":None})
    return out
def log(records):
    return "\n".join("M92_HOST_PREFLIGHT "+json.dumps(x) for x in records)
class TestM92(unittest.TestCase):
    def test_same_source_control(self):
        r=review_cost(log(rows()))
        self.assertEqual(len(r["workloads"]),4)
        self.assertFalse(r["performance_promotion_allowed"])
        self.assertIsNone(r["whole_host_cpu_us"])
    def test_missing_real_pair(self):
        with self.assertRaisesRegex(Reject,"48 records"):
            review_cost(log(rows()[:-1]))
    def test_wrong_map_lookup_count(self):
        x=rows();x[2]["map_find_calls"]+=1
        with self.assertRaisesRegex(Reject,"cost/lookup"):
            review_cost(log(x))
    def test_bad_ab_ba_order(self):
        x=rows();x[2]["order"]=1
        with self.assertRaises(Reject):review_cost(log(x))
    def test_render_result_drift(self):
        x=rows();x[1]["result_fingerprint"]="wrong"
        with self.assertRaisesRegex(Reject,"snapshot result"):
            review_cost(log(x))
    def test_missing_v5_match(self):
        x=rows();x[-1]["v5_hit"]=False
        with self.assertRaisesRegex(Reject,"snapshot result"):
            review_cost(log(x))
    def test_fake_game_p99(self):
        x=rows();x[0]["game_p99_ms"]=20.5
        with self.assertRaisesRegex(Reject,"fabricated"):
            review_cost(log(x))
    def test_fake_whole_host_cpu(self):
        x=rows();x[0]["total_host_cpu_us"]=1.0
        with self.assertRaisesRegex(Reject,"fabricated"):
            review_cost(log(x))
if __name__=="__main__":unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic parser-only tests: not evidence of DXVK or L4D2 performance."""
from pathlib import Path
import statistics
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from s1_review_local_dxvk_cost import audit, MODES

def fixture(drop=None,modify=None):
    records={}
    parts=[]
    for pair in range(6):
        for mode in (MODES if pair%2==0 else tuple(reversed(MODES))):
            factor={"scalar14":1.0,"native14":.8,"native112":.6}[mode]
            submit=round((900+pair*15)*factor,2)
            complete=round((1800+pair*21)*factor,2)
            records[(pair,mode)]={"submit_us":submit,"complete_us":complete}
            if drop!=(pair,mode):
                line=(f"S1_LOCAL_DXVK_COST_SAMPLE mode={mode}"
                      f" pair={pair} draws=128 submit_us={submit:.2f}"
                      f" complete_us={complete:.2f}"
                      " scope=x64_local_only\n")
                parts.append(modify(line) if modify else line)
    sub=[statistics.median(records[(p,m)]["submit_us"] for p in range(6))
         for m in MODES]
    total=[statistics.median(records[(p,m)]["complete_us"] for p in range(6))
         for m in MODES]
    parts.append("S1_LOCAL_DXVK_COST_MEDIANS samples=6 draws_per_sample=128 "
       +f"scalar_submit_us={sub[0]:.2f} native14_submit_us={sub[1]:.2f}"
       +f" native112_submit_us={sub[2]:.2f}"
       +f" scalar_complete_us={total[0]:.2f}"
       +f" native14_complete_us={total[1]:.2f}"
       +f" native112_complete_us={total[2]:.2f}"
       +" scope=x64_only_no_game_fps_no_ipc\n")
    return "".join(parts)

class ReviewTests(unittest.TestCase):
    def test_churn_workload_is_explicit_and_isolated(self):
        churn=fixture().replace("scope=x64_local_only\\n",
            "scope=x64_local_only workload=churn\\n").replace(
            "scope=x64_only_no_game_fps_no_ipc\\n",
            "scope=x64_only_no_game_fps_no_ipc workload=churn\\n")
        report=audit(churn,workload="churn")
        self.assertEqual(report["workload_kind"],"churn")
        self.assertTrue(report["workload"]
                        ["every_other_draw_changes_texture_vs_ps"])
        self.assertEqual(len(report["samples"]),18)
        for text,kind in ((churn,"static"),(fixture(),"churn")):
            with self.subTest(kind=kind),self.assertRaisesRegex(
                    ValueError,"mislabeled static/churn"):
                audit(text,workload=kind)
        mixed=churn.replace("scope=x64_local_only workload=churn",
             "scope=x64_local_only",1)
        with self.assertRaisesRegex(ValueError,"mislabeled static/churn"):
            audit(mixed,workload="churn")

    def test_all_eighteen_real_shape_samples(self):
        report=audit(fixture())
        self.assertEqual(len(report["samples"]),18)
        self.assertEqual(report["local_directional_hints"]["native14"],
                         "local_signal_only")
        self.assertEqual(report["local_directional_hints"]["native112"],
                         "local_signal_only")
        self.assertIsNone(report["real_game_fps_reduction_percent"])
        self.assertIsNone(report["actual_host_plus_dxvk_cost_ns"])
        self.assertIsNone(report["presented_frame_p99_ms"])
        self.assertEqual(report["workload"]["grouped_direct_batch_records"],112)

    def test_duplicate_and_missing_samples_rejected(self):
        all_lines=fixture().splitlines()
        with self.assertRaisesRegex(ValueError,"duplicate sample"):
            audit("\n".join(all_lines[:1]+all_lines))
        with self.assertRaisesRegex(ValueError,"18 observations"):
            audit(fixture(drop=(4,"native14")))

    def test_unknown_mode_unbalanced_order_and_wrong_count_rejected(self):
        for old,new in (
            ("mode=native14","mode=something"),
            ("draws=128","draws=129"),
            ("pair=4","pair=9"),
        ):
            with self.subTest(old=old,new=new),self.assertRaises(ValueError):
                audit(fixture(modify=lambda line:line.replace(old,new)))

    def test_impossible_times_fail_closed(self):
        for value in ("0.00","-1.00","999999999.00","nan"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                audit(fixture(modify=lambda line:line.replace(
                    "submit_us=900.00",f"submit_us={value}")))

    def test_compiled_median_receipt_mismatch_rejected(self):
        data=fixture().replace("native14_submit_us=750.00",
                               "native14_submit_us=0.00")
        # Determine true center rather than guessing a fixture number.
        import re
        data=re.sub(r"native14_submit_us=[0-9.]+",
                    "native14_submit_us=0.00",data)
        with self.assertRaisesRegex(ValueError,"median mismatch"):
            audit(data)

    def test_even_if_data_show_gain_no_game_performance_claim(self):
        report=audit(fixture())
        self.assertTrue(report["paired_comparisons"]["native112"]
                         ["submit_us"]["median_reduction_percent"]>0)
        self.assertIsNone(report["real_game_fps_reduction_percent"])

if __name__=="__main__":
    unittest.main(verbosity=2)

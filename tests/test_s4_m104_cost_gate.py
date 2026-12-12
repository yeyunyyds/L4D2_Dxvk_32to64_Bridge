#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M104: source-pinned M100 genuine M contract, adversarial CPU gate tests."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/"scripts/s4_m104_cost_gate.py"
sp=importlib.util.spec_from_file_location("s4_m104_cost_gate",FILE)
m=importlib.util.module_from_spec(sp)
sp.loader.exec_module(m)
HASH="a"*64

def sample(kind,baseline,batch,work,pair_id,role,position,thread_cpu=None):
    variant=baseline if kind=="noise" or role=="baseline" else "M100-direct-span"
    draws=batch*2
    cpu=thread_cpu or {"client":1200,"host_exclusive":800,
                       "dxvk_exclusive":800,"lifecycle":200}
    return {
      "kind":kind,"baseline":baseline,"batch_draws":batch,
      "workload":work,"pair_id":pair_id,"role":role,"position":position,
      "variant":variant,"measurement_origin":"synthetic_fixture",
      "same_input_sha256":HASH,"frame_output_sha256":HASH,
      "flags":"experimental_default_off_or_controlled_on",
      "probe_source":"no_probes","draws":draws,
      "record_count":draws*6,"logically_executed_draws":draws,
      "decoder_side_effects_before_full_preflight":False,
      "UID_reply_and_state_equal":True,"resource_refs_balanced":True,
      "host_command_body_visits":0,"host_snapshot_rebuilds":0,
      "host_scalar_replays":0,"dxvk_decode_count":draws*6,
      "cpu_regions_exclusive":True,"thread_cpu_ns":cpu,
      "wall_ns":4500,"wait_ns":100,"queue_age_ns":100,
      "input_latency_ns":100,"x86_va_min_bytes":512*1024*1024,
    }

def input_rows(work="static",batch=1,baseline="C-v5",gain=400):
    allrows=[]
    for kind in ("noise","comparison"):
        count=3 if kind=="noise" else 6
        for i in range(count):
            roles=("baseline","candidate")
            if i%2:roles=roles[::-1]
            for pos,role in enumerate(roles,1):
                cpu={"client":1200,"host_exclusive":800,
                     "dxvk_exclusive":800,"lifecycle":200}
                if role=="candidate" and kind=="comparison":
                    cpu["host_exclusive"]=800-gain
                if role=="candidate" and kind=="noise":
                    cpu["host_exclusive"]=800+(i%2)*4
                allrows.append(sample(kind,baseline,batch,work,
                                      "pair"+str(i),role,pos,cpu))
    return {"schema":m.INPUT_SCHEMA,
            "contract_header_sha256":m.HEADER_SHA,
            "golden_sha256":m.GOLDEN_SHA,
            "official_dxvk261_upstream":m.UPSTREAM_SHA,
            "rows":allrows}

def real_distribution(bins=None):
    bins=bins or [(1,"static",20)]
    return {"schema":m.DIST_SCHEMA,
            "source_kind":"actual_original_game_bounded_observer",
            "source_game_M90_or_M105":"M105",
            "original_capture_sha256":HASH,
            "scenes":{
               scene:[{"draws_per_batch":batch,"workload":work,
                       "batches":count,"draws":batch*count}
                      for batch,work,count in bins]
               for scene in m.SCENES}}

class M104StrictSourceAndCost(unittest.TestCase):
    def test_source_identity_manifest_fixed(self):
        p=m.preregistration()
        self.assertEqual(m.HEADER_SHA,p["abi_header_sha256"])
        self.assertTrue(p["single_small_batch_loss_is_not_automatic_no_go"])
        self.assertTrue(p["large_batch_gain_alone_is_not_automatic_no_go"])
        self.assertFalse(p["M90_M99_and_stable_unchanged"] is False)
        self.assertEqual(10,len(p["strata"]))
        self.assertEqual(6,p["comparison_pairs_per_stratum"])
        self.assertEqual(3,p["calibration_pairs_per_stratum"])
        self.assertIsNone(p["already_observed_game_P99"])
        self.assertEqual(1,p["first_real_input"]["draws_per_batch"])

    def test_source_pinned_actual_M100_304B_golden_when_checkout_given(self):
        checkout=os.environ.get("S4_M100_PINNED_CHECKOUT")
        if not checkout:self.skipTest("only CI checkout has original authoritative M100")
        p=m.verify_m100(Path(checkout))
        self.assertEqual(304,p["m100_golden_bytes"])
        self.assertTrue(p["original_resource_bindings_and_float_state"])
        self.assertFalse(p["m100_real_game_integrated"])

    def test_source_m100_header_tamper_refused(self):
        checkout=os.environ.get("S4_M100_PINNED_CHECKOUT")
        if not checkout:self.skipTest("needs exact original M100")
        import shutil
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/m.M100_REL
            root.mkdir(parents=True)
            orig=Path(checkout)/m.M100_REL
            for name in ("m100_contract.h","m100_host_handoff.h",
                         "M100-ABI-CONTRACT.json","m100-golden.hex"):
                shutil.copy2(orig/name,root/name)
            with (root/"m100_contract.h").open("ab") as f:f.write(b"\n// MUTATED\n")
            with self.assertRaisesRegex(m.InvalidM104,"official source SHA"):
                m.verify_m100(t)

    def test_synthetic_cost_win_cannot_be_game_claim(self):
        result=m.evaluate(input_rows(),None)
        key="comparison:C-v5:1:static"
        self.assertGreater(result["batched_input_cases"][key]
                           ["median_exclusive_cpu_saved_ns_per_1000_draw"],0)
        self.assertTrue(result["batched_input_cases"][key]
                        ["above_AA_noise_with_stable_direction"])
        self.assertFalse(result["physically_displayed_P99_improvement_proven"])
        self.assertIsNone(result["same_game_original_display_P99"])
        self.assertIsNone(result["actual_presentmon_etw_loss"])
        self.assertIsNone(result["scenario_weighted_summary"]["C-v5"]
                          ["scene_weighted_pressure_cpu_saved_ns_per_1k_draw"])
        self.assertFalse(result["native_process_actual_original_log_cryptographically_verified"])

    def test_host_zero_body_and_single_dxvk_decode_required(self):
        for name,wrong in (("host_command_body_visits",1),
                           ("host_snapshot_rebuilds",1),
                           ("host_scalar_replays",1),
                           ("dxvk_decode_count",0)):
            with self.subTest(name=name):
                data=input_rows()
                next(r for r in data["rows"] if r["kind"]=="comparison"
                     and r["role"]=="candidate")[name]=wrong
                with self.assertRaisesRegex(m.InvalidM104,"structural gate"):
                    m.evaluate(data)

    def test_missing_client_cpu_not_misrepresented_as_0(self):
        data=input_rows()
        for row in data["rows"]:
            if row["kind"]=="comparison":row["thread_cpu_ns"]["client"]=None
        result=m.evaluate(data)
        r=result["batched_input_cases"]["comparison:C-v5:1:static"]
        self.assertFalse(r["all_exclusive_three_end_cpu_measured"])
        self.assertIsNone(r["median_exclusive_cpu_saved_ns_per_1000_draw"])
        self.assertFalse(r["above_AA_noise_with_stable_direction"])

    def test_nested_host_dxvk_cpu_rejected_as_comparable(self):
        data=input_rows()
        for row in data["rows"]:
            row["cpu_regions_exclusive"]=False
        r=m.evaluate(data)["batched_input_cases"]["comparison:C-v5:1:static"]
        self.assertFalse(r["all_exclusive_three_end_cpu_measured"])
        self.assertIsNone(r["median_exclusive_cpu_saved_ns_per_1000_draw"])

    def test_small_batch_regression_does_not_preempt_high_pressure(self):
        data=input_rows(batch=1,work="churn",gain=-300)
        second=input_rows(batch=16,work="churn",gain=500)
        for row in second["rows"]:row["pair_id"]="big_"+row["pair_id"]
        data["rows"]+=second["rows"]
        out=m.evaluate(data)
        a=out["batched_input_cases"]["comparison:C-v5:1:churn"]
        b=out["batched_input_cases"]["comparison:C-v5:16:churn"]
        self.assertLess(a["median_exclusive_cpu_saved_ns_per_1000_draw"],0)
        self.assertGreater(b["median_exclusive_cpu_saved_ns_per_1000_draw"],0)
        self.assertFalse(a["above_AA_noise_with_stable_direction"])
        self.assertTrue(b["above_AA_noise_with_stable_direction"])
        self.assertTrue(out["no_small_batch_automatic_rejection"])

    def test_real_histogram_missing_strata_does_not_fill_zero(self):
        data=input_rows()
        dist=real_distribution([(1,"static",5),(8,"churn",3)])
        result=m.evaluate(data,dist)
        on=result["scenario_weighted_summary"]["C-v5"]["on"]
        self.assertFalse(on["fully_covered_qualifying_actual_game_distribution"])
        self.assertIn("8:churn",on["missing_or_unqualified_actual_batch_strata"])
        self.assertIsNone(on["scene_weighted_exclusive_CPU_saved_ns_per_1k_draw"])

    def test_weighted_sample_dist_can_calculate_math_but_not_game_FPS(self):
        data=input_rows()
        dist=real_distribution()
        result=m.evaluate(data,dist)
        on=result["scenario_weighted_summary"]["C-v5"]["on"]
        self.assertTrue(on["fully_covered_qualifying_actual_game_distribution"])
        self.assertAlmostEqual(on["draw_share_of_qualifying_beneficial_strata"],1)
        self.assertIsNotNone(on["scene_weighted_exclusive_CPU_saved_ns_per_1k_draw"])
        self.assertFalse(result["physically_displayed_P99_improvement_proven"])
        self.assertFalse(result["native_process_actual_original_log_cryptographically_verified"])

    def test_phony_distribution_refused(self):
        data=real_distribution()
        data["source_kind"]="made_up"
        with self.assertRaisesRegex(m.InvalidM104,"source-less hypothetical"):
            m.evaluate(input_rows(),data)

    def test_histogram_mismatch_refused(self):
        data=real_distribution()
        data["scenes"]["on"][0]["draws"]=4
        with self.assertRaisesRegex(m.InvalidM104,"exact bin"):
            m.evaluate(input_rows(),data)

    def test_wrong_m100_header_refused(self):
        d=input_rows()
        d["contract_header_sha256"]="f"*64
        with self.assertRaisesRegex(m.InvalidM104,"same M100 source"):
            m.evaluate(d)

    def test_baseline_candidate_pair_mismatched_original_pixels_refused(self):
        data=input_rows()
        data["rows"][0]["frame_output_sha256"]="b"*64
        with self.assertRaisesRegex(m.InvalidM104,"same-input same-output"):
            m.evaluate(data)

    def test_pair_missing_a_run_refused(self):
        d=input_rows()
        d["rows"].pop()
        with self.assertRaisesRegex(m.InvalidM104,"exactly two"):
            m.evaluate(d)

    def test_no_5_to_1_ABBA_order_proxy(self):
        d=input_rows()
        for row in d["rows"]:
            if row["kind"]=="comparison":
                row["position"]=1 if row["role"]=="baseline" else 2
        r=m.evaluate(d)["batched_input_cases"]["comparison:C-v5:1:static"]
        self.assertFalse(r["balanced_pair_order_and_sample_count"])
        self.assertFalse(r["above_AA_noise_with_stable_direction"])

    def test_unobserved_cost_budget_is_unknown(self):
        costs={"schema":"ldb.s4.m104.legacy-exclusive-cost.v1",
               "source_kind":"measured_same_path",
               "original_observer_source_sha256":HASH,
               "host_legacy_scan_exclusive_ns":10,
               "host_snapshot_exclusive_ns":None,
               "host_duplicate_check_exclusive_ns":40,
               "whole_critical_wall_ns":1000}
        r=m.budget(costs)
        self.assertIsNone(r["max_host_wall_recoverable_percent"])
        self.assertFalse(r["verified_exclusive_observer_cost_available"])

    def test_real_exclusive_budget_is_upper_bound_not_game_claim(self):
        cost={"schema":"ldb.s4.m104.legacy-exclusive-cost.v1",
              "source_kind":"measured_same_path",
              "original_observer_source_sha256":HASH,
              "host_legacy_scan_exclusive_ns":20,
              "host_snapshot_exclusive_ns":30,
              "host_duplicate_check_exclusive_ns":10,
              "whole_critical_wall_ns":1000}
        r=m.budget(cost)
        self.assertEqual(r["gross_CPU_saved_upper_bound_ns"],60)
        self.assertAlmostEqual(r["max_host_wall_recoverable_percent"],6)
        self.assertTrue(r["not_a_prediction_of_FPS"])

    def test_overlapping_budget_refused(self):
        cost={"schema":"ldb.s4.m104.legacy-exclusive-cost.v1",
              "source_kind":"measured_same_path",
              "original_observer_source_sha256":HASH,
              "host_legacy_scan_exclusive_ns":1000,
              "host_snapshot_exclusive_ns":30,
              "host_duplicate_check_exclusive_ns":10,
              "whole_critical_wall_ns":1000}
        with self.assertRaisesRegex(m.InvalidM104,"must not exceed"):
            m.budget(cost)

    def test_M100_component_accounting_is_a_subset_of_actual_thread_cpu(self):
        data=input_rows()
        for row in data["rows"]:
            row["client_fnv_ns"]=80
            row["host_header_check_ns"]=30
            row["dxvk_fnv_ns"]=90
            row["dxvk_temp_descriptor_ns"]=10
            row["dxvk_resource_resolve_ns"]=40
            row["dxvk_execute_ns"]=200
            row["resource_register_destroy_ns"]=80
            row["client_fnv_bytes"]=224
            row["dxvk_fnv_bytes"]=224
            row["host_header_bytes"]=80*(row["draws"]//row["batch_draws"])
            row["temp_descriptor_peak_bytes"]=96
            row["resource_resolve_calls"]=3
            row["host_block_submit_count"]=2
            row["copied_payload_bytes"]=0
            row["component_regions_disjoint"]=True
        o=m.evaluate(data)["batched_input_cases"]["comparison:C-v5:1:static"]
        self.assertEqual(0,o["component_median_exclusive_cpu_saved_ns_per_1000_draw"]["client_fnv_ns"])
        self.assertEqual(400*500,o["median_exclusive_cpu_saved_ns_per_1000_draw"])
        self.assertTrue(o["component_durations_not_double_counted_in_thread_CPU"])
        self.assertTrue(o["component_original_access_copy_counts_reported_not_imputed"]["dxvk_fnv_bytes"])

    def test_M100_missing_component_cost_stays_null_not_zero(self):
        o=m.evaluate(input_rows())["batched_input_cases"]["comparison:C-v5:1:static"]
        self.assertIsNone(o["component_median_exclusive_cpu_saved_ns_per_1000_draw"]["dxvk_fnv_ns"])
        self.assertFalse(o["component_original_access_copy_counts_reported_not_imputed"]["resource_resolve_calls"])

    def test_M100_host_header_and_block_submit_accounting_fail_closed(self):
        for field,value in (("host_header_bytes",0),("host_block_submit_count",0)):
            data=input_rows()
            for row in data["rows"]:
                if row["kind"]=="comparison" and row["role"]=="candidate":
                    row[field]=value
            with self.subTest(field=field),self.assertRaisesRegex(m.InvalidM104,"M100 Host"):
                m.evaluate(data)

    def test_nested_component_cpu_and_negative_access_refused(self):
        for field,value in (("client_fnv_ns",-2),("dxvk_fnv_bytes",-3),
                            ("dxvk_temp_descriptor_ns",-1)):
            data=input_rows()
            data["rows"][0][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(m.InvalidM104,"component CPU"):
                m.evaluate(data)
        data=input_rows()
        data["rows"][0]["component_regions_disjoint"]=False
        data["rows"][0]["dxvk_fnv_ns"]=20
        with self.assertRaisesRegex(m.InvalidM104,"nested component"):
            m.evaluate(data)

    def test_cli_preregister_and_m100_actual_source_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"plan.json"
            p=subprocess.run([sys.executable,str(FILE),"preregister",
                              "--out",str(output)],
                             capture_output=True,text=True)
            self.assertEqual(0,p.returncode,p.stderr)
            self.assertEqual("ldb.s4.m104.pre-registered-study.v1",
                             json.loads(output.read_text())["schema"])
            p=subprocess.run([sys.executable,str(FILE),"preregister",
                              "--out",str(output)],
                             capture_output=True,text=True)
            self.assertEqual(2,p.returncode)
            self.assertIn("overwrite",p.stderr)
            source=os.environ.get("S4_M100_PINNED_CHECKOUT")
            if source:
                p=subprocess.run([sys.executable,str(FILE),"verify-source",
                   "--m100-checkout",str(source),"--out",str(Path(tmp)/"verify.json")],
                   capture_output=True,text=True)
                self.assertEqual(0,p.returncode,p.stderr)
                self.assertTrue(json.loads((Path(tmp)/"verify.json").read_text())
                                ["verified_against_actual_original_M100_pinned_files"])

if __name__=="__main__":unittest.main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M104 phase2 public/internal DXVK and S2/S3 one-switch reviewer adversarial tests."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/s4_m104_variant_pairs.py"
sp=importlib.util.spec_from_file_location("s4_m104_variant_pairs",SCRIPT)
m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
HASH="b"*64
INPUT="a"*64
PIXELS="c"*64
REPLY="d"*64
SHA={"client":"a"*64,"host":"b"*64,"dxvk":"c"*64,"registry":"d"*64,
     "original_inputs":INPUT,"frame_pixels":PIXELS,"original_reply_state":REPLY,
     "m100_abi_sha256":m.WIRE,"golden_sha256":m.GOLDEN,"official_upstream":m.UPSTREAM}
def create_run(mode,position,draws=2):
    receiver="legacy" if mode in ("A","C-v5") else \
        ("m105-internal" if mode=="M105-internal" else "m105-public")
    components={a:None for a in m.COMPONENTS}
    counts={a:None for a in m.COUNTERS}
    if receiver!="legacy":
        counts.update({"original_uid_verified":draws*6,"host_body_opcode_visits":0,
           "host_snapshot_rebuilds":0,"host_scalar_replays":0,
           "dxvk_decode_count":draws*6,
           "public_d3d9_setdraw_calls":0 if receiver=="m105-internal" else draws*6,
           "true_dxvk_internal_setdraw_calls":draws*6 if receiver=="m105-internal" else 0,
           "resource_pins":3,"resource_releases":3,
           "delivered_blocks":2})
    return {"mode":mode,"position":position,
        "origin":"native_multi_process_fixture","identity":copy.deepcopy(SHA),
        "oracle_provenance":"fixture","receiver_path":receiver,
        "draws":draws,"record_count":draws*6,"original_uid_count":draws*6,
        "original_reply_count":0,"uid_reply_pixels_state_equal":True,
        "resource_lifetime_valid":True,"original_execution_order_equal":True,
        "probe_state":"off","cpu_disjoint":True,
        "actor_thread_cpu_ns":{"client":200,"host":300,"dxvk":600,"registry":100},
        "component_cpu_ns":components,"component_spans_disjoint":None,
        "observed_counts":counts,
        "toggles":{"writer_enabled":False,"registry_enabled":False,
                   "internal_receiver_enabled":mode=="M105-internal"},
        **{x:None for x in m.AUX}}

def paired(phase="public-vs-internal",count=6,draws=2):
    control=m.PHASES[phase]["control"]
    candidate=m.PHASES[phase]["candidate"]
    pairs=[]
    for i in range(count):
        modes=[control,candidate] if i%2==0 else [candidate,control]
        runs=[create_run(mode,p+1,draws) for p,mode in enumerate(modes)]
        for x in runs:
            x["toggles"]["writer_enabled"]=x["mode"]=="M105-writer-alt"
            x["toggles"]["registry_enabled"]=x["mode"]=="M105-registry-alt"
            if x["mode"]==candidate:x["actor_thread_cpu_ns"]["dxvk"]=500
        pairs.append({"phase":phase,"draws_per_batch":1,"workload":"static",
                      "pair_id":f"p{i}", "runs":runs})
    return {"schema":m.AUDIT_SCHEMA,"m100_header_sha256":m.WIRE,
            "m105_host_interface_sha256":m.M105_HOST_INTERFACE,
            "upstream_dxvk261":m.UPSTREAM,
            "pairs":pairs}
class M104Phase2(unittest.TestCase):
    def test_preregistration_already_frozen(self):
        p=m.protocol()
        self.assertEqual(5,len(p["phases"]))
        self.assertEqual("dxvk-entry",m.PHASES["public-vs-internal"]["isolated"])
        self.assertIn("s2-writer-only",m.PHASES)
        self.assertIn("s3-registry-only",m.PHASES)
        self.assertIsNone(p["actual_game_P99_ms"])
        self.assertFalse(p["original_m105_prepared_runtime_hook_present"])

    def test_good_isolated_synthetic_cpu_is_not_real_game_speedup(self):
        r=m.audit(paired())
        first=r["phase_results"]["public-vs-internal:1:static"]
        self.assertEqual(6,first["pair_count"])
        self.assertTrue(first["balanced_3x3_ABBA"])
        self.assertEqual(100*500,first["median_total_CPU_saved_ns_per_1000_Draw"])
        self.assertEqual(1.,first["positive_direction_fraction"])
        self.assertFalse(first["valid_for_actual_game_improvement_claim"])
        self.assertFalse(first["actual_original_game_source_declared"])
        self.assertIsNone(r["game_P99_ms"])
        self.assertEqual("NOT_YET_CONNECTED",r["existing_M105_original_game_runtime_evidence"])

    def test_version_wrong_refused(self):
        d=paired()
        d["m100_header_sha256"]="f"*64
        with self.assertRaisesRegex(m.InvalidVariant,"wrong source"):
            m.audit(d)

    def test_one_variable_exact_PE_identity_enforced(self):
        d=paired()
        d["pairs"][0]["runs"][1]["identity"]["dxvk"]="e"*64
        with self.assertRaisesRegex(m.InvalidVariant,"identical actual PE"):
            m.audit(d)

    def test_change_hidden_second_component_refused(self):
        d=paired()
        d["pairs"][0]["runs"][1]["toggles"]["writer_enabled"]=True
        with self.assertRaisesRegex(m.InvalidVariant,"exactly one planned"):
            m.audit(d)

    def test_faked_internal_route_with_public_draw_refused(self):
        d=paired()
        for x in d["pairs"][0]["runs"]:
            if x["mode"]=="M105-internal":
                x["observed_counts"]["public_d3d9_setdraw_calls"]=1
        with self.assertRaisesRegex(m.InvalidVariant,"still uses public"):
            m.audit(d)

    def test_faked_public_control_without_public_calls_refused(self):
        d=paired()
        for x in d["pairs"][0]["runs"]:
            if x["mode"]=="M105-public":
                x["observed_counts"]["public_d3d9_setdraw_calls"]=0
        with self.assertRaisesRegex(m.InvalidVariant,"public D3D9"):
            m.audit(d)

    def test_forged_UID_oracle_not_in_original_stream_refused(self):
        d=paired()
        d["pairs"][0]["runs"][0]["observed_counts"]["original_uid_verified"]=0
        with self.assertRaisesRegex(m.InvalidVariant,"all original recorded UID"):
            m.audit(d)

    def test_unchanged_UID_count_but_wrong_same_pixel_refused(self):
        d=paired()
        d["pairs"][0]["runs"][1]["identity"]["frame_pixels"]="f"*64
        with self.assertRaisesRegex(m.InvalidVariant,"output/UID"):
            m.audit(d)

    def test_candidate_host_scan_and_dxvk_double_decode_refused(self):
        for key,val,err in (("host_body_opcode_visits",1,"zero body"),
                            ("host_snapshot_rebuilds",1,"zero body"),
                            ("host_scalar_replays",1,"zero body"),
                            ("dxvk_decode_count",24,"one decode")):
            d=paired()
            d["pairs"][0]["runs"][0]["observed_counts"][key]=val
            with self.subTest(key=key),self.assertRaisesRegex(m.InvalidVariant,err):
                m.audit(d)

    def test_missing_thread_CPU_stays_unknown(self):
        d=paired()
        for x in d["pairs"]:
            for y in x["runs"]:
                y["actor_thread_cpu_ns"]["client"]=None
        r=m.audit(d)["phase_results"]["public-vs-internal:1:static"]
        self.assertFalse(r["all_disjoint_CPU_available"])
        self.assertIsNone(r["median_total_CPU_saved_ns_per_1000_Draw"])

    def test_double_counted_actor_CPU_refused_for_qualification(self):
        d=paired()
        for x in d["pairs"]:
            for y in x["runs"]:y["cpu_disjoint"]=False
        r=m.audit(d)["phase_results"]["public-vs-internal:1:static"]
        self.assertFalse(r["all_disjoint_CPU_available"])
        self.assertIsNone(r["median_total_CPU_saved_ns_per_1000_Draw"])

    def test_S2_only_and_S3_only_TOGGLE_isolation(self):
        for phase in ("s2-writer-only","s3-registry-only"):
            r=m.audit(paired(phase=phase))
            self.assertIn(f"{phase}:1:static",r["phase_results"])

    def test_wrong_nonisolated_controls_remain_descriptive(self):
        for phase in ("A-vs-v5","v5-vs-m105-public"):
            r=m.audit(paired(phase=phase))
            self.assertIn(f"{phase}:1:static",r["phase_results"])
            self.assertFalse(r["phase_results"][f"{phase}:1:static"]
                             ["valid_for_actual_game_improvement_claim"])

    def test_missing_lifetime_or_counters_fail_closed(self):
        d=paired()
        d["pairs"][0]["runs"][1]["observed_counts"]["resource_releases"]=2
        with self.assertRaisesRegex(m.InvalidVariant,"unbalanced"):
            m.audit(d)

    def test_missing_public_oracle_does_not_become_original_source(self):
        d=paired()
        for pair in d["pairs"]:
            for run in pair["runs"]:
                run["origin"]="actual_game"
                run["oracle_provenance"]="fixture"
        r=m.audit(d)["phase_results"]["public-vs-internal:1:static"]
        self.assertFalse(r["actual_original_game_source_declared"])
        self.assertTrue(r["original_raw_capture_and_source_not_independently_attested"])

    def test_wrong_pair_order_refused(self):
        d=paired()
        d["pairs"][0]["runs"][1]["position"]=1
        with self.assertRaisesRegex(m.InvalidVariant,"phase must compare"):
            m.audit(d)

    def test_unbalanced_small_sample_never_qualifies_as_ABBA(self):
        d=paired(count=2)
        r=m.audit(d)["phase_results"]["public-vs-internal:1:static"]
        self.assertFalse(r["balanced_3x3_ABBA"])

    def test_partial_component_cost_is_nullable_and_never_added_to_actor(self):
        d=paired()
        for p in d["pairs"]:
            for x in p["runs"]:
                x["component_spans_disjoint"]=True
                x["component_cpu_ns"]["dxvk_public_setdraw"]=100
        r=m.audit(d)["phase_results"]["public-vs-internal:1:static"]
        self.assertEqual(100*500,r["median_total_CPU_saved_ns_per_1000_Draw"])
        self.assertEqual(0,r["separate_per_component_costs"]["dxvk_public_setdraw"])
        self.assertIsNone(r["separate_per_component_costs"]["client_fnv"])

    def test_disallowed_nested_component_claim_failclosed(self):
        d=paired()
        d["pairs"][0]["runs"][0]["component_spans_disjoint"]=False
        d["pairs"][0]["runs"][0]["component_cpu_ns"]["dxvk_public_setdraw"]=3
        with self.assertRaisesRegex(m.InvalidVariant,"nested component"):
            m.audit(d)

    def test_cli_preregister_and_fail_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"phase2.json"
            cmd=[sys.executable,str(SCRIPT),"preregister","--out",str(out)]
            a=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(0,a.returncode,a.stderr)
            self.assertEqual("ldb.s4.m104.m105-phase2-prereg.v1",
                             json.loads(out.read_text())["schema"])
            b=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(2,b.returncode)
            self.assertIn("overwrite",b.stderr)

    def test_cli_audit_synthetic_file_reports_no_game_P99(self):
        with tempfile.TemporaryDirectory() as t:
            inp=Path(t)/"in.json";out=Path(t)/"out.json"
            inp.write_bytes(m.dump(paired()))
            a=subprocess.run([sys.executable,str(SCRIPT),"audit","--input",
                    str(inp),"--out",str(out)],capture_output=True,text=True)
            self.assertEqual(0,a.returncode,a.stderr)
            r=json.loads(out.read_text())
            self.assertIsNone(r["game_P99_ms"])
            self.assertEqual("STRUCTURAL_ONLY__ORIGINAL_REAL_GAME_PROOF_NOT_AVAILABLE",
                             r["overall_admission"])

if __name__=="__main__":unittest.main()

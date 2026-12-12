#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S4 M104 3.0.1 pre-registered, source-locked, independent CPU/long-frame gate.

This is a read-only post-processing tool. It NEVER fabricates native CPU,
original user-game displayed frames, batch distributions or measured gains.
M100 is M-owned; this source pins and verifies, never edits, its v1 wire.
"""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys

SCHEMA="ldb.s4.m104.cost-noise-review.v1"
INPUT_SCHEMA="ldb.s4.m104.paired-records.v1"
DIST_SCHEMA="ldb.s4.m104.actual-game-batch-distribution.v1"
M100_SHA="4cfb8ec36ac9bb91763f8bedb5ca6dfd0b9d6234"
HEADER_SHA="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"
HANDOFF_SHA="f12d8245c5217cca1e3c6514e7d5dbca4ebf5af1afff97e1aa53c2460c828959"
GOLDEN_SHA="fca9a159848f2fd3cdaf7b8a6c8d5d4c3b65765506d1770005aebe4316bf516a"
UPSTREAM_SHA="2b1a284f8453baa2bd193709b67e5183074c74ba"
M100_REL=Path("experiments/ipc-3.0/direct-span")
BATCHES=(1,2,4,8,16)
WORKLOADS=("static","churn")
SCENES=("empty","off","on")
BASELINES=("A","C-v5")
SUBSYSTEMS=("client","host_exclusive","dxvk_exclusive","lifecycle")
OPTIONAL=("wall_ns","wait_ns","queue_age_ns","input_latency_ns","x86_va_min_bytes")
COMPONENT_CPU=("client_fnv_ns","host_header_check_ns","dxvk_fnv_ns",
               "dxvk_temp_descriptor_ns","dxvk_resource_resolve_ns",
               "dxvk_execute_ns","resource_register_destroy_ns")
COMPONENT_COUNTS=("client_fnv_bytes","dxvk_fnv_bytes","host_header_bytes",
                  "temp_descriptor_peak_bytes","resource_resolve_calls",
                  "host_block_submit_count","copied_payload_bytes")
SAFE="experimental_default_off"
class InvalidM104(ValueError):pass
def insist(ok,why):
    if not ok:raise InvalidM104(why)
def sha(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return x.replace(b"\r\n",b"\n")
def jsonbytes(x):return (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode("utf-8")
def valid_hash(x):return isinstance(x,str) and len(x)==64 and set(x)<=set("0123456789abcdef")
def int_ge(x,low=0):return type(x) is int and x>=low
def finite_nonnegative(x):
    return type(x) in (float,int) and math.isfinite(x) and x>=0

def verify_m100(root):
    root=Path(root)/M100_REL
    header=canonical((root/"m100_contract.h").read_bytes())
    handoff=canonical((root/"m100_host_handoff.h").read_bytes())
    manifest=json.loads((root/"M100-ABI-CONTRACT.json").read_bytes())
    golden=bytes.fromhex((root/"m100-golden.hex").read_text(encoding="ascii").strip())
    insist(sha(header)==HEADER_SHA and sha(handoff)==HANDOFF_SHA and
           sha(golden)==GOLDEN_SHA and len(golden)==304,
           "M100 official source SHA/304B golden does not match immutable M100 v1")
    insist(manifest.get("schema")=="ldb.ipc3.m100.shared-contract.v1" and
           manifest.get("abi_version")==1 and
           manifest.get("official_dxvk261_source_sha")==UPSTREAM_SHA and
           manifest.get("header_sha256")==HEADER_SHA and
           manifest.get("host_handoff_sha256")==HANDOFF_SHA and
           manifest.get("golden_sha256")==GOLDEN_SHA and
           manifest.get("native_game_integration_completed") is False and
           manifest.get("default_enabled") is False and
           manifest.get("host_body_iteration_for_eligible_block") is False and
           manifest.get("first_batch_draws")==1 and
           manifest.get("first_batch_records")==6,
           "M100 capabilities/default-OFF or original source identity diverge")
    magic,abi,header_bytes,flags,caps=struct.unpack_from("<IHHII",golden,0)
    _,_,_,_,_,nrecords,payload_bytes,capacity,reply,_,fnv,_=struct.unpack_from(
        "<QIIQQIIIIQII",golden,16)
    insist((magic,abi,header_bytes,flags,caps)==(0x3030314d,1,80,1,7) and
           (nrecords,payload_bytes,capacity,reply)==(6,224,4096,0) and
           fnv==0x7df5bf34,"golden header/flags/records/reply changed")
    pos=80
    for opcode,uid,size in ((1,500,28),(2,501,16),(3,502,20),
                            (4,503,20),(5,504,20),(6,505,24)):
        op,lane,got_uid,length,flags=struct.unpack_from("<HHIII",golden,pos)
        insist((op,lane,got_uid,length,flags)==(opcode,6,uid,size,0),
               "golden M100 record opcode/UID/order or payload size changed")
        pos+=16+size
    insist(pos==304 and
           struct.unpack_from("<H",golden,80)[0]==1,
           "golden wrong leading BindVB or byte length")
    return {
        "m100_source_commit":M100_SHA,"m100_contract_header_sha256":HEADER_SHA,
        "m100_host_handoff_sha256":HANDOFF_SHA,
        "m100_golden_sha256":GOLDEN_SHA,
        "m100_golden_bytes":304,
        "original_resource_bindings_and_float_state":True,
        "m100_real_game_integrated":False,
        "verified_against_actual_original_M100_pinned_files":True,
    }

def preregistration():
    return {
      "schema":"ldb.s4.m104.pre-registered-study.v1",
      "source_of_dispatch":"https://github.com/yeyunyyds/L4D2_Dxvk_32to64_Bridge/issues/24#issuecomment-7660344159",
      "m100_source_commit":M100_SHA,"abi_header_sha256":HEADER_SHA,
      "m100_golden_sha256":GOLDEN_SHA,"upstream_official_dxvk261":UPSTREAM_SHA,
      "only_M_changes_ABI_v1":True,"experimental_default_off":True,
      "M90_M99_and_stable_unchanged":True,
      "design_frozen_before_results":True,
      "first_real_input":{
          "draws_per_batch":1,"six_ops":["BindVB","BindIB","BindTexture",
                  "SetVSFloat","SetPSFloat","DrawIndexed"],
          "non_null_VB_IB_Texture":True,"VS_PS_float_values":True,
          "logical_UIDs_and_results_preserved":True,
          "m100_source_golden_304B":GOLDEN_SHA},
      "strata":[{"draws_per_batch":d,"workload":w,
                 "tested_with_same_commands_resources_state_outputs":True}
                for d in BATCHES for w in WORKLOADS],
      "comparison_baselines":["A","C-v5"],"candidate":"M100-direct-span",
      "calibration_pairs_per_stratum":3,
      "comparison_pairs_per_stratum":6,
      "required_AB_BA_order_each":3,
      "fixed_between_baseline_and_candidate":[
          "M100 source/caps and actual original DXVK261 binary",
          "API call count, UID/order, HRESULT/replies and number of actual Draws",
          "registered VB/IB/nonnull Texture, VS/PS floats and actual indexed Draw output",
          "map/resolution/model/flashlight, GPU device settings/flags",
          "window/focus/warmup/scene segment and logging/probe mode",
          "record input hash, game state and effect-equivalence result"],
      "required_three_variant_evidence":"source-locked A, C-v5 and M100; independent same-stratum pairs, no cross-build user FPS",
      "cpu":"per 1000 actual Draw, original x86 Client plus exclusive Host + exclusive DXVK plus lifecycle; never sum overlapping intervals; actual cpu not QPC wall",
      "component_exclusive_costs":"separate measured Client FNV; Host header check; DXVK FNV, temporary descriptor, resource lookup, execution and resource lifecycle ns. Values are SUBSETS of actor CPU, NOT additive to three-end total",
      "component_quantity_counters":"separate original Client/DXVK FNV bytes, Host fixed-header bytes, decoder temp descriptor peak bytes, resources resolved, Host block submissions and copied payload bytes",
      "component_unmeasured_stays_null":True,
      "other_metrics":["wall time","wait","queue age","input latency",
                       "x86 virtual address minimum and largest free range",
                       "resident memory","actual 1/2/4/8+ Draw counts by scene",
                       "physical display P99 and >50ms/min with ETW zero loss"],
      "structure_must_pass":{
          "same_UID_reply_pixels_state":True,"no_Host_opcode_body_iteration":True,
          "no_Host_snapshot_rebuild":True,"no_Host_scalar_replay":True,
          "DXVK_each_record_decoded_exactly_once":True,
          "no_stale_resource_generation_or_in_flight_lease_reuse":True},
      "exploratory_gate":[
          "1 Draw static/churn measured first, do not discard large-batch-only gains",
          "all CPU strata net differences plus regression signs reported",
          "critical-path exclusive scan/snapshot/recheck removable budget measured",
          "real high-pressure batch histogram must overlap beneficial strata",
          "weighted high-pressure improvement exceeds same-path A/A noise",
          "wait, queue age, input response and x86 VA must not hide regression",
          "real x86 Client/Host/x64 DXVK matched runnable native chain",
          "stable output and side-effects/Reset/UID/bounded diagnostics pass"],
      "game_fps_claim_requires_original_true_displayed_frames":True,
      "physically_displayed_frame_capture":"M95-M99 PresentMon original DisplayedTime or MsBetweenDisplayChange; Client PID/unique swapchain/ETW zero-loss, M-owned unified run",
      "game_trial_after_M105":"3 A/A noise pairs then 5 AB/BA, high-pressure flashlight ON primary P99 and >50ms/min; off/empty separate",
      "single_small_batch_loss_is_not_automatic_no_go":True,
      "large_batch_gain_alone_is_not_automatic_no_go":True,
      "missing_batch_histogram_is_unknown_not_zero":True,
      "default_release_adoption_requires_separate_review":True,
      "no_user_game_test_requested_by_S4":True,
      "already_observed_game_P99":None,
    }

def load_records(data):
    insist(isinstance(data,dict) and data.get("schema")==INPUT_SCHEMA and
           data.get("contract_header_sha256")==HEADER_SHA and
           data.get("official_dxvk261_upstream")==UPSTREAM_SHA and
           data.get("golden_sha256")==GOLDEN_SHA,
           "input is not same M100 source ABI")
    rows=data.get("rows")
    insist(isinstance(rows,list) and len(rows)<50000 and len(rows)>0,
           "no bounded original paired records")
    out={}
    for row in rows:
        insist(type(row) is dict,"invalid cost row")
        k=(row.get("kind"),row.get("baseline"),row.get("batch_draws"),
           row.get("workload"),row.get("pair_id"))
        kind,base,batch,work,pair=k
        insist(kind in ("noise","comparison") and base in BASELINES and
               batch in BATCHES and work in WORKLOADS and
               isinstance(pair,str) and 0<len(pair)<=64 and
               all(c.isalnum() or c in ("-","_",".") for c in pair),
               "invalid pair/batch/workload")
        insist(row.get("role") in ("baseline","candidate") and
               row.get("variant")==(
                 base if kind=="noise" or row["role"]=="baseline"
                 else "M100-direct-span"),
               "comparison variant/role not source-locked")
        insist(row.get("measurement_origin") in
               ("synthetic_fixture","native_x86_x64","actual_game"),
               "must distinguish non-game synthetic from real native process")
        insist(valid_hash(row.get("same_input_sha256")) and
               valid_hash(row.get("frame_output_sha256")) and
               row.get("flags")=="experimental_default_off_or_controlled_on" and
               row.get("probe_source") in ("no_probes","calibrated_off_on",
                                            "unknown"),
               "record not physically input/output matched or uncalibrated probe")
        insist(int_ge(row.get("draws"),batch) and
               row["draws"]%batch==0 and
               int_ge(row.get("record_count"),row["draws"]*6) and
               int_ge(row.get("logically_executed_draws"),0) and
               row["logically_executed_draws"]==row["draws"],
               "wrong draw/record denominator; UID record cannot be dropped")
        insist(row.get("decoder_side_effects_before_full_preflight") is False and
               row.get("UID_reply_and_state_equal") is True and
               row.get("resource_refs_balanced") is True,
               "M100 equivalence/lifetime has not passed")
        if kind=="comparison" and row["role"]=="candidate":
            insist(all(int_ge(row.get(name)) and row[name]==0 for name in
                ("host_command_body_visits","host_snapshot_rebuilds",
                 "host_scalar_replays")) and
                row.get("dxvk_decode_count")==row["record_count"],
                "M100 candidate violates Host block-only or DXVK single-decode structural gate")
        cpu=row.get("thread_cpu_ns")
        insist(type(cpu) is dict and set(cpu)==set(SUBSYSTEMS) and
               all(x is None or finite_nonnegative(x) for x in cpu.values()) and
               row.get("cpu_regions_exclusive") in (True,False,None),
               "missing explicit non-overlapping three-end CPU coverage")
        for name in OPTIONAL:
            insist(row.get(name) is None or finite_nonnegative(row[name]),
                   "invalid wall/wait/queue/latency/VA")
        for name in COMPONENT_CPU+COMPONENT_COUNTS:
            insist(row.get(name) is None or finite_nonnegative(row[name]),
                   "invalid source-measured component CPU/access/copy count")
        # Component durations are independently named subregions already
        # included in the actor CPU. Do NOT add them again to total three-end.
        if row.get("component_regions_disjoint") is False:
            insist(not any(row.get(name) is not None for name in COMPONENT_CPU),
                   "nested component timings cannot claim exclusive CPU")
        if kind=="comparison" and row["role"]=="candidate":
            logical_blocks=row["draws"]//batch
            if row.get("host_block_submit_count") is not None:
                insist(row["host_block_submit_count"]==logical_blocks,
                       "M100 Host must submit one logical block per batch")
            if row.get("host_header_bytes") is not None:
                insist(row["host_header_bytes"]>=80*logical_blocks,
                       "M100 Host fixed block-header was not accounted")

        insist(row.get("position") in (1,2),"order slot missing")
        insist(k not in out or len(out[k])<2,"oversubscribed original paired ID")
        out.setdefault(k,[]).append(row)
    for k,pair in out.items():
        insist(len(pair)==2 and {r["position"] for r in pair}=={1,2} and
               {r["role"] for r in pair}=={"baseline","candidate"} and
               len({r["same_input_sha256"] for r in pair})==1 and
               len({r["frame_output_sha256"] for r in pair})==1 and
               len({r["draws"] for r in pair})==1 and
               len({r["record_count"] for r in pair})==1 and
               len({r["measurement_origin"] for r in pair})==1,
               "pair must be exactly two order-identified same-input same-output runs")
    return out

def median(x):return statistics.median(x) if x else None
def pct_delta(base,new):
    return (base-new)/base*100 if base else None

def evaluate(rows,distribution=None):
    groups=load_records(rows)
    sections=collections.defaultdict(list)
    for (kind,base,batch,work,_),pair in groups.items():
        original=next(x for x in pair if x["role"]=="baseline")
        optimized=next(x for x in pair if x["role"]=="candidate")
        cpu0=original["thread_cpu_ns"]
        cpu1=optimized["thread_cpu_ns"]
        coverage=all(original.get("cpu_regions_exclusive") is True and
                     optimized.get("cpu_regions_exclusive") is True for _ in [0])
        cpu_known=coverage and all(cpu0[x] is not None and cpu1[x] is not None
                                   for x in SUBSYSTEMS)
        norm=1000/original["draws"]
        base_total=sum(cpu0.values())*norm if cpu_known else None
        new_total=sum(cpu1.values())*norm if cpu_known else None
        per_end={part:(
              (cpu0[part]-cpu1[part])*norm if cpu_known else None)
             for part in SUBSYSTEMS}
        ext={name:(
           (original[name]-optimized[name])*norm if
             original.get(name) is not None and optimized.get(name) is not None
             else None)
             for name in OPTIONAL}
        component_deltas={
            name:((original[name]-optimized[name])*norm
                  if original.get(name) is not None and
                     optimized.get(name) is not None else None)
            for name in COMPONENT_CPU}
        component_quantities={
            name:((original[name],optimized[name])
                  if original.get(name) is not None and
                     optimized.get(name) is not None else None)
            for name in COMPONENT_COUNTS}
        sections[(kind,base,batch,work)].append({
           "pair_id":original["pair_id"],
           "baseline_first":original["position"]==1,
           "measurement_origin":original["measurement_origin"],
           "client_host_dxvk_cpu_nonoverlapping":coverage,
           "baseline_cpu_ns_per_1k_draw":base_total,
           "candidate_cpu_ns_per_1k_draw":new_total,
           "exclusive_cpu_saved_ns_per_1k_draw":(
             base_total-new_total if cpu_known else None),
           "per_end_exclusive_cpu_saved_ns_per_1k_draw":per_end,
           "wall_wait_queue_input_va_baseline_minus_candidate":ext,
           "probe_source":original["probe_source"] if
              original["probe_source"]==optimized["probe_source"] else "unknown",
           "component_exclusive_cpu_delta_ns_per_1000_draw":component_deltas,
           "component_counter_before_after":component_quantities,
           "component_CPU_is_a_subset_not_extra_thread_cost":True,
        })
    result={}
    for (kind,base,batch,work),pairs in sorted(sections.items()):
        improvements=[r["exclusive_cpu_saved_ns_per_1k_draw"] for r in pairs]
        qualified=len(pairs)>= (3 if kind=="noise" else 6)
        order=sum(1 for x in pairs if x["baseline_first"])
        if kind=="comparison":
            qualified=qualified and order>=3 and len(pairs)-order>=3
        known=all(x is not None for x in improvements)
        origins={x["measurement_origin"] for x in pairs}
        probe_ok=all(x["probe_source"]!="unknown" for x in pairs)
        result[f"{kind}:{base}:{batch}:{work}"]={
          "stratum_kind":kind,"baseline":base,"batch_draws":batch,
          "workload":work,"pair_count":len(pairs),
          "baseline_first_pair_count":order,
          "balanced_pair_order_and_sample_count":qualified,
          "all_exclusive_three_end_cpu_measured":known,
          "probe_cost_bounded_or_disabled":probe_ok,
          "origin_types":sorted(origins),
          "median_exclusive_cpu_saved_ns_per_1000_draw":median(improvements) if known else None,
          "positive_paired_direction_fraction":(
             sum(x>0 for x in improvements)/len(improvements) if known else None),
          "median_absolute_AA_cpu_noise_ns_per_1000_draw":(
             median([abs(x) for x in improvements]) if
             kind=="noise" and known else None),
          "per_end_median_saved_cpu_ns_per_1000_draw":{
              part:(median([p["per_end_exclusive_cpu_saved_ns_per_1k_draw"][part]
                             for p in pairs]) if known else None)
              for part in SUBSYSTEMS},
          "component_median_exclusive_cpu_saved_ns_per_1000_draw":{
            name:(median([p["component_exclusive_cpu_delta_ns_per_1000_draw"][name]
                          for p in pairs]) if all(
                    p["component_exclusive_cpu_delta_ns_per_1000_draw"][name]
                    is not None for p in pairs) else None)
            for name in COMPONENT_CPU},
          "component_original_access_copy_counts_reported_not_imputed":{
            name:(all(p["component_counter_before_after"][name] is not None
                      for p in pairs)) for name in COMPONENT_COUNTS},
          "component_durations_not_double_counted_in_thread_CPU":True,
          "median_wall_wait_queue_input_va_deltas":{
              x: (median([p["wall_wait_queue_input_va_baseline_minus_candidate"][x]
                          for p in pairs])
                  if all(p["wall_wait_queue_input_va_baseline_minus_candidate"][x] is not None
                         for p in pairs) else None) for x in OPTIONAL},
          "all_run_pairs":pairs,
          "native_end_to_end_optimization_verified":False,
        }
        if kind=="comparison":
            noise=result.get(f"noise:{base}:{batch}:{work}")
            noise_bound=(noise or {}).get("median_absolute_AA_cpu_noise_ns_per_1000_draw")
            gain=result[f"{kind}:{base}:{batch}:{work}"]["median_exclusive_cpu_saved_ns_per_1000_draw"]
            result[f"{kind}:{base}:{batch}:{work}"]["above_AA_noise_with_stable_direction"]=(
                qualified and known and probe_ok and noise_bound is not None and
                noise is not None and noise["balanced_pair_order_and_sample_count"] and
                gain>noise_bound and
                result[f"{kind}:{base}:{batch}:{work}"]["positive_paired_direction_fraction"]>=.8
            )
    # Comparisons may appear before their noise groups in sort; check later.
    for key,r in result.items():
        if r["stratum_kind"]!="comparison":continue
        nk=f"noise:{r['baseline']}:{r['batch_draws']}:{r['workload']}"
        noise=result.get(nk)
        val=r["median_exclusive_cpu_saved_ns_per_1000_draw"]
        limit=(noise or {}).get("median_absolute_AA_cpu_noise_ns_per_1000_draw")
        r["above_AA_noise_with_stable_direction"]=bool(
            r["balanced_pair_order_and_sample_count"] and
            r["all_exclusive_three_end_cpu_measured"] and
            r["probe_cost_bounded_or_disabled"] and
            noise and noise["balanced_pair_order_and_sample_count"] and
            limit is not None and val is not None and val>limit and
            r["positive_paired_direction_fraction"]>=.8)
        r["same_route_noise_ns_per_1000_draw"]=limit
    scene_weights=check_distribution(distribution) if distribution is not None else None
    estimates={}
    for baseline in BASELINES:
        if scene_weights is None:
            estimates[baseline]={"scene_weighted_pressure_cpu_saved_ns_per_1k_draw":None,
                                 "actual_batch_distribution_known":False,
                                 "cannot_infer_high_pressure_from_whole_session_average":True}
            continue
        est={}
        for scene,counts in scene_weights.items():
            total=sum(counts.values())
            chunks=[]
            missing=[]
            for (batch,work),draws in counts.items():
                rr=result.get(f"comparison:{baseline}:{batch}:{work}")
                if rr and rr["above_AA_noise_with_stable_direction"]:
                    chunks.append((draws,rr["median_exclusive_cpu_saved_ns_per_1000_draw"]))
                else:missing.append(f"{batch}:{work}")
            est[scene]={
              "draw_share_of_qualifying_beneficial_strata":
                 sum(n for n,_ in chunks)/total if total else None,
              "fully_covered_qualifying_actual_game_distribution":not missing,
              "missing_or_unqualified_actual_batch_strata":sorted(missing),
              "scene_weighted_exclusive_CPU_saved_ns_per_1k_draw":(
                 sum(n*delta for n,delta in chunks)/total
                 if total and not missing else None),
            }
        estimates[baseline]=est
    return {
       "schema":SCHEMA,"m100_source_commit":M100_SHA,
       "m100_ABI_SHA256":HEADER_SHA,"same_game_original_display_P99":None,
       "actual_presentmon_etw_loss":None,
       "physically_displayed_P99_improvement_proven":False,
       "native_process_actual_original_log_cryptographically_verified":False,
       "source_rows_sha256":sha(jsonbytes(rows)),
       "source_distribution_sha256":sha(jsonbytes(distribution)) if distribution is not None else None,
       "batched_input_cases":result,
       "scenario_weighted_summary":estimates,
       "original_M90_M99_runtime_modified":False,
       "current_recommendation":"insufficient_evidence_for_game_or_release; only structural and cost hypotheses can be assessed offline",
       "no_small_batch_automatic_rejection":True,
       "no_large_batch_only_automatic_rejection":True,
       "requires_M_same_source_M105_native_integrated_receipt_before_any_exploratory_game_test":True,
    }

def check_distribution(document):
    insist(isinstance(document,dict) and document.get("schema")==DIST_SCHEMA and
           document.get("source_kind")=="actual_original_game_bounded_observer" and
           valid_hash(document.get("original_capture_sha256")) and
           document.get("source_game_M90_or_M105") in ("M90","M105"),
           "source-less hypothetical batch histogram must not count as real high pressure")
    raw=document.get("scenes")
    insist(isinstance(raw,dict) and set(raw)==set(SCENES),
           "need actual empty/off/on scenario-specific histograms")
    out={}
    for scene,histogram in raw.items():
        insist(isinstance(histogram,list) and histogram,
               "game batch bins missing, not zero")
        entries={}
        for bucket in histogram:
            d=bucket.get("draws_per_batch")
            w=bucket.get("workload")
            b=bucket.get("batches")
            draws=bucket.get("draws")
            insist(d in BATCHES and w in WORKLOADS and int_ge(b,1) and
                   draws==b*d and (d,w) not in entries,
                   "batch histogram exact bin/count must be original and nonduplicated")
            entries[(d,w)]=draws
        out[scene]=entries
    return out

def budget(data):
    insist(data.get("schema")=="ldb.s4.m104.legacy-exclusive-cost.v1" and
           data.get("source_kind")=="measured_same_path" and
           valid_hash(data.get("original_observer_source_sha256")),
           "cannot invent measured legacy removable CPU budget")
    names=("host_legacy_scan_exclusive_ns","host_snapshot_exclusive_ns",
           "host_duplicate_check_exclusive_ns","whole_critical_wall_ns")
    vals=[data.get(x) for x in names]
    if not all(finite_nonnegative(x) for x in vals):
        return {"schema":"ldb.s4.m104.removable-budget.v1",
                "verified_exclusive_observer_cost_available":False,
                "max_host_wall_recoverable_percent":None,
                "gross_CPU_saved_upper_bound_ns":None,
                "explanation":"one or more measured exclusive costs missing; no Host ceiling inference"}
    scan,snapshot,recheck,wall=vals
    insist(wall>0 and scan+snapshot+recheck<=wall,
           "mutually exclusive removable cost must not exceed original critical wall")
    return {"schema":"ldb.s4.m104.removable-budget.v1",
            "verified_exclusive_observer_cost_available":True,
            "gross_CPU_saved_upper_bound_ns":scan+snapshot+recheck,
            "max_host_wall_recoverable_percent":round(
                100*(scan+snapshot+recheck)/wall,6),
            "not_a_prediction_of_FPS":True,
            "not_a_guarantee_all_removable_work_was_on_critical_path":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for action in ("preregister","verify-source","evaluate","budget"):
        q=sub.add_parser(action)
        q.add_argument("--out",type=Path,required=True)
        if action in ("verify-source","evaluate"):
            q.add_argument("--m100-checkout",type=Path,required=True)
        if action=="evaluate":
            q.add_argument("--rows",type=Path,required=True)
            q.add_argument("--distribution",type=Path)
        if action=="budget":
            q.add_argument("--source",type=Path,required=True)
    opt=p.parse_args()
    insist(not opt.out.exists(),"refuse overwrite existing S4 original audit")
    if opt.command=="preregister":r=preregistration()
    elif opt.command=="verify-source":r=verify_m100(opt.m100_checkout)
    elif opt.command=="budget":r=budget(json.loads(opt.source.read_bytes()))
    else:
        r=verify_m100(opt.m100_checkout)
        source=json.loads(opt.rows.read_bytes())
        dist=json.loads(opt.distribution.read_bytes()) if opt.distribution else None
        r=evaluate(source,dist)
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_bytes(jsonbytes(r))
    print("S4_M104_SOURCE_LOCKED_NO_GAME_PERF_CLAIM",opt.command,
          "output="+str(opt.out))
if __name__=="__main__":
    try:main()
    except (InvalidM104,OSError,ValueError) as exc:
        print("S4_M104_FAIL_CLOSED",str(exc),file=sys.stderr)
        raise SystemExit(2)

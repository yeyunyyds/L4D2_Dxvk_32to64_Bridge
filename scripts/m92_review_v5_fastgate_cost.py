#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M92 conservative same-DXVK Host-v5 preflight-only cost validation.

This does NOT establish total game Host CPU, physical Present, long-frame
P99, stable release speedup, or end-user FPS. Never confuse separate
fixture observations with a same-machine full Host A/B performance proof.
"""
import argparse,hashlib,json,re,statistics,sys
from pathlib import Path
EXPECTED_DXVK="21832074bd12e2cf15d7f795d2f94689d3b70ed3efb634dfb0025e0dd27aef86"
MODES=("a-native-scalar-261","c-texture-v4-261","c-shader-v5-261")
WORKLOADS=("v4_no_float_sparse","v4_no_float_dense","v5_float_sparse","v5_float_dense")
class Reject(ValueError):pass
def need(ok,msg):
    if not ok:raise Reject("M92 FAIL CLOSED: "+msg)
def load(path):return json.loads(path.read_text(encoding="utf-8"))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check_native_pair(base,candidate,base_receipt,cand_receipt,b_dxvk,c_dxvk):
    need(sha(b_dxvk)==EXPECTED_DXVK and sha(c_dxvk)==EXPECTED_DXVK,
         "M88 and M89 did not load the exact same official 2.6.1 backend")
    bsrc=base.get("source_hashes",{})
    csrc=candidate.get("source_hashes",{})
    need(isinstance(bsrc,dict) and len(bsrc)>30 and
         isinstance(csrc,dict) and len(csrc)>30,
         "no real source locked x86/x64 Host build identities")
    changed={k for k in set(bsrc)|set(csrc) if bsrc.get(k)!=csrc.get(k)}
    # The native build receipt uses ROOT-relative checked-out source paths,
    # not the repository's logical src/... path.
    allowed={".deps/dxvk-remix/bridge/src/server/main.cpp",
             ".deps/dxvk-remix/bridge/src/util/ipc_full/m89_v5_prefix_gate.h"}
    need(changed<=allowed and changed==allowed,
         "M89 changed more than the single intended Host preflight variable: "+
         repr(sorted(changed)))
    need(candidate.get("m89_v5_map_free_native_prefix_gate_compiled") is True,
         "M89 source header was not frozen into real Host")
    need(base.get("m89_v5_map_free_native_prefix_gate_compiled") is not True,
         "M88 baseline unexpectedly already has M89")
    need(base.get("m84_official_dxvk261_s3_host_collector_source_locked") is True
         and candidate.get("m84_official_dxvk261_s3_host_collector_source_locked") is True
         and base.get("m85_exact_executed_dxvk_v345_route_source_locked") is True
         and candidate.get("m85_exact_executed_dxvk_v345_route_source_locked") is True,
         "M88/M89 original M84/S3/M85 recorder missing")
    def modes(receipt):
        seq=receipt.get("modes",[])
        need(len(seq)==3 and tuple(x.get("mode") for x in seq)==MODES,
             "genuine A/C/v5 real x86/x64 session missing")
        need(receipt.get("all_eight_frames_exact") is True and
             receipt.get("typed_v3_v4_v5_native_receiver_verified") is True and
             receipt.get("s3_host_collector_connected") is True and
             receipt.get("l4d2_gameplay_validated") is False and
             receipt.get("performance_claim") is None,
             "synthetic actual process receipt invalid or wrong scope")
        return seq
    bs,cs=modes(base_receipt),modes(cand_receipt)
    for b,c in zip(bs,cs):
        need(b.get("frame_hashes")==c.get("frame_hashes") and
             len(b.get("frame_hashes",[]))==8,
             "M89 changed actual paired graphics pixels/Reset")
        for route in ("direct","native_scalar","generic_scalar",
                      "duplicate_uid_count","reset_count"):
            need(b.get("m75",{}).get(route)==c.get("m75",{}).get(route),
                 "M89 changed executed Host Draw/UID/Reset "+route)
        for metric in ("v3_pre","v3_post","v4_pre","v4_post","v5_pre","v5_post"):
            need(b.get("m85_typed",{}).get(metric)==
                 c.get("m85_typed",{}).get(metric),
                 "M89 changed actual versioned DXVK receiver "+metric)
    return {"official_dxvk261_identical":True,
            "changed_source_paths":sorted(changed),
            "same_actual_eight_frame_hashes_per_mode":True,
            "same_actual_host_accepted_v345_draw_uid_reset":True,
            "real_game_performance_proven":False}
def review_cost(raw):
    rows=[]
    for line in raw.splitlines():
        if "M92_HOST_PREFLIGHT " not in line:continue
        row=json.loads(line.split("M92_HOST_PREFLIGHT ",1)[1])
        rows.append(row)
    need(len(rows)==48,"need exactly four workloads, six AB/BA pairs, 48 records")
    findings=[]
    for work in WORKLOADS:
        samples=[x for x in rows if x.get("workload")==work]
        need(len(samples)==12,"missing workload "+work)
        diffs=[];orig=[];opt=[]
        ids=2 if work.endswith("_sparse") else 24
        v5=work.startswith("v5_")
        for run in range(6):
            pair=[x for x in samples if x.get("round")==run]
            need(len(pair)==2 and {x.get("order") for x in pair}=={0,1},
                 "missing AB/BA round "+work)
            a,b=sorted(pair,key=lambda x:x["order"])
            need(a["variant"]==("M88_original" if run%2==0 else "M89_fastgate")
                 and b["variant"]!=a["variant"],
                 "paired order must reverse M88/M89 alternately")
            x={p["variant"]:p for p in pair}
            base=x["M88_original"];fast=x["M89_fastgate"]
            need(base["result_fingerprint"]==fast["result_fingerprint"]
                 and bool(base["v5_hit"])==bool(fast["v5_hit"])==v5
                 and base["records"]==fast["records"]
                 and base["iterations"]==fast["iterations"]==6000,
                 "M89 changed actual Host snapshot result or workload")
            for rec,finds in ((base,ids*(1 if v5 else 2)),
                              (fast,ids)):
                need(rec["map_find_calls"]==finds*6000
                     and rec["elapsed_us"]>0 and rec["elapsed_us"]<60000000
                     and rec.get("total_host_cpu_us") is None
                     and rec.get("game_p99_ms") is None,
                     "cost/lookup fields invalid or fabricated Host FPS")
            orig.append(base["elapsed_us"])
            opt.append(fast["elapsed_us"])
            diffs.append(base["elapsed_us"]-fast["elapsed_us"])
        findings.append({"workload":work,"v5_prefix_selected":v5,
          "rounds":6,"iterations_per_variant_per_round":6000,
          "map_lookup_baseline_per_iteration":ids*(1 if v5 else 2),
          "map_lookup_fastgate_per_iteration":ids,
          "paired_better_runs":sum(x>0 for x in diffs),
          "paired_worse_runs":sum(x<0 for x in diffs),
          "median_m88_preflight_us":statistics.median(orig),
          "median_m89_preflight_us":statistics.median(opt),
          "median_paired_saved_us":statistics.median(diffs),
          "classification":"isolated_preflight_only_not_whole_host"})
    return {"schema":"ldb.m92.v5-fastgate-isolated-cost.v1",
       "workloads":findings,
       "cpu_workload_matches":"same compiled C++ snapshot headers, four original Native opcode families, no real DXVK render",
       "cpu_cost_scope":"x64 Host snapshot preflight isolated QPC WALL only",
       "whole_host_cpu_us":None,"game_displayed_p99_ms":None,
       "real_game_fps_gain_proven":False,
       "performance_promotion_allowed":False}
def main():
    ap=argparse.ArgumentParser()
    for name in ("cost-log","baseline-build","candidate-build",
                 "baseline-receipt","candidate-receipt","baseline-dxvk",
                 "candidate-dxvk","out"):
        ap.add_argument("--"+name,type=Path,required=True)
    a=ap.parse_args()
    try:
        provenance=check_native_pair(
          load(a.baseline_build),load(a.candidate_build),
          load(a.baseline_receipt),load(a.candidate_receipt),
          a.baseline_dxvk,a.candidate_dxvk)
        result=review_cost(a.cost_log.read_text(encoding="utf-8"))
        result["provenance"]=provenance
    except (Reject,KeyError,ValueError,OSError) as e:
        print(str(e),file=sys.stderr);raise SystemExit(1)
    a.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("M92_MATCHED_DXVK_V345_SOURCE_CPU_COST_SCOPE_PASS_NO_GAME_SPEED_CLAIM")
if __name__=="__main__":main()

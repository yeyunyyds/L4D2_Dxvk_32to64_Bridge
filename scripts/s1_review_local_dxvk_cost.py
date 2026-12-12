#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit independent real x64 DXVK per-Draw submission cost samples.

This is *not* x86 Client IPC cost, M75 Host cost, Vulkan GPU timestamp,
actual presented-frame time, or game FPS. Keep every original measured
sample; do not turn the result into a prediction of gameplay improvement.
"""
import argparse
import json
import math
from pathlib import Path
import re
import statistics
import sys

MODES=("scalar14","native14","native112")
SAMPLE=re.compile(
    r"S1_LOCAL_DXVK_COST_SAMPLE mode=(scalar14|native14|native112)"
    r" pair=(\d+) draws=(\d+)"
    r" submit_us=([0-9]+(?:\.[0-9]+)?)"
    r" complete_us=([0-9]+(?:\.[0-9]+)?)"
    r" scope=x64_local_only(?P<workload> workload=churn)?\r?$", re.MULTILINE
)
MEDIANS=re.compile(r"S1_LOCAL_DXVK_COST_MEDIANS "
    r"samples=(\d+) draws_per_sample=(\d+) "
    r"scalar_submit_us=([0-9.]+) native14_submit_us=([0-9.]+) "
    r"native112_submit_us=([0-9.]+) "
    r"scalar_complete_us=([0-9.]+) native14_complete_us=([0-9.]+) "
    r"native112_complete_us=([0-9.]+) "
    r"scope=x64_only_no_game_fps_no_ipc(?P<workload> workload=churn)?\r?$", re.MULTILINE
)
SCOPE="isolated x64 DXVK local API/receiver+full-readback, no Client/Host IPC"

def require(condition,message):
    if not condition:
        raise ValueError(message)

def audit(log,workload="static"):
    require(workload in ("static","churn"),"unknown local workload")
    records={}
    order={}
    for line_number,line in enumerate(log.splitlines(),1):
        match=SAMPLE.search(line)
        if not match:
            continue
        mode,pair_text,draw_text,submit_text,complete_text,workload_tag=match.groups()
        require(bool(workload_tag)==(workload=="churn"),
                f"line {line_number}: mixed or mislabeled static/churn sample")
        pair=int(pair_text)
        draws=int(draw_text)
        submit=float(submit_text)
        complete=float(complete_text)
        require(pair in range(6) and draws==128,
                f"line {line_number}: unexpected sample matrix")
        require(math.isfinite(submit) and math.isfinite(complete) and
                0<submit<=complete<10_000_000,
                f"line {line_number}: impossible sample timing")
        key=(pair,mode)
        require(key not in records,f"line {line_number}: duplicate sample")
        records[key]={"submit_us":submit,"complete_us":complete}
        order.setdefault(pair,[]).append(mode)
    require(len(records)==18,"need exactly six AB/BA triplets = 18 observations")
    for pair in range(6):
        expected=MODES if pair%2==0 else tuple(reversed(MODES))
        require(tuple(order.get(pair,[]))==expected,
                f"pair {pair}: unbalanced instrument order")
    # Check that the benchmark itself emitted matching medians, so an
    # incomplete, concatenated or subtly corrupted stdout is not accepted.
    summaries=MEDIANS.findall(log)
    require(len(summaries)==1,"exactly one compiled-benchmark median required")
    summary=summaries[0]
    require(bool(summary[-1])==(workload=="churn"),
            "compiled median workload label mismatch")
    require(int(summary[0])==6 and int(summary[1])==128,
            "compiled cost probe sample count mismatch")
    centers={}
    for i,mode in enumerate(MODES):
        for metric,offset in (("submit_us",2),("complete_us",5)):
            xs=[records[(pair,mode)][metric] for pair in range(6)]
            median=statistics.median(xs)
            reported=float(summary[offset+i])
            require(abs(median-reported)<=0.02,
                    f"compiled {mode}/{metric} median mismatch")
            centers.setdefault(mode,{})[metric]=round(median,3)
            centers[mode][metric+"_p95"]=round(
                sorted(xs)[-1]*0.75+sorted(xs)[-2]*0.25,3)
    comparisons={}
    for mode in MODES[1:]:
        paired={}
        for metric in ("submit_us","complete_us"):
            ratios=[]
            for pair in range(6):
                scalar=records[(pair,MODES[0])][metric]
                native=records[(pair,mode)][metric]
                ratios.append(100*(scalar-native)/scalar)
            paired[metric]={
                "paired_reductions_percent":[round(x,3) for x in ratios],
                "median_reduction_percent":round(statistics.median(ratios),3),
                "positive_pairs":sum(x>0 for x in ratios),
                "negative_pairs":sum(x<0 for x in ratios),
                "median_absolute_deviation_percent":round(
                    statistics.median(abs(x-statistics.median(ratios))
                                      for x in ratios),3)
            }
        comparisons[mode]=paired
    # A "local signal" is deliberately stronger than positive medians:
    # positive >= 5/6 paired both submit and completion + >5% median in both.
    # It is strictly an in-process lab hint, never a performance release gate.
    hints={}
    for mode in MODES[1:]:
        measured=comparisons[mode]
        supports=all(measured[k]["positive_pairs"]>=5 and
                     measured[k]["median_reduction_percent"]>=5
                     for k in ("submit_us","complete_us"))
        hints[mode]="local_signal_only" if supports else "inconclusive_or_negative"
    return {
        "schema":"s1.dxvk.local-cost.review.v1",
        "scope":SCOPE,
        "workload_kind":workload,
        "source":"real machine output REQUIRED; synthetic tests prove parser only",
        "workload":{"draws_per_trial":128,"commands_per_draw":14,
                    "grouped_direct_batch_records":112,
                    "warmup_trial_pairs":1,
                    "measured_pairs":6,
                    "ab_ba_order":True,
                    "identical_full_frame_pixels_checked_by_runner":True,
                    "every_other_draw_changes_texture_vs_ps":workload=="churn"},
        "samples":[{"pair":pair,"mode":mode,**records[(pair,mode)]}
                   for pair in range(6) for mode in
                   (MODES if pair%2==0 else tuple(reversed(MODES)))],
        "medians_and_p95_us":centers,
        "paired_comparisons":comparisons,
        "local_directional_hints":hints,
        "real_game_fps_reduction_percent":None,
        "actual_host_plus_dxvk_cost_ns":None,
        "client_ipc_ns":None,
        "presented_frame_p99_ms":None,
        "warnings":[
            "No native x86 reference or real PSCS Client/Host process included.",
            "All comparisons are local x64 D3D9 COM versus S1 DXVK receiver.",
            "GPU work is software Vulkan and may overlap CPU call submission.",
            "Full readback is included only in complete_us; real Present is not measured.",
            "Six same-run samples do not independently establish normal-scene game improvement.",
            "Static-state case may benefit from public D3D9 no-op state fast paths.",
            "Churn case uses two distinct same-device textures and alternating VS/PS float constants.",
            "Do not sum CPU submit and complete values: the intervals overlap.",
            "A small local signal is not a release, integration, or gameplay performance verdict."
        ]
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--workload",choices=("static","churn"),default="static")
    args=p.parse_args()
    try:
        result=audit(args.input.read_text(encoding="utf-8"),workload=args.workload)
        args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False,
                    sort_keys=True)+"\n",encoding="utf-8")
        print("S1_DXVK_LOCAL_COST_REVIEW_PASS samples=18 "
              "workload="+args.workload+" "
              "game_fps_claim=false "
              "native14="+result["local_directional_hints"]["native14"]+
              " native112="+result["local_directional_hints"]["native112"])
        return 0
    except (ValueError,OSError) as error:
        print("S1_DXVK_LOCAL_COST_REVIEW_FAILED",error,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M94: strict same-DLL scalar/v4/v5 receipt; no Host or game extrapolation."""
import argparse
import json
import re
from statistics import median
from pathlib import Path

PAT=re.compile(
    r"^S1_M94_COMMON workload=(static|churn) pair=(-?\d+) "
    r"mode=(scalar10|v4direct10|v5direct10|v4direct80|v5direct80|v5reuse10|v5reuse80) "
    r"draw=128 records=1280 batches=(\d+) refs=4 "
    r"thread_cpu_us=([\d.]+) submit_us=([\d.]+) wall_us=([\d.]+) pixel_equal=1$")
MODES=("scalar10","v4direct10","v5direct10","v4direct80","v5direct80","v5reuse10","v5reuse80")
WORKLOADS=("static","churn")
DRAW_COUNT=128

def review(raw):
    records={}
    for line in raw.splitlines():
        if not line.startswith("S1_M94_COMMON"):continue
        match=PAT.fullmatch(line.strip())
        if match is None:raise ValueError("Malformed M94 record: "+line[:130])
        work,pair,mode,batches,cpu,submit,wall=match.groups()
        pair=int(pair)
        key=(work,pair,mode)
        if key in records or not -1<=pair<6:
            raise ValueError("Duplicate or invalid M94 experiment record")
        expected_batches=16 if mode.endswith("80") else 128
        if int(batches)!=expected_batches:
            raise ValueError("Inconsistent real batch length")
        cpu,submit,wall=map(float,(cpu,submit,wall))
        if not (0<=cpu<1e9 and 0<submit<=wall<1e9):
            raise ValueError("Nonphysical M94 time")
        records[key]={"batch_count":expected_batches,"thread_cpu_us":cpu,
                      "submit_wall_us":submit,"complete_wall_us":wall}
    expected={(w,p,m) for w in WORKLOADS for p in range(-1,6) for m in MODES}
    if records.keys()!=expected:
        raise ValueError(f"Incomplete M94 matched trials; missing={len(expected-records.keys())} extra={len(records.keys()-expected)}")
    out={"schema":"ldb.s1.m94.v5-common-cost.v1",
         "scope":"exact same official DXVK261 x64 DLL; no IPC/Host/physical Present",
         "device_flags":"D3DCREATE_SOFTWARE_VERTEXPROCESSING",
         "draws_per_trial":DRAW_COUNT,"original_commands_per_draw":10,
         "shader_constant_updates_per_draw":0,
         "semantic_limit":"v4 and v5 comparable only on common shaderless/fixed-function subset",
         "optin_switch":"LdbDxvkM94IdentityReuseControlV1 is OFF by default; no Host/Client changes",
         "thread_cpu_resolution":"insufficient" if any(x["thread_cpu_us"]==0 for x in records.values()) else "sampled",
         "workloads":{},"raw_trials":[
             {"workload":w,"pair":p,"mode":m,**records[w,p,m]}
             for w in WORKLOADS for p in range(-1,6) for m in MODES]}
    for w in WORKLOADS:
        report={}
        for metric in ("submit_wall_us","complete_wall_us"):
            def vector(mode):
                return [records[w,p,mode][metric] for p in range(6)]
            def compare(baseline,candidate):
                base=vector(baseline);new=vector(candidate)
                saving=[(a-b)*100/a for a,b in zip(base,new)]
                return {"baseline_median_us":median(base),
                        "candidate_median_us":median(new),
                        "candidate_us_per_1000_draws":median(new)*1000/DRAW_COUNT,
                        "paired_median_saving_pct":median(saving),
                        "paired_wins_of_6":sum(x>0 for x in saving),
                        "paired_pct":saving,
                        "benefit_proven":sum(x>0 for x in saving)>=5 and median(saving)>0}
            report[metric]={
                m:compare("scalar10",m) for m in MODES if m!="scalar10"}
            report[metric]["v5_vs_v4_direct10"]=compare("v4direct10","v5direct10")
            report[metric]["v5_vs_v4_direct80"]=compare("v4direct80","v5direct80")
            report[metric]["identity_reuse_v5_single"]=compare("v5direct10","v5reuse10")
            report[metric]["identity_reuse_v5_grouped"]=compare("v5direct80","v5reuse80")
        out["workloads"][w]=report
    return out

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument("--input",required=True,type=Path)
    arg.add_argument("--output",required=True,type=Path)
    args=arg.parse_args()
    report=review(args.input.read_text(encoding="utf-8"))
    args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    for w in WORKLOADS:
        for mode in ("v4direct10","v5direct10","v4direct80","v5direct80","v5reuse10","v5reuse80"):
            x=report["workloads"][w]["submit_wall_us"][mode]
            print(f"S1_M94_RESULT workload={w} mode={mode} "
                  f"vs_scalar_paired_pct={x['paired_median_saving_pct']:.2f} "
                  f"wins={x['paired_wins_of_6']}/6 ")
    print("S1_M94_VALID_ORIGINAL_98_SAME_PIXEL_SAMPLES_NO_HOST_NO_GAME")

if __name__=="__main__":
    main()

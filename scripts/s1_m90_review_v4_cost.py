#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict S1 M90 DXVK-local v4 A/B reviewer. No real Host or game claims."""
import argparse
import json
import re
import statistics
from pathlib import Path

PAT=re.compile(
    r"^S1_V4_COST workload=(static|churn) pair=(-?\d+) "
    r"mode=(scalar10|v4direct10|v4direct80) draw=(\d+) "
    r"records=(\d+) batches=(\d+) refs=(\d+) "
    r"thread_cpu_us=([\d.]+) submit_us=([\d.]+) wall_us=([\d.]+) pixel_equal=(\d+)$")

def review(raw):
    groups={}
    seen=set()
    for line in raw.splitlines():
        if not line.startswith("S1_V4_COST"):continue
        match=PAT.fullmatch(line.strip())
        if not match:
            raise ValueError("Malformed v4 measured line: "+line[:180])
        work,pair,mode,draw,records,batches,refs,cpu,submit,wall,pixel=match.groups()
        pair=int(pair)
        if pair not in range(-1,6):
            raise ValueError("v4 run has unexpected paired index")
        if (work,pair,mode) in seen:
            raise ValueError("duplicate mode/pair")
        seen.add((work,pair,mode))
        if int(draw)!=128 or int(records)!=1280 or int(refs)!=4 or int(pixel)!=1:
            raise ValueError("not comparable Draw/record/ref/pixel work")
        if int(batches)!=(16 if mode=="v4direct80" else 128):
            raise ValueError("batch distribution does not match 128 Draw")
        cpu=float(cpu);submit=float(submit);wall=float(wall)
        if not (0<=cpu<1e9 and 0<submit<=wall<1e9):
            raise ValueError("nonphysical CPU/wall time")
        groups.setdefault(work,{}).setdefault(pair,{})[mode]={"thread_cpu_us":cpu,"submit_us":submit,"wall_us":wall}
    modes={"scalar10","v4direct10","v4direct80"}
    if seen!={(w,p,m) for w in ("static","churn") for p in range(-1,6) for m in modes}:
        raise ValueError("incomplete 2x7x3 same-DLL paired test")
    output={"schema":"ldb.s1.m90.v4-cost.v1",
            "scope":"independent same-DLL DXVK x64 only; Host/IPC/physical Present not measured",
            "workloads":{},"raw_trials":groups}
    for w,runs in groups.items():
        trials={p:v for p,v in runs.items() if p>=0}
        result={}
        for metric in ("thread_cpu_us","submit_us","wall_us"):
            ref=[trials[p]["scalar10"][metric] for p in range(6)]
            result[metric]={"scalar10_median":statistics.median(ref)}
            for mode in ("v4direct10","v4direct80"):
                values=[trials[p][mode][metric] for p in range(6)]
                if metric=="thread_cpu_us" and (not all(ref) or not all(values)):
                    # GetThreadTimes has coarser resolution than tiny 128-draw runs.
                    # Preserve the raw zero-valued samples; never call zero an
                    # improvement or synthesize a ratio from QPC wall time.
                    result[metric][mode]={
                        "median_us":statistics.median(values),
                        "paired_median_saving_pct":None,
                        "wins_of_6":None,
                        "paired_savings_pct":None,
                        "negative_or_inconclusive":True,
                        "resolution_insufficient":True}
                    continue
                if not all(x>0 for x in ref):
                    raise ValueError("nonpositive baseline for resolved metric "+metric)
                deltas=[100*(ref[p]-values[p])/ref[p] for p in range(6)]
                result[metric][mode]={
                    "median_us":statistics.median(values),
                    "paired_median_saving_pct":statistics.median(deltas),
                    "wins_of_6":sum(x>0 for x in deltas),
                    "paired_savings_pct":deltas,
                    "negative_or_inconclusive":sum(x>0 for x in deltas)<5,
                    "resolution_insufficient":False}
        output["workloads"][w]=result
    return output

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    report=review(a.input.read_text(encoding="utf-8"))
    a.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    for work,values in report["workloads"].items():
        for mode in ("v4direct10","v4direct80"):
            cpu=values["thread_cpu_us"][mode]
            sample=values["submit_us"][mode]
            print(f"S1_M90_V4_COST_REVIEW work={work} mode={mode} "
                  f"thread_cpu_resolution={'insufficient' if cpu['resolution_insufficient'] else 'valid'} "
                  f"qpc_submit_paired_saving_pct={sample['paired_median_saving_pct']:.2f} "
                  f"qpc_wins={sample['wins_of_6']}/6 "
                  f"verdict={'inconclusive_or_negative' if sample['negative_or_inconclusive'] else 'candidate_only'}")
    print("S1_M90_V4_PAIRED_SCHEMA_AND_PIXELS_ACCEPTED_NOT_HOST_NOT_GAME")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Evaluate EXACT real DXVK261 + S3 + UID-v2 public/private paired receipts.
QPC submit WALL is not thread CPU; end-to-end game/Present P99 is unknown.
"""
import argparse
import json
import re
from pathlib import Path
from statistics import median

PAT=re.compile(
    r"^S1_M103_PAIR workload=(static|texture_churn) group=(1|2|4|8) "
    r"pair=(\d+) mode=(public|private) draws=128 records=768 "
    r"blocks=(\d+) submit_qpc_us=([0-9.]+) complete_qpc_us=([0-9.]+) "
    r"pixel_equal=1 pin_balanced=1 uid_v2=1$")
GROUPS=(1,2,4,8)
WORKLOADS=("static","texture_churn")
MODES=("public","private")

def analyze(source):
    raw={}
    for line in source.splitlines():
        if not line.startswith("S1_M103_PAIR workload="):
            continue
        m=PAT.fullmatch(line.strip())
        if not m:
            raise ValueError("Malformed S1 M103 real-Vulkan receipt: "+line[:140])
        workload,group,pair,mode,blocks,submit,wall=m.groups()
        group,pair,blocks=int(group),int(pair),int(blocks)
        if not 0<=pair<6 or blocks!=128//group:
            raise ValueError("Illegal M103 block distribution")
        submit,wall=float(submit),float(wall)
        if not(0<submit<=wall<1e9):
            raise ValueError("Impossible M103 QPC interval")
        key=(workload,group,pair,mode)
        if key in raw:
            raise ValueError("Duplicate M103 paired trial")
        raw[key]={"submit_qpc_us":submit,"complete_qpc_us":wall}
    expected={(w,g,p,m) for w in WORKLOADS for g in GROUPS
              for p in range(6) for m in MODES}
    if raw.keys()!=expected:
        raise ValueError(f"Incomplete M103 real sample set, missing "
                         f"{len(expected-set(raw))}, extras {len(set(raw)-expected)}")
    out={"schema":"ldb.s1.m103.private-v2.paired-v1",
         "authority":"genuine official DXVK2.6.1 x64, S2 x86 original M101, S3 real x64 M102, M105 UID v2",
         "wire":"canonical M100 304B six original records, legal grouped-Draw copies",
         "warmups_per_group":1,
         "balanced_pairs":6,
         "state":"source-only research / private default OFF",
         "qpc_metric":"thread submission WALL, including DXVK receiver pin, decode, state and Draw; NOT thread CPU",
         "thread_cpu_us":None,
         "actual_game_fps":None,
         "displayed_p99_ms":None,
         "physical_present":False,
         "draws_per_trial":128,
         "workloads":{}}
    for w in WORKLOADS:
        out["workloads"][w]={}
        for g in GROUPS:
            readings={}
            for metric in ("submit_qpc_us","complete_qpc_us"):
                baseline=[raw[w,g,p,"public"][metric] for p in range(6)]
                candidate=[raw[w,g,p,"private"][metric] for p in range(6)]
                savings=[(a-b)*100/a for a,b in zip(baseline,candidate)]
                readings[metric]={
                    "public_median_us_per_128_draw":median(baseline),
                    "private_median_us_per_128_draw":median(candidate),
                    "public_us_per_1000_draw":median(baseline)*1000/128,
                    "private_us_per_1000_draw":median(candidate)*1000/128,
                    "paired_median_saving_pct":median(savings),
                    "paired_wins_of_6":sum(s>0 for s in savings),
                    "paired_saving_pct":[round(s,3) for s in savings],
                    "candidate_only":sum(s>0 for s in savings)>=5 and
                                      median(savings)>0
                }
            out["workloads"][w][str(g)]=readings
    out["raw_trials"]=[
        {"workload":w,"group":g,"pair":p,"mode":mode,**raw[w,g,p,mode]}
        for w in WORKLOADS for g in GROUPS for p in range(6)
        for mode in MODES]
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    out=analyze(args.input.read_text(encoding="utf-8"))
    args.output.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    for work,d in out["workloads"].items():
        for group,v in d.items():
            r=v["submit_qpc_us"]
            print(f"S1_M103_PRIVATE_COMPARE workload={work} group={group} "
                  f"paired_saving_pct={r['paired_median_saving_pct']:.2f} "
                  f"wins={r['paired_wins_of_6']}/6 "
                  f"public_us={r['public_median_us_per_128_draw']:.2f} "
                  f"private_us={r['private_median_us_per_128_draw']:.2f}")
    print("S1_M103_96_REAL_QPC_PAIRED_RECEIPTS_COMPLETE_CPU_UNAVAILABLE")

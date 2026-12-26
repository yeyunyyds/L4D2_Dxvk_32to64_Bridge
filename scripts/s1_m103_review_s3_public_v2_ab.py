#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 strict same official DXVK261 PUBLIC-V2 A/B, ONLY S3 registry changes.
QPC is submit wall-time, neither isolated COM QI CPU nor actual game FPS.
"""
import argparse
import json
import re
from statistics import median
from pathlib import Path

ENTRY=re.compile(
 r"^S1_M103_S3_V2_AB workload=(stable|texture_churn) pair=(\d+) "
 r"route=(original|verified) draws=128 records=768 "
 r"submit_qpc_us=([0-9.]+) full_pixel_equal=1 "
 r"uid_v2=1 pin_balanced=1 static_recheck=0$")
EXPECTED={(w,p,m) for w in ("stable","texture_churn")
          for p in range(6) for m in ("original","verified")}
def analyze(content):
    rows={}
    for line in content.splitlines():
        if "S1_M103_S3_V2_AB workload=" not in line:
            continue
        marker=line[line.index("S1_M103_S3_V2_AB workload="):].strip()
        match=ENTRY.fullmatch(marker)
        if not match:
            raise ValueError("Malformed real DXVK V2 S3 A/B receipt "+marker[:120])
        w,p,mode,wall=match.groups()
        p=int(p);wall=float(wall)
        if not(0<=p<6) or not(0<wall<1e9):
            raise ValueError("Illegal actual S3 QPC sample")
        key=(w,p,mode)
        if key in rows:raise ValueError("Duplicate S3 same DLL sample")
        rows[key]=wall
    if rows.keys()!=EXPECTED:raise ValueError(
       f"Missing {len(EXPECTED-set(rows))} real S3 paired receipts")
    if "S1_M103_S3_PUBLIC_V2_24_AB_RASTER_PASS" not in content:
        raise ValueError("No complete final true S3/UID/Vulkan raster proof")
    result={"schema":"ldb.s1.m103.s3-public-v2-ab.v1",
       "source":"same actual official261 DXVK x64 DLL, original M101 x86 304B wire and M105 original UID v2",
       "only_independent_variable":"M102 original registry API vs S3 M102 checked adapter",
       "original_M100_wire_changed":False,
       "dxvk_private_executor_enabled":False,
       "host_scalar_replay":False,
       "draws_per_trial":128,"records_per_trial":768,
       "warmup_pairs":1,"actual_pairs_per_workload":6,
       "qpc_measure":"per 128 Draw submit wall microseconds; includes DXVK and real S3 pins",
       "actual_thread_cpu_us":None,"actual_game_present_p99_ms":None,
       "actual_game_fps":None,"data":{}, "raw":rows_to_list(rows)}
    for w in ("stable","texture_churn"):
        original=[rows[w,p,"original"] for p in range(6)]
        verified=[rows[w,p,"verified"] for p in range(6)]
        savings=[100*(o-v)/o for o,v in zip(original,verified)]
        result["data"][w]={
           "original_median_qpc_us_per_128_draw":median(original),
           "verified_median_qpc_us_per_128_draw":median(verified),
           "paired_median_saving_pct":median(savings),
           "paired_wins_of_6":sum(x>0 for x in savings),
           "paired_savings_pct":savings,
           "stable_wins_gate":sum(x>0 for x in savings)>=5 and median(savings)>0}
    return result
def rows_to_list(rows):
    return [{"workload":w,"pair":p,"route":m,"qpc_submit_wall_us":rows[w,p,m]}
         for w in ("stable","texture_churn") for p in range(6)
         for m in ("original","verified")]
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--input",type=Path,required=True)
    a.add_argument("--output",type=Path,required=True)
    x=a.parse_args()
    result=analyze(x.input.read_text(encoding="utf-8"))
    x.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    for name,d in result["data"].items():
        print(f"S1_M103_S3_PUBLIC_V2_AB_VERDICT workload={name} "
              f"paired_saving={d['paired_median_saving_pct']:.3f}% "
              f"verified_wins={d['paired_wins_of_6']}/6 "
              f"original_us={d['original_median_qpc_us_per_128_draw']:.3f} "
              f"verified_us={d['verified_median_qpc_us_per_128_draw']:.3f} "
              f"local_win_gate={str(d['stable_wins_gate']).lower()}")
    print("S1_M103_S3_AB_24_QPC_LOCAL_WALL_NO_GAME_CPU_CLAIM")

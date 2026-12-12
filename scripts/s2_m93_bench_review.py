#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Review REAL MSVC x86 Client-side prototype CPU and *serialized* bytes.

Six AB/BA pairs use the same encoder binary and same deterministic workload.
This isn't the original Bridge IPC, actual PSCS physical bytes, or game FPS.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import statistics
from pathlib import Path

MARK="S2_M93_X86_REAL_CPU_SERIALIZER_SAMPLE "
NUMERIC=("commands","literal_bytes","compact_bytes","references",
         "literal_cpu_ns","compact_cpu_ns")
SCHEMA="ldb.s2.m93.real-x86-cpu-and-serialized-bytes.v1"
PAIRS=6

def need(value,message):
    if not value:raise ValueError("S2 M93 CPU receipt rejected: "+message)

def parse(text:str):
    rows=[]
    for line in text.splitlines():
        if MARK not in line:continue
        fragment=line.split(MARK,1)[1]
        raw=fragment.split()
        fields={}
        for item in raw:
            need(item.count("=")==1,"malformed sample field")
            key,value=item.split("=",1)
            need(key not in fields,"duplicate sample field")
            fields[key]=value
        need(set(fields)==set(NUMERIC)|{"mode","order"},"unknown/incomplete sample fields")
        need(fields["mode"] in ("shader_reuse","high_churn"),
             "unknown input workload")
        need(fields["order"] in ("literal_first","compact_first"),
             "unbalanced serializer order")
        for key in NUMERIC:
            need(fields[key].isdigit(),"noninteger/negative sample time/bytes")
            fields[key]=int(fields[key])
        need(fields["commands"]==40000 and
             fields["literal_bytes"]>0 and
             fields["compact_bytes"]>0 and
             fields["literal_cpu_ns"]>0 and
             fields["compact_cpu_ns"]>0,"bad original source sample")
        need(fields["compact_bytes"]<=fields["literal_bytes"],
             "candidate new envelope inflated beyond baseline in fixture")
        rows.append(fields)
    need(len(rows)==PAIRS*2*2,"six AB/BA pairs for each of two workloads required")
    by_mode={}
    for mode in ("shader_reuse","high_churn"):
        current=[x for x in rows if x["mode"]==mode]
        need(len(current)==PAIRS*2,"unbalanced fixture sample count")
        need({x["order"] for x in current}=={
            "literal_first","compact_first"},"both AB/BA orders required")
        need(len({(x["literal_bytes"],x["compact_bytes"],
                   x["references"]) for x in current})==1,
             "same binary/session input literal/compact bytes differ across trials")
        expected=(
          (3285000,1001250,36250) if mode=="shader_reuse"
          else (3285000,3285000,0))
        need(tuple(current[0][key] for key in
                   ("literal_bytes","compact_bytes","references"))==expected,
             "source fixture exact bytes/record reference count drift")
        literal=[x["literal_cpu_ns"] for x in current]
        compact=[x["compact_cpu_ns"] for x in current]
        improvement=[(x["literal_cpu_ns"]-x["compact_cpu_ns"])
                     for x in current]
        by_mode[mode]={
            "commands_per_run":40000,
            "sample_count":len(current),
            "literal_serialized_bytes":expected[0],
            "candidate_serialized_bytes":expected[1],
            "candidate_byte_savings":expected[0]-expected[1],
            "candidate_byte_savings_fraction":(expected[0]-expected[1])/expected[0],
            "reference_records":expected[2],
            "literal_cpu_median_ns":statistics.median(literal),
            "compact_cpu_median_ns":statistics.median(compact),
            "paired_baseline_minus_compact_cpu_ns":improvement,
            "median_paired_cpu_savings_ns":statistics.median(improvement),
            "reverse_order_trials":sum(x["order"]=="compact_first" for x in current),
            "all_measurements":current,
        }
    return {
        "schema":SCHEMA,
        "scope":"real Windows MSVC x86 independent Serializer, OFFLINE file handoff",
        "measured_real_original_bridge_pscs_bytes":None,
        "measured_real_game_client_fps":None,
        "same_executable_cpu_repeated":True,
        "pure_serialization_includes_crc_and_dictionary_cost":True,
        "candidate_removes_any_original_uid_or_reply":False,
        "loads":by_mode,
        "game_P99":None,
        "recommendation":(
          "When 40k high-churn records have zero repeated payload, compact "
          "saves ZERO bytes and may cost more CPU; choose transport only "
          "after matched original Host+Client on one real scene and P99."
        )
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--in",dest="original",type=Path,required=True)
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    need(a.exe.is_file(),"original x86 encoder binary missing")
    result=parse(a.original.read_text(encoding="utf-8"))
    result["real_win_x86_executable_sha256"]=hashlib.sha256(
        a.exe.read_bytes()).hexdigest()
    need(not a.out.exists(),"refuse overwrite an existing original benchmark")
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    for mode,d in result["loads"].items():
        print("S2_M93_ACTUAL_WINDOWS_X86_SOURCE_CPU",
              "mode="+mode,"trials="+str(d["sample_count"]),
              "baseline_bytes="+str(d["literal_serialized_bytes"]),
              "candidate_bytes="+str(d["candidate_serialized_bytes"]),
              "median_paired_cpu_savings_ns="+str(
                  d["median_paired_cpu_savings_ns"]))
if __name__=="__main__":main()

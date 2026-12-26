#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C70 three-round paired real Bridge cost evidence, NEVER an FPS claim.

This diagnostic deliberately refuses to call unequal Host batch counts
or skewed CPU timing a verified gain. Full-pixel parity is mandatory.
"""
import argparse
import json
import statistics
from pathlib import Path

MODES=("upload-v5","merged-v5","inplace-v5")
FORWARD=["ordinary-host","upload-v5","merged-v5","inplace-v5"]
REVERSE=list(reversed(FORWARD))

def read_round(path):
    obj=json.loads(path.read_text(encoding="utf-8"))
    if obj.get("valid_full_frame_parity") is not True or obj.get("fps_claim") is not False:
        raise RuntimeError("C70 requires actual four-mode Reset pixel parity, not FPS: "+str(path))
    order=obj.get("execution_order")
    if order not in (FORWARD,REVERSE):
        raise RuntimeError("C70 unexpected real process mode launch order: "+str(order))
    if not obj.get("scheduling_diagnostic"):
        raise RuntimeError("C70 expected scheduling-aware 152 original Unlock diagnostics")
    comp=obj.get("complete_host_flush_comparison",{})
    if set(comp)!=set(MODES):
        raise RuntimeError("C70 incomplete per-mode Host flush receipts")
    for mode in MODES:
        stats=comp[mode]
        if stats["original_unlocks"]!=152 or stats["host_batches"]<8:
            raise RuntimeError("C70 original Unlock loss or unsupported batches")
        if not (stats["host_flush_total_ms"]>=0):
            raise RuntimeError("C70 invalid Host flush timing")
    for key in ("host","host_c68"):
        perf=obj.get(key)
        if (not perf or perf["original_writes"]!=152 or
            perf["original_bytes"]!=736 or perf["actual_bytes"]<=0 or
            not 16<=perf["actual_writes"]<=36 or
            perf["merge_cpu_ms"]<0 or perf["dxvk_submit_ms"]<0):
            raise RuntimeError("C70 missing genuine C67 Host split: "+key)
    return obj

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--round",type=Path,action="append",required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    if len(a.round)!=3:
        raise RuntimeError("C70 exactly three independent paired-process rounds required")
    evidence=[read_round(p) for p in a.round]
    if [e["execution_order"] for e in evidence]!=[FORWARD,REVERSE,FORWARD]:
        raise RuntimeError("C70 use forward/reverse/forward to expose warmup bias")
    mode_times={mode:[] for mode in MODES}
    mode_batches={mode:[] for mode in MODES}
    records=[]
    for i,e in enumerate(evidence):
        item={"round":i+1,"order":e["execution_order"],"modes":{}}
        comp=e["complete_host_flush_comparison"]
        for mode in MODES:
            stat=comp[mode]
            ms=float(stat["host_flush_total_ms"])
            batches=int(stat["host_batches"])
            mode_times[mode].append(ms)
            mode_batches[mode].append(batches)
            item["modes"][mode]={"full_host_flush_ms":ms,"host_batches":batches}
        for mode,key in (("merged-v5","host"),("inplace-v5","host_c68")):
            inner=e[key]
            item["modes"][mode].update({
                "coalesce_cpu_ms":float(inner["merge_cpu_ms"]),
                "dxvk_submit_ms":float(inner["dxvk_submit_ms"]),
                "actual_writes":int(inner["actual_writes"]),
                "actual_bytes":int(inner["actual_bytes"]),
                "unattributed_full_flush_ms":round(
                    max(0.0,float(comp[mode]["host_flush_total_ms"])-
                        float(inner["total_measured_ms"])),6)
            })
        item["same_host_batch_count"]=len(set(mode_batches[m][-1] for m in MODES))==1
        records.append(item)
    stats={}
    for mode in MODES:
        values=mode_times[mode]
        lo=min(values)
        stats[mode]={
            "n":len(values),
            "host_flush_ms_median":statistics.median(values),
            "host_flush_ms_min":lo,
            "host_flush_ms_max":max(values),
            "max_min_ratio":round(max(values)/lo,3) if lo>0 else None,
            "host_batches_per_round":mode_batches[mode]
        }
    matched=[i for i,r in enumerate(records) if r["same_host_batch_count"]]
    stable=(len(matched)>=2 and all(
        stats[mode]["max_min_ratio"] is not None and
        stats[mode]["max_min_ratio"]<2.0 for mode in MODES))
    matched_rel=[]
    for i in matched:
        base=mode_times["upload-v5"][i]
        matched_rel.append({
            "round":i+1,
            "c68_over_c63":round(mode_times["inplace-v5"][i]/base,5) if base>0 else None,
            "c68_over_c66":round(mode_times["inplace-v5"][i]/mode_times["merged-v5"][i],5)
                if mode_times["merged-v5"][i]>0 else None
        })
    result={
        "workload":"three synthetic paired x86 Client/x64 Host/real DXVK mode rounds",
        "all_rounds_reset_full_pixel_parity":True,
        "sample_count":3,
        "mode_order":"forward/reverse/forward",
        "host_timings":stats,
        "per_round":records,
        "comparable_batch_count_rounds":[i+1 for i in matched],
        "matched_round_ratios":matched_rel,
        "host_speedup_conclusive":stable and all(
            x["c68_over_c63"] is not None and x["c68_over_c63"]<0.9
            for x in matched_rel),
        "reason_if_inconclusive":(
            None if stable else
            "Need >=2 rounds with matching Host batch counts and <=2x run-to-run "
            "timing spread in every mode; CPU scheduler, cold-start and DXVK "
            "compilation can dominate these tiny synthetic flushes."
        ),
        "fps_claim":False
    }
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("C70_THREE_ROUND_ORDER_REVERSED_HOST_FLUSH_DIAGNOSTIC_PASS",
          json.dumps({"medians":{k:v["host_flush_ms_median"] for k,v in stats.items()},
                      "matched_rounds":len(matched),
                      "conclusive":result["host_speedup_conclusive"]},
                     sort_keys=True),flush=True)
if __name__=="__main__":
    main()

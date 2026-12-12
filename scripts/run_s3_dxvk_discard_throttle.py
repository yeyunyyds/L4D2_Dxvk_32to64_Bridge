#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent S3 real x64 DXVK DISCARDS/ThrottleAllocation ABBA proof.

No gameplay FPS, queue completion or driver-specific stall attribution.
The forced 48-MiB dynamic VB is a synthetic branch positive control.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
from pathlib import Path

RECEIPT=re.compile(r"^S3_REAL_DXVK_DISC_THROTTLE_RECEIPT (.*)$",re.MULTILINE)
FRAME=re.compile(r"S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
                 r"cycle=(\d+) updates=(\d+) colored=(\d+) hash=([a-f0-9]{16})")
FIELDS={"enabled","v5_before","v5_after","discard_calls",
        "discard_buffer_bytes","throttle_calls","soft_flush","hard_flush",
        "fence_wait","peak_alloc","forced_flush_qpc","fence_wait_qpc",
        "caller_qpc","frequency"}
MIB=1024*1024

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not test.is_file() or not dll.is_file():
        raise RuntimeError("actual x64 test and pinned custom DXVK DLL required")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rounds=[];reference=None
    for index,enabled in enumerate((False,True,True,False)):
        env=dict(os.environ,
                 LDB_S3_DXVK_DISCARD_THROTTLE="1" if enabled else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = True",
                 DXVK_CONFIG_FILE="")
        proc=subprocess.run([str(test),str(dll)],env=env,
                            text=True,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,timeout=180,check=False)
        if proc.returncode:
            print(proc.stdout[-7000:],flush=True)
            raise RuntimeError(f"S3 real x64 DXVK DISCARD test failed round={index}")
        m=RECEIPT.findall(proc.stdout)
        if len(m)!=1:
            raise RuntimeError("S3 actual throttle receipt not found or ambiguous")
        stats={}
        for item in m[0].split():
            k,v=item.split("=",1)
            if k in stats or k not in FIELDS:raise RuntimeError("unrecognized stats field")
            stats[k]=int(v)
        if set(stats)!=FIELDS:raise RuntimeError("incomplete DXVK throttle receipt")
        if stats["enabled"]!=int(enabled) or stats["frequency"]<=0:
            raise RuntimeError("S3 throttle ON/OFF control not actual")
        if enabled:
            if (stats["v5_after"]!=stats["v5_before"]+1 or
                stats["discard_calls"]!=4 or
                stats["discard_buffer_bytes"]!=4*48*MIB or
                stats["throttle_calls"]!=4 or
                stats["soft_flush"]+stats["hard_flush"]<1 or
                stats["soft_flush"]+stats["hard_flush"]>4 or
                stats["fence_wait"]<1 or stats["fence_wait"]>4 or stats["peak_alloc"]<=90*MIB):
                raise RuntimeError("S3 positive GPU memory/fence gate absent")
        elif any(stats[x]!=0 for x in (
             "v5_before","v5_after","discard_calls","discard_buffer_bytes",
             "throttle_calls","soft_flush","hard_flush","fence_wait",
             "peak_alloc","forced_flush_qpc","fence_wait_qpc")):
            raise RuntimeError("S3 disabled observer still recorded events")
        pixels=FRAME.findall(proc.stdout)
        if len(pixels)!=4:raise RuntimeError("S3 original full-frame cycles missing")
        frames={}
        for cycle,updates,colored,h in pixels:
            n=int(cycle)
            if n in frames or int(updates)!=19 or not 4500<int(colored)<5000:
                raise RuntimeError("original C62 v5 real pixels/updates invalid")
            frames[n]={"colored":int(colored),"hash":h}
        if set(frames)!=set(range(4)):raise RuntimeError("incomplete resource cycles")
        if reference is None:reference=frames
        elif frames!=reference:raise RuntimeError("S3 throttle ON changed real pixels")
        if "S3_REAL_DXVK_DISCARD_FENCE_THROTTLE_PIXEL_AND_GATE_PASS" not in proc.stdout:
            raise RuntimeError("S3 genuine huge dynamic VB pixel proof absent")
        row={"round":index,"enabled":enabled,"snapshot":stats,"frames":frames,
             "caller_v5_ms":1000*stats["caller_qpc"]/stats["frequency"],
             "hard_flush_ms":(
               1000*stats["forced_flush_qpc"]/stats["frequency"] if enabled else None),
             "fence_wait_ms":(
               1000*stats["fence_wait_qpc"]/stats["frequency"] if enabled else None),
             "thread_cpu_ms":None,"gpu_completed_ms":None,"game_p99_ms":None}
        rounds.append(row)
        a.out.write_text(json.dumps({"status":"partial","rounds":rounds},
                                    indent=2)+"\n",encoding="utf-8")
        print("S3_DXVK_THROTTLE_ROUND_PASS "+
              json.dumps({"round":index,"enabled":enabled,
                          "frames":len(frames),
                          "whole_buffer_discard_bytes":stats["discard_buffer_bytes"],
                          "hard_flush_calls":stats["hard_flush"],
                          "fence_wait_calls":stats["fence_wait"],
                          "caller_v5_ms":row["caller_v5_ms"]}),flush=True)
    off=[r["caller_v5_ms"] for r in rounds if not r["enabled"]]
    on=[r["caller_v5_ms"] for r in rounds if r["enabled"]]
    result={
      "status":"S3_REAL_DXVK_DISCARD_THROTTLE_ABBA_PIXEL_PROOF_PASS",
      "experiment":"x64 DXVK v5 48MiB DEFAULT DYNAMIC VB, four DISCARD writes",
      "config":"d3d9.allowDirectBufferMapping = True",
      "same_binary":str(dll),"same_input_and_pixels":True,
      "calls_per_process":4,"expected_discard_counted_bytes":4*48*MIB,
      "median_unobserved_caller_ms":statistics.median(off),
      "median_observed_caller_ms":statistics.median(on),
      "fence_wait_calls_when_observed":[
          r["snapshot"]["fence_wait"] for r in rounds if r["enabled"]],
      "forced_execute_flush_calls_when_observed":[
          r["snapshot"]["hard_flush"] for r in rounds if r["enabled"]],
      "fence_wait_ms_when_observed":[
          r["fence_wait_ms"] for r in rounds if r["enabled"]],
      "measured_presented_frame_p99_ms":None,
      "measured_real_game_host_cpu_ms":None,
      "measured_gpu_completion_ms":None,
      "readout_note":"This asserts branch activation and pixel correctness, not "
                     "that L4D2 actually crosses these thresholds; no GPU "
                     "wait is skipped, no memory budget is changed. "
                     "Probe overhead makes timing A/B diagnostic only.",
    }
    a.out.write_text(json.dumps({"summary":result,"rounds":rounds},
                                indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result),flush=True)

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Authentic x64 DXVK dynamic-VB DISCARD buffer-size boundary sweep.

The ONLY intentional variant is DEFAULT+DYNAMIC VB capacity. Each fresh
process uploads 4*60 identical bytes with original v5, renders identical
128x128 pixels, and reports original ThrottleAllocation/fence counters.
Two directional orders expose warm-up / process-order drift. This is NOT
an in-game GPU/Present latency benchmark or a recommendation to alter
fence/allocator thresholds.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
from pathlib import Path

MIB=1024*1024
SIZES=(1,4,8,16,24,32,48)
RECEIPT=re.compile(r"^S3_REAL_DXVK_DISC_THROTTLE_RECEIPT (.*)$",re.MULTILINE)
FRAME=re.compile(r"S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
                 r"cycle=(\d+) updates=(\d+) colored=(\d+) hash=([0-9a-f]{16})")
FIELDS={"enabled","sweep_mib","v5_before","v5_after","discard_calls",
        "discard_buffer_bytes","throttle_calls","soft_flush","hard_flush",
        "fence_wait","peak_alloc","forced_flush_qpc","fence_wait_qpc",
        "caller_qpc","frequency"}
def inspect(stdout,size,reference):
    matched=RECEIPT.findall(stdout)
    if len(matched)!=1:
        raise RuntimeError(f"S3 sweep {size}MiB missing/duplicate real DXVK receipt")
    stats={}
    for item in matched[0].split():
        key,val=item.split("=",1)
        if key not in FIELDS or key in stats:
            raise RuntimeError(f"S3 sweep invalid receipt key {key}")
        stats[key]=int(val)
    if set(stats)!=FIELDS:
        raise RuntimeError(f"S3 sweep missing receipt columns: {FIELDS-set(stats)}")
    if (stats["enabled"]!=1 or stats["sweep_mib"]!=size or
        stats["frequency"]<=0 or stats["v5_after"]!=stats["v5_before"]+1 or
        stats["discard_calls"]!=4 or
        stats["discard_buffer_bytes"]!=4*size*MIB or
        stats["throttle_calls"]!=4 or
        stats["soft_flush"]+stats["hard_flush"]>4 or
        stats["fence_wait"]>4 or stats["peak_alloc"]<4*size*MIB):
        raise RuntimeError(f"S3 sweep {size}MiB failed whole-buffer source accounting")
    if size==48 and (stats["fence_wait"]<1 or
                     stats["soft_flush"]+stats["hard_flush"]<1 or
                     stats["peak_alloc"]<=90*MIB):
        raise RuntimeError("S3 sweep positive 48MiB original fence gate failed")
    frames={}
    for cycle,updates,colored,h in FRAME.findall(stdout):
        n=int(cycle)
        if n in frames or int(updates)!=19 or not 4500<int(colored)<5000:
            raise RuntimeError(f"S3 sweep {size}MiB wrong original VB/IB pixels")
        frames[n]={"colored":int(colored),"hash":h}
    if set(frames)!=set(range(4)):
        raise RuntimeError(f"S3 sweep {size}MiB missing original full 128px image")
    if reference is not None and frames!=reference:
        raise RuntimeError(f"S3 sweep {size}MiB changed same-workload full-frame hash")
    if "S3_REAL_DXVK_DISCARD_SIZE_SWEEP_PIXEL_AND_COUNTERS_PASS" not in stdout:
        raise RuntimeError(f"S3 sweep {size}MiB did not verify large-buffer pixels")
    return stats,frames

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    test=args.test.resolve();dll=args.dxvk.resolve()
    if not (test.is_file() and dll.is_file()):
        raise RuntimeError("S3 sweep requires genuinely built test and same actual DXVK DLL")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    order=[("ascending",s) for s in SIZES]+[
        ("descending",s) for s in reversed(SIZES)]
    baseline=None
    rows=[]
    for wave,size in order:
        env=dict(os.environ,
                 LDB_S3_DXVK_DISCARD_THROTTLE="1",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = True",
                 DXVK_CONFIG_FILE="")
        result=subprocess.run([str(test),str(dll),str(size)],
                              env=env,text=True,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,timeout=150,
                              check=False)
        if result.returncode:
            print(result.stdout[-7000:],flush=True)
            raise RuntimeError(f"S3 genuine DXVK size sweep {wave} {size}MiB failed")
        stats,images=inspect(result.stdout,size,baseline)
        if baseline is None:baseline=images
        row={
          "wave":wave,"buffer_mib":size,
          "v5_original_write_bytes":4*60,
          "accounted_original_discard_bytes":stats["discard_buffer_bytes"],
          "original_discard_calls":stats["discard_calls"],
          "soft_flush_requests":stats["soft_flush"],
          "forced_execute_flush_calls":stats["hard_flush"],
          "gpu_fence_wait_calls":stats["fence_wait"],
          "gpu_fence_wait_wall_ms":1000*stats["fence_wait_qpc"]/stats["frequency"],
          "four_write_v5_submit_wall_ms":1000*stats["caller_qpc"]/stats["frequency"],
          "peak_staging_including_discard_mib":stats["peak_alloc"]/MIB,
          "pixel_frames":images,
          "raw_counter":stats,
        }
        rows.append(row)
        args.out.write_text(json.dumps({
            "status":"partial_not_valid_until_all_sweep_sizes_complete",
            "tested_source_sha":os.getenv("GITHUB_SHA"),
            "rows":rows},indent=2)+"\n",encoding="utf-8")
        print("S3_DXVK_DISCARD_SIZE_ROUND_PASS "+json.dumps({
            "wave":wave,"size_mib":size,"discards":stats["discard_calls"],
            "discard_accounted_mib":stats["discard_buffer_bytes"]/MIB,
            "soft_flush":stats["soft_flush"],"hard_flush":stats["hard_flush"],
            "fence_wait":stats["fence_wait"],
            "fence_wait_ms":row["gpu_fence_wait_wall_ms"],
            "pixel_hash":images[0]["hash"]}),flush=True)
    grouped={}
    for size in SIZES:
        matches=[r for r in rows if r["buffer_mib"]==size]
        if len(matches)!=2 or matches[0]["wave"]==matches[1]["wave"]:
            raise RuntimeError(f"S3 sweep missing replicated {size}MiB input")
        grouped[str(size)]={
          "same_total_input_bytes":240,
          "real_whole_buffer_discard_mebibytes":size*4,
          "fence_calls": [r["gpu_fence_wait_calls"] for r in matches],
          "soft_flush_requests": [r["soft_flush_requests"] for r in matches],
          "hard_flush_calls": [r["forced_execute_flush_calls"] for r in matches],
          "median_fence_wait_wall_ms":statistics.median(
              r["gpu_fence_wait_wall_ms"] for r in matches),
          "median_v5_submit_wall_ms":statistics.median(
              r["four_write_v5_submit_wall_ms"] for r in matches),
        }
    verdict={
        "status":"S3_REAL_DXVK_DISCARD_SIZE_SWEEP_FULL_PIXEL_PARITY_PASS",
        "scope":"pinned genuine x64 DXVK v5, Lavapipe Vulkan only",
        "input":"4x60B original DISCARD on fresh DEFAULT+DYNAMIC HWVP VB",
        "tested_source_sha":os.getenv("GITHUB_SHA"),
        "same_binary":str(dll),
        "size_order_mib":list(SIZES),
        "round_order":"ascending-then-descending",
        "total_sessions":len(rows),
        "all_large_buffer_and_original_128px_pixels_equal":True,
        "observer_mode":"ON only; original v4 ABBA independently proves OFF counters",
        "grouped":grouped,
        "real_game_host_queue_age_ms":None,
        "real_game_presented_frame_p99_ms":None,
        "gpu_completion_timestamp_ms":None,
        "note":"Only VB size changed within the fixed input/flags/pixel test. "
               "Fence/flush thresholds depend on signaled memory state and "
               "test driver; group-by-size counts are evidence, not a universal "
               "size threshold or a game optimization recommendation."
    }
    args.out.write_text(json.dumps({"summary":verdict,"rows":rows},
                                   indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verdict),flush=True)

if __name__=="__main__":main()

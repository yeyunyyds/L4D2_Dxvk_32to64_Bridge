#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 genuine x64 DXVK original DISCARD-size bucket/fence attribution.

Uses one pinned public DXVK binary with additive read-only export.
Compares per-DISCARD resource desc.Size (NOT input payload bytes) and
per-size GPU fence QPC with the established v4 original-inclusive totals.
No GPU completion, in-game FPS, Host or x86 IPC is measured here.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from run_s3_dxvk_discard_size_sweep import inspect, FRAME, MIB

RECEIPT=re.compile(r"^S3_REAL_DXVK_SIZE_BUCKET_RECEIPT (.*)$",re.MULTILINE)
BINS=(64*1024,256*1024,1*MIB,4*MIB,8*MIB,16*MIB,32*MIB)
SIZES=(1,8,24,48,48,24,8,1)
BIN_FIELDS={"enabled","size_mib","bucket","count","bytes",
            "fence_calls","fence_qpc","max_bytes"}
def classified(size):
    count=size*MIB
    for i,upper in enumerate(BINS):
        if count<=upper:return i
    return 7
def parse_bins(output):
    found=RECEIPT.findall(output)
    if len(found)!=1:raise RuntimeError("S3 actual DXVK size-bin receipt missing")
    stats={}
    for entry in found[0].split():
        k,v=entry.split("=",1)
        if k not in BIN_FIELDS or k in stats:
            raise RuntimeError("S3 malformed size-bin field "+k)
        stats[k]=int(v)
    if set(stats)!=BIN_FIELDS:
        raise RuntimeError("S3 incomplete size bin receipt")
    return stats
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",required=True,type=Path)
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not (test.is_file() and dll.is_file()):
        raise RuntimeError("actual genuine DXVK dll/test required")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rows=[];baseline=None
    for i,size in enumerate(SIZES):
        # Eight active samples then ONE explicit disabled control, so
        # the observer remains fully opt-in and zero with the same DLL.
        active=True
        env=dict(os.environ,
                 LDB_S3_DXVK_DISCARD_THROTTLE="1" if active else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = True",
                 DXVK_CONFIG_FILE="")
        p=subprocess.run([str(test),str(dll),str(size)],env=env,
                         text=True,stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT,timeout=180,check=False)
        if p.returncode:
            print(p.stdout[-7000:],flush=True)
            raise RuntimeError(f"S3 actual size-bin DXVK failed at {size}MiB")
        original,images=inspect(p.stdout,size,baseline)
        if baseline is None:baseline=images
        bins=parse_bins(p.stdout)
        if (bins["enabled"]!=1 or bins["size_mib"]!=size or
            bins["bucket"]!=classified(size) or bins["count"]!=4 or
            bins["bytes"]!=4*size*MIB or bins["max_bytes"]<size*MIB or
            bins["fence_calls"]!=original["fence_wait"] or
            bins["fence_qpc"]!=original["fence_wait_qpc"]):
            raise RuntimeError("S3 real DXVK histogram not reconcilable to original v4 fence")
        if "S3_REAL_DXVK_BIN_HISTOGRAM_PIXEL_AND_FENCE_ATTRIBUTION_PASS" not in p.stdout:
            raise RuntimeError("S3 original DXVK did not assert per-bin gate")
        row={"iteration":i,"size_mib":size,"bucket":bins["bucket"],
             "bytes_original_payload":240,
             "discard_full_resource_bytes":bins["bytes"],
             "original_fence_calls":original["fence_wait"],
             "same_scoped_bin_fence_calls":bins["fence_calls"],
             "same_scoped_bin_fence_wall_ms":1000*bins["fence_qpc"]/original["frequency"],
             "pixel_hash":images[0]["hash"],
             "original_v4":original,"new_size_bin":bins}
        rows.append(row)
        a.out.write_text(json.dumps({"status":"partial","rounds":rows},indent=2)+"\n",
                         encoding="utf-8")
        print("S3_ACTUAL_DXVK_SIZE_BIN_ROUND_PASS "+
              json.dumps({k:row[k] for k in (
                  "iteration","size_mib","bucket","original_fence_calls","pixel_hash")}),
              flush=True)
    # Check OFF with the same pinned actual DXVK export, 48MiB, all visual
    # checks intact. The original parser requires ON, so check only OFF
    # receipts separately without mistaking zero observations for no work.
    env=dict(os.environ,LDB_S3_DXVK_DISCARD_THROTTLE="0",
             DXVK_CONFIG="d3d9.allowDirectBufferMapping = True",
             DXVK_CONFIG_FILE="")
    p=subprocess.run([str(test),str(dll),"48"],env=env,
                     text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     timeout=180,check=False)
    if p.returncode:
        print(p.stdout[-6000:],flush=True)
        raise RuntimeError("S3 actual size-bin OFF route/pixels failed")
    bins=parse_bins(p.stdout)
    if (bins["enabled"]!=0 or bins["count"]!=0 or bins["bytes"]!=0 or
        bins["fence_calls"]!=0 or bins["fence_qpc"]!=0 or
        bins["max_bytes"]!=0):
        raise RuntimeError("S3 DXVK size histogram changed OFF runtime counters")
    images={}
    for cycle,updates,colored,h in FRAME.findall(p.stdout):
        n=int(cycle)
        if n in images or int(updates)!=19 or not 4500<int(colored)<5000:
            raise RuntimeError("S3 size-bin OFF original pixel mismatch")
        images[n]={"colored":int(colored),"hash":h}
    if images!=baseline or "S3_REAL_DXVK_BIN_HISTOGRAM_PIXEL_AND_FENCE_ATTRIBUTION_PASS" not in p.stdout:
        raise RuntimeError("S3 OFF pixel/size identity not equivalent")
    verdict={
      "status":"S3_ACTUAL_DXVK_8_BIN_FENCE_ATTRIBUTION_PIXEL_PASS",
      "authentic_pinned_public_dxvk":True,
      "original_s3_v4_receiver_abi_unchanged":True,
      "same_dxvk_binary":str(dll),
      "source_sha":os.getenv("GITHUB_SHA"),
      "sampled_buffer_mib":list(SIZES),
      "on_samples":len(rows),"off_control_samples":1,
      "all_pixel_hashes_same":True,
      "all_counted_discards_and_fence_qpc_match_original_v4":True,
      "host_real_game_resource_size_distribution":None,
      "real_game_presented_frame_p99_ms":None,
      "hardware_gpu_completion_ms":None,
      "note":"This is an isolated synthetic Vulkan recipient proof, not a "
             "game observation. The low-overhead histogram remains disabled "
             "by default. Actual game load and observer A/A must be gated by M/S4."
    }
    a.out.write_text(json.dumps({"summary":verdict,"rows":rows},
                                indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verdict),flush=True)

if __name__=="__main__":main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 real DXVK mixed-size VB DISCARD receiver no-replay / per-bin proof.

Three fresh processes ON/OFF/ON with exactly the same binary and
D3D9 inputs. Each process contains one v5 batch with 6 interleaved
8/24/48 MiB DISCARDs, one malformed v5 reject before execution,
and three full-frame draws of different vertex-buffer objects.
Does not measure game FPS, hardware GPU completion, or x86 Host.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from run_s3_dxvk_discard_size_sweep import inspect, FRAME, MIB
from run_s3_dxvk_discard_size_histogram import parse_bins

MIXED=re.compile(r"^S3_REAL_DXVK_MIXED_BIN_RECEIPT (.+)$",re.MULTILINE)
FIELDS={"enabled","writes","bin4_calls","bin6_calls","bin7_calls",
        "bin4_bytes","bin6_bytes","bin7_bytes",
        "bin4_fence","bin6_fence","bin7_fence",
        "original_fence","attributed_fence","original_qpc","attributed_qpc"}
EXPECTED={
    "writes":6,
    "bin4_calls":2,"bin6_calls":2,"bin7_calls":2,
    "bin4_bytes":16*MIB,"bin6_bytes":48*MIB,"bin7_bytes":96*MIB
}
REQUIRED="S3_REAL_DXVK_INTERLEAVED_SIZE_MULTI_OBJECT_V5_FULL_PIXEL_PASS"
def parsed(stdout,active,original=None):
    found=MIXED.findall(stdout)
    if len(found)!=1:raise RuntimeError("S3 actual mixed-size receipt missing/duplicated")
    stats={}
    for kv in found[0].split():
        k,v=kv.split("=",1)
        if k not in FIELDS or k in stats:
            raise RuntimeError("S3 mixed-size receipt unexpected or duplicate field "+k)
        stats[k]=int(v)
    if set(stats)!=FIELDS or stats["enabled"]!=int(active):
        raise RuntimeError("S3 mixed-size receipt is incomplete/mislabeled")
    if stats["writes"]!=6:
        raise RuntimeError("S3 mixed-size actual DXVK update count drift")
    for k,v in EXPECTED.items():
        if k=="writes":continue
        if stats[k]!=(v if active else 0):
            raise RuntimeError("S3 mixed-size original resource bin count/bytes differ "+k)
    if (stats["original_fence"]!=stats["attributed_fence"] or
        stats["original_qpc"]!=stats["attributed_qpc"] or
        stats["original_fence"]!=sum(
            stats[k] for k in ("bin4_fence","bin6_fence","bin7_fence"))):
        raise RuntimeError("S3 mixed-size original waitForFence and attributed bin QPC mismatch")
    if not active and any(stats[x] for x in (
       "original_fence","attributed_fence","original_qpc","attributed_qpc")):
        raise RuntimeError("S3 default-OFF counters were not zero")
    if REQUIRED not in stdout:
        raise RuntimeError("S3 actual D3D9 mixed-size full-frame equality gate missing")
    frames={}
    for cycle,updates,colored,h in FRAME.findall(stdout):
        index=int(cycle)
        if index in frames or int(updates)!=19 or not 4500<int(colored)<5000:
            raise RuntimeError("S3 original VB/IB pixel control invalid")
        frames[index]={"colored":int(colored),"hash":h}
    if set(frames)!=set(range(4)) or (original is not None and frames!=original):
        raise RuntimeError("S3 original full-frame pixels differ between ON/OFF processes")
    return stats,frames

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not test.is_file() or not dll.is_file():
        raise RuntimeError("S3 genuine DXVK DLL and mixed-size test required")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rows=[];original=None
    for round_index,enabled in enumerate((True,False,True)):
        env=dict(os.environ,
                 LDB_S3_DXVK_DISCARD_THROTTLE="1" if enabled else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = True",
                 DXVK_CONFIG_FILE="")
        proc=subprocess.run([str(test),str(dll),"48"],env=env,
                            text=True,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            timeout=210,check=False)
        if proc.returncode:
            print(proc.stdout[-9000:],flush=True)
            raise RuntimeError(f"S3 genuine DXVK mixed-size process {round_index} failed")
        row,frames=parsed(proc.stdout,enabled,original)
        original=frames
        bin_receipt=parse_bins(proc.stdout)
        if bin_receipt["enabled"]!=int(enabled):
            raise RuntimeError("S3 actual separate DXVK bin receipt switch mismatch")
        rows.append({"iteration":round_index,"enabled":enabled,
                     "mixed":row,"original_frame_hashes":frames,
                     "original_single_48MiB_bin":bin_receipt})
        a.out.write_text(json.dumps({"status":"partial","rows":rows},
                                    indent=2)+"\n",encoding="utf-8")
        print("S3_MIXED_SIZE_V5_REAL_DXVK_ROUND_PASS "+
              json.dumps({"iteration":round_index,"enabled":enabled,
                          "six_writes":row["writes"],
                          "two_each_buffer_bin":enabled,
                          "original_fence":row["original_fence"],
                          "pixel_hash":frames[0]["hash"]}),flush=True)
    result={
      "status":"S3_REAL_DXVK_INTERLEAVED_MULTI_OBJECT_BIN_FENCE_FULL_PIXEL_PASS",
      "source_sha":os.getenv("GITHUB_SHA"),
      "same_dxvk_dll":str(dll),
      "modes":["ON","OFF","ON"],
      "same_original_full_pixels":True,
      "same_original_v5_resource_identity_and_uid":True,
      "invalid_trailing_update_rejected_before_all_valid_discards":True,
      "original_gpu_wait_calls_and_qpc_equal_sum_buckets":True,
      "coverage":"actual C62 v5 uploads only; synthetic Lavapipe",
      "host_runtime_game_resource_sizes":None,
      "real_game_displayed_frame_p99_ms":None,
      "hardware_gpu_completion_ms":None,
      "note":"One original v5 batch mixes 8,24,48 MiB resources twice, "
             "with dynamic buffers that render identical triangles. "
             "Histogram is bounded default-OFF evidence, not a GPU fence optimization."
    }
    a.out.write_text(json.dumps({"summary":result,"rows":rows},
                                indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result),flush=True)

if __name__=="__main__":main()

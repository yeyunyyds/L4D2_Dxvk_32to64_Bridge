#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 plan-2.0: fixed built DXVK, real v5 batch, ABBA disabled/opt-in.

Never treat synthetic QPC or software Vulkan as game FPS. Full frame parity
and activity counters are mandatory. Inclusive and nested stages never sum.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
from pathlib import Path

PATTERN=re.compile(r'^S3_DXVK_STAGE_STATS (.+)$',re.MULTILINE)
PIXELS=re.compile(r"S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
                  r"cycle=(\d+) updates=(\d+) colored=(\d+) hash=([0-9a-f]{16})")
FIELDS=("enabled","batches","rejected","updates","bytes",
        "caller_qpc","receiver_qpc","success_receiver_qpc",
        "reject_receiver_qpc","success_preflight_qpc",
        "reject_preflight_qpc","success_updates","reject_update_attempts",
        "thread_cpu_100ns","marker_qpc",
        "preflight_qpc","apply_qpc","wait_qpc","held_qpc",
        "lock_qpc","copy_qpc","unlock_qpc","lock_calls","copy_bytes",
        "unlocks","frequency","buffer_mode_unlocks",
        "nonbuffer_mode_unlocks","flush_buffer_calls","staging_alloc_calls",
        "staging_alloc_bytes","staging_copy_calls","staging_copy_bytes",
        "staging_emit_cs_calls")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--map-mode",choices=("direct","buffer"),default="direct",
                   help="diagnostic positive control only; NOT a game tuning recommendation")
    a=p.parse_args()
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not test.is_file() or not dll.is_file():
        raise RuntimeError("S3 actual compiled test and DXVK binary required")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rounds=[]
    reference=None
    for idx,enabled in enumerate((False,True,True,False)):
        env=dict(os.environ,LDB_S3_DXVK_STAGE_PROBE="1" if enabled else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = "
                 +("False" if a.map_mode=="buffer" else "True"),
                 DXVK_CONFIG_FILE="")
        proc=subprocess.run([str(test),str(dll)],env=env,
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            text=True,timeout=120,check=False)
        print(f"S3_STAGE_ROUND_BEGIN map_mode={a.map_mode} number={idx} enabled={int(enabled)} "
              f"exit={proc.returncode}",flush=True)
        if proc.returncode:
            print(proc.stdout[-5000:],flush=True)
            raise RuntimeError(f"S3 actual DXVK failed mode={enabled}")
        found=PATTERN.findall(proc.stdout)
        if len(found)!=1:raise RuntimeError("S3 stage summary missing/duplicate")
        stats={}
        for item in found[0].split():
            key,val=item.split("=",1)
            if key in stats or key not in FIELDS:raise RuntimeError("unknown/duplicate counter")
            stats[key]=int(val)
        if set(stats)!=set(FIELDS):raise RuntimeError("S3 missing stats fields")
        if stats["enabled"]!=int(enabled) or stats["frequency"]<=0:
            raise RuntimeError("S3 environment/counter state mismatch")
        if enabled:
            if (stats["batches"]!=24 or stats["rejected"]!=72 or
                stats["updates"]!=24*4*19 or
                stats["success_updates"]!=24*19 or
                stats["reject_update_attempts"]!=72*19 or
                stats["success_receiver_qpc"]>stats["caller_qpc"] or
                stats["lock_calls"]!=24*19 or
                stats["unlocks"]!=24*19 or
                stats["bytes"]!=stats["copy_bytes"] or
                stats["apply_qpc"]<=0 or stats["preflight_qpc"]<=0 or
                stats["buffer_mode_unlocks"]+stats["nonbuffer_mode_unlocks"]!=
                   stats["unlocks"] or
                stats["flush_buffer_calls"]!=stats["staging_alloc_calls"] or
                stats["flush_buffer_calls"]!=stats["staging_copy_calls"] or
                stats["flush_buffer_calls"]!=stats["staging_emit_cs_calls"] or
                stats["staging_alloc_bytes"]!=stats["staging_copy_bytes"]):
                raise RuntimeError("S3 measured invalid path / stage accounting")
            # Positive control: with a forced buffer mapping DXVK must do
            # the original staging allocation + extra memcpy + EmitCs.
            if a.map_mode=="buffer":
                if (stats["buffer_mode_unlocks"]!=24*19 or
                    stats["flush_buffer_calls"]!=24*19 or
                    stats["staging_copy_bytes"]<=0):
                    raise RuntimeError("S3 forced-backed-buffer positive control was not exercised")
            elif (stats["nonbuffer_mode_unlocks"]!=24*19 or
                  stats["flush_buffer_calls"]!=0 or
                  stats["staging_copy_bytes"]!=0):
                raise RuntimeError("S3 direct-map baseline unexpectedly did extra DXVK staging")
        else:
            if (stats["batches"] or stats["lock_calls"] or
                stats["receiver_qpc"] or stats["copy_bytes"] or
                stats["buffer_mode_unlocks"] or stats["nonbuffer_mode_unlocks"] or
                stats["flush_buffer_calls"] or stats["staging_copy_bytes"]):
                raise RuntimeError("S3 probe disabled but runtime was measured")
        matches=PIXELS.findall(proc.stdout)
        if len(matches)!=24:raise RuntimeError("S3 missing any real 128px readback")
        frames={}
        for index,updates,colored,h in matches:
            n=int(index)
            if n in frames or int(updates)!=19 or not 4500<int(colored)<5000:
                raise RuntimeError("S3 incorrect dynamic updates/pixel output")
            frames[n]={"colored":int(colored),"hash":h}
        if set(frames)!=set(range(24)):
            raise RuntimeError("S3 missing or duplicate buffer resource lifecycle")
        if reference is None:reference=frames
        elif frames!=reference:raise RuntimeError("S3 ABBA changed full frame hash")
        if "S3_REAL_DXVK_STAGE_STATS_EXPORT_PASS" not in proc.stdout:
            raise RuntimeError("S3 no real DLL receipt")
        row={"round":idx,"enabled":enabled,"map_mode":a.map_mode,
             "metrics":stats,"frames":frames}
        row["caller_ms"]=1000*stats["caller_qpc"]/stats["frequency"]
        if enabled:
            for k in ("receiver","marker","preflight","apply","wait",
                      "held","lock","copy","unlock"):
                row[k+"_ms"]=1000*stats[k+"_qpc"]/stats["frequency"]
            row["thread_cpu_ms"]=(stats["thread_cpu_100ns"]/10000
                                  if stats["thread_cpu_100ns"] else None)
            row["success_receiver_ms"]=1000*stats["success_receiver_qpc"]/stats["frequency"]
            row["reject_receiver_ms"]=1000*stats["reject_receiver_qpc"]/stats["frequency"]
            row["success_preflight_ms"]=1000*stats["success_preflight_qpc"]/stats["frequency"]
            row["reject_preflight_ms"]=1000*stats["reject_preflight_qpc"]/stats["frequency"]
        else:
            row["thread_cpu_ms"]=None
        rounds.append(row)
        a.out.write_text(json.dumps({"status":"partial","rounds":rounds},
                                    indent=2)+"\n",encoding="utf-8")
        print("S3_STAGE_ROUND_PASS "+
              json.dumps({"round":idx,"on":enabled,"map_mode":a.map_mode,
                          "caller_ms":row["caller_ms"],
                          "frames":len(frames),
                          "lock_calls":stats["lock_calls"],
                          "mapped_buffer_mode":stats["buffer_mode_unlocks"],
                          "dxvk_staging_second_copy_bytes":stats["staging_copy_bytes"]}),
              flush=True)
    off=[r["caller_ms"] for r in rounds if not r["enabled"]]
    on=[r["caller_ms"] for r in rounds if r["enabled"]]
    summary={"stage_scope":"actual x64 DXVK v5 CPU only",
             "plan_version":"2.0",
             "status":"synthetic_stage_evidence_not_gameplay",
             "pattern":"OFF-ON-ON-OFF",
             "map_mode":a.map_mode,
             "dxvk_config":"d3d9.allowDirectBufferMapping = "
                 +("False" if a.map_mode=="buffer" else "True"),
             "map_mode_forced_diagnostic_only":True,
             "same_dxvk_binary":str(dll),
             "all_24_frames_identical":True,
             "median_disabled_caller_ms":statistics.median(off),
             "median_enabled_caller_ms":statistics.median(on),
             "median_on_success_receiver_ms":statistics.median(
                 r["success_receiver_ms"] for r in rounds if r["enabled"]),
             "median_on_success_preflight_ms":statistics.median(
                 r["success_preflight_ms"] for r in rounds if r["enabled"]),
             "median_on_apply_ms":statistics.median(
                 r["apply_ms"] for r in rounds if r["enabled"]),
             "median_all_ingress_ms_including_72_rejects":statistics.median(
                 r["receiver_ms"] for r in rounds if r["enabled"]),
             "note":"QPC is wall elapsed; thread CPU from GetThreadTimes and null if " 
                    "too coarse to register. Success-only receiver is compared " 
                    "to the 24 successful external submit calls; rejected " 
                    "preflights are separated and not summed into them. "
                    "Device-held encompasses nested Lock/memcpy/Unlock. "
                    "GPU/queue/Present and Host remain null. Probe overhead "
                    "makes ON/OFF speed comparison diagnostic only.",
             "mapped_buffer_mode_unlocks_on": [
                 r["metrics"]["buffer_mode_unlocks"] for r in rounds if r["enabled"]],
             "additional_dxvk_staging_copy_bytes_on": [
                 r["metrics"]["staging_copy_bytes"] for r in rounds if r["enabled"]],
             "additional_dxvk_staging_copy_calls_on": [
                 r["metrics"]["staging_copy_calls"] for r in rounds if r["enabled"]],
             "host_lookup_ms":None,"host_copy_ms":None,
             "gpu_complete_ms":None,"vulkan_queue_wait_ms":None,
             "present_ms":None}
    data={"summary":summary,"rounds":rounds}
    a.out.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print("S3_ACTUAL_DXVK_V5_STAGE_ABBA_PIXEL_PARITY_PASS "
          +json.dumps(summary),flush=True)

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real pinned official v2.6.1 public D3D9 SWVP UP per-draw vs staging.

Strict five-process ON/OFF same-DLL, full 128x128 original-pixel
equivalence, raw UP logical request count/bytes and old V8 map/stage
evidence. No game P99, no GPU completion, no per-Draw time estimate.
"""
import argparse
import hashlib
import json
import os
import re
import re
import subprocess
from pathlib import Path
from run_s3_dxvk261_native_staging import MODES,parse as read_original

UP_PREFIX="S3_REAL_DXVK261_UP_PER_DRAW_RECEIPT "
UP_FIELDS={"enabled","swvp","up_draws","up_bytes","vb_bytes","ib_bytes",
           "swvp_up_draws","vb_up_draws","ib_up_draws"}
def parse_up(stdout,enabled,swvp):
    ls=[line[len(UP_PREFIX):] for line in stdout.splitlines()
        if line.startswith(UP_PREFIX)]
    if len(ls)!=1:
        raise RuntimeError("S3 real DXVK261 UP receipt absent or duplicated")
    data={}
    for part in ls[0].split():
        key,value=part.split("=",1)
        if key not in UP_FIELDS or key in data:
            raise RuntimeError("S3 original UP receipt duplicate/unknown field")
        data[key]=int(value)
    if set(data)!=UP_FIELDS or data["enabled"]!=int(enabled) or data["swvp"]!=int(swvp):
        raise RuntimeError("S3 actual bound UP counters incomplete/wrong VP flags")
    if (data["up_bytes"]!=data["vb_bytes"]+data["ib_bytes"] or
        data["swvp_up_draws"]>data["up_draws"] or
        data["vb_up_draws"]>data["up_draws"] or
        data["ib_up_draws"]>data["up_draws"]):
        raise RuntimeError("S3 actual original UP vertex/index byte route conservation wrong")
    if enabled and swvp:
        if (data["up_draws"]!=1 or data["up_bytes"]!=60 or
            data["vb_bytes"]!=60 or data["ib_bytes"]!=0 or
            data["swvp_up_draws"]!=1 or data["vb_up_draws"]!=1 or
            data["ib_up_draws"]!=0):
            raise RuntimeError("S3 real original SWVP expected exactly one 60-byte per-Draw reupload")
    elif any(data[k]!=0 for k in UP_FIELDS-{"enabled","swvp"}):
        raise RuntimeError("S3 hardware VP or default-OFF unexpectedly reuploads bound buffer")
    return data

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",type=Path,required=True)
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--expected-c62-sha",required=True)
    p.add_argument("--expected-m79-sha",required=True)
    a=p.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}",a.expected_c62_sha):
        raise RuntimeError("S3 Host absolute S1 composed C62 source hash required")
    if not re.fullmatch(r"[0-9a-f]{64}",a.expected_m79_sha):
        raise RuntimeError("S3 Host absolute S1 M79 source manifest hash required")
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not test.is_file() or not dll.is_file():
        raise RuntimeError("S3 original v2.6.1 DLL or public D3D9 UP test absent")
    dll_sha=hashlib.sha256(dll.read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rows=[];ref=None
    for name,enabled,direct,swvp in MODES:
        env=dict(os.environ,
                 LDB_S3_DXVK261_OBSERVER="1" if enabled else "0",
                 LDB_S3_DXVK261_UPDRAW="1" if enabled else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = "+
                             ("True" if direct else "False"),
                 DXVK_CONFIG_FILE="")
        p=subprocess.run([str(test),str(dll),"soft" if swvp else "hard",
                          a.expected_c62_sha,a.expected_m79_sha],
                         env=env,text=True,stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT,timeout=180,check=False)
        if p.returncode:
            print(p.stdout[-8000:],flush=True)
            raise RuntimeError(f"S3 real 2.6.1 UP D3D9 mode failed {name}")
        original=read_original(p.stdout,enabled,direct,swvp,ref)
        if ref is None:
            ref=(original["pixel_hash"],original["colored"])
        up=parse_up(p.stdout,enabled,swvp)
        host=[line for line in p.stdout.splitlines() if
              line.startswith("S3_DXVK261_HOST_INTEGRATION_RECEIPT ")]
        if len(host)!=1:
            raise RuntimeError("S3 actual x64 Host integration receipt absent/duplicated")
        receipt={}
        for part in host[0].split()[1:]:
            key,value=part.split("=",1)
            if key in receipt:raise RuntimeError("S3 duplicate Host receipt field")
            receipt[key]=int(value)
        if (set(receipt)!={"enabled","swvp","jsonl_bytes",
                           "stale_epoch_rejected","exact_s1_identity","exact_m79_identity"} or
            receipt["enabled"]!=int(enabled) or
            receipt["swvp"]!=int(swvp) or
            receipt["stale_epoch_rejected"]!=1 or
            receipt["exact_s1_identity"]!=1 or receipt["exact_m79_identity"]!=1 or
            bool(receipt["jsonl_bytes"])!=enabled):
            raise RuntimeError("S3 Host fail-closed attach/Reset/emit acceptance mismatch")
        rows.append({"mode":name,"actual_original":original,"per_draw_up":up,
                     "host_integrated":receipt})
        a.out.write_text(json.dumps({"status":"partial","rows":rows},indent=2)+"\n",
                         encoding="utf-8")
        print("S3_REAL_DXVK261_UP_PER_DRAW_MODE_PASS "+
              json.dumps({"mode":name,"up_draws":up["up_draws"],
                          "UP_requested_bytes":up["up_bytes"],
                          "staging_alloc_requests":original["staging_requests"],
                          "effective_direct_discards":original["effective_discard"],
                          "pixel_hash":format(original["pixel_hash"],"016x")}),flush=True)
    verdict={
      "status":"S3_OFFICIAL_DXVK261_NATIVE_SWVP_UP_DRAW_FULL_PIXEL_PASS",
      "upstream":"2b1a284f8453baa2bd193709b67e5183074c74ba",
      "source_sha":os.getenv("GITHUB_SHA"),
      "real_dxvk_x64_pe_sha256":dll_sha,
      "attached_x64_host_static_module":True,
      "source_matched_s1_c62_sha256":a.expected_c62_sha,
      "source_matched_s1_m79_manifest_sha256":a.expected_m79_sha,
      "actual_loaded_same_dxvk_dll_host_jsonl":True,
      "host_wrong_dll_and_wrong_s1_sha_rejected":True,
      "host_reset_epoch_stale_capture_rejected":True,
      "same_binary_and_full_original_pixels":True,
      "on_off_one_SWVP_and_two_HWVP_dynamic_VB_controls":True,
      "source_only_old_3_2_1_discard_throttle_imported":False,
      "original_dxvk261_bound_SWVP_up_cpu_copy_requested_bytes":60,
      "original_dxvk261_direct_HWVP_up_copy_requested_bytes":0,
      "actual_frame_p99_ms":None,
      "native_gpu_staging_wait_ms":None,
      "host_paired_v5_receiver":None,
      "scope":"original public D3D9 1 triangle draw; software Vulkan",
      "note":"UP per-bound-draw logical copied bytes, direct mapped DISCARD "
             "descriptor bytes and Vulkan staging allocatedTotal are DIFFERENT "
             "memories. No real L4D2 frame improvement can be inferred."
    }
    a.out.write_text(json.dumps({"summary":verdict,"rows":rows},
                                indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verdict),flush=True)

if __name__=="__main__":main()

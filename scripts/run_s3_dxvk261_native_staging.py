#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real official DXVK 2.6.1 D3D9 built DLL direct/backed/SWVP 5-process proof.

Reads only genuine original public D3D9 API and additive independent S3
read-only export. No L4D2 Client/Host, legacy v3/v4/v5 ABI or game FPS.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

PREFIX="S3_REAL_DXVK261_PUBLIC_D3D9_RECEIPT "
ACCEPT="S3_REAL_DXVK261_PUBLIC_D3D9_FULL_PIXEL_PASS"
FIELDS={"enabled","swvp","behavior_flags","vb_bytes","writes",
        "effective_discard","logical_discard_bytes",
        "staging_requests","staging_requested_bytes",
        "wait_checks","wait_buffer","wait_texture","wait_other",
        "fence_wait","fence_qpc","frequency","colored","pixel_hash"}
MODES=(
    ("HW_direct_OFF",False,True,False),
    ("HW_direct_ON", True,True,False),
    ("HW_backed_ON", True,False,False),
    ("SW_direct_ON",True,True,True),
    ("HW_direct_ON_repeat",True,True,False),
)
def parse(stdout,enabled,direct,swvp,reference=None):
    receipts=[line[len(PREFIX):] for line in stdout.splitlines()
              if line.startswith(PREFIX)]
    if len(receipts)!=1 or ACCEPT not in stdout:
        raise RuntimeError("S3 genuine DXVK261 missing public D3D9 receipt/pixels")
    data={}
    for item in receipts[0].split():
        k,v=item.split("=",1)
        if k not in FIELDS or k in data:
            raise RuntimeError("S3 official 2.6.1 malformed duplicate/unknown receipt "+k)
        data[k]=int(v,16) if k=="pixel_hash" else int(v)
    if set(data)!=FIELDS:
        raise RuntimeError("S3 official 2.6.1 incomplete native D3D9 receipt")
    if (data["enabled"]!=int(enabled) or data["swvp"]!=int(swvp) or
        data["writes"]!=2 or data["vb_bytes"]!=1<<20 or
        data["frequency"]<=0 or
        not (4500<data["colored"]<5000)):
        raise RuntimeError("S3 2.6.1 original D3D9 workload not equivalent")
    flags=data["behavior_flags"]
    if bool(flags & 0x20)!=swvp:  # D3DCREATE_SOFTWARE_VERTEXPROCESSING
        raise RuntimeError("S3 original real CreateDevice vertex processing flags changed")
    if data["wait_checks"]!=data["wait_buffer"]+data["wait_texture"]+data["wait_other"]:
        raise RuntimeError("S3 staging route count conservation failed")
    if data["fence_wait"]<0 or data["fence_qpc"]<0:
        raise RuntimeError("S3 v2.6.1 fence report negative")
    if not enabled:
        if any(data[k]!=0 for k in (
            "effective_discard","logical_discard_bytes",
            "staging_requests","staging_requested_bytes",
            "wait_checks","wait_buffer","wait_texture",
            "wait_other","fence_wait","fence_qpc")):
            raise RuntimeError("S3 official DXVK261 default-off counters nonzero")
    elif swvp:
        if data["effective_discard"]!=0 or data["logical_discard_bytes"]!=0:
            raise RuntimeError("S3 actual SWVP cleared effective DISCARD mismatch")
    elif direct:
        if (data["effective_discard"]!=2 or
            data["logical_discard_bytes"]!=2*(1<<20) or
            data["staging_requests"]!=0 or data["wait_checks"]!=0):
            raise RuntimeError("S3 official v2.6.1 direct map incorrectly charged as staging")
    else:
        if (data["effective_discard"]!=0 or
            data["logical_discard_bytes"]!=0 or
            data["staging_requests"]!=2 or
            data["staging_requested_bytes"]!=2*1<<20 or
            data["wait_checks"]!=2 or
            data["wait_buffer"]!=2 or
            data["wait_texture"]!=0):
            raise RuntimeError("S3 official DXVK261 backed map staging not observed")
    if reference is not None and (data["pixel_hash"],data["colored"])!=reference:
        raise RuntimeError("S3 2.6.1 D3D9 full pixel parity changed across mode")
    return data
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--test",required=True,type=Path)
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    test=a.test.resolve();dll=a.dxvk.resolve()
    if not (test.is_file() and dll.is_file()):
        raise RuntimeError("S3 genuine official DXVK261 x64 DLL/probe missing")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    rows=[];reference=None
    for name,enabled,direct,swvp in MODES:
        env=dict(os.environ,
                 LDB_S3_DXVK261_OBSERVER="1" if enabled else "0",
                 DXVK_CONFIG="d3d9.allowDirectBufferMapping = "+
                             ("True" if direct else "False"),
                 DXVK_CONFIG_FILE="")
        proc=subprocess.run([str(test),str(dll),
                             "soft" if swvp else "hard"],
                            env=env,text=True,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,timeout=180,check=False)
        if proc.returncode:
            print(proc.stdout[-8000:],flush=True)
            raise RuntimeError("S3 real official DXVK261 native mode failed: "+name)
        data=parse(proc.stdout,enabled,direct,swvp,reference)
        if reference is None:reference=(data["pixel_hash"],data["colored"])
        rows.append({"mode":name,"observer_enabled":enabled,
                     "direct_mapping_requested":direct,"swvp":swvp,
                     "receipt":data})
        a.out.write_text(json.dumps(
            {"status":"partial_not_accepted","rows":rows},indent=2)+"\n",
            encoding="utf-8")
        print("S3_OFFICIAL_DXVK261_D3D9_ACTUAL_MODE_PASS "+json.dumps({
            "mode":name,"logical_discard_count":data["effective_discard"],
            "staging_alloc_requests":data["staging_requests"],
            "staging_buffer_wait_checks":data["wait_buffer"],
            "hash":format(data["pixel_hash"],"016x")}),flush=True)
    result={
      "status":"S3_OFFICIAL_DXVK261_ACTUAL_D3D9_MAP_STAGING_SEPARATION_PASS",
      "exact_public_upstream":"2b1a284f8453baa2bd193709b67e5183074c74ba",
      "tested_bridge_commit_sha":os.getenv("GITHUB_SHA"),
      "same_customized_dxvk_dll":str(dll),
      "five_process_modes":[v[0] for v in MODES],
      "full_frame_pixel_equality":True,
      "normal_public_d3d9_code_not_custom_v5":True,
      "legacy_throttle_allocation_not_present":True,
      "observer_default_off_preserved":True,
      "hardware_gpu_fence_completion_ms":None,
      "real_game_frame_p99_ms":None,
      "game_client_apphang_diagnosis":None,
      "note":"Logical effective DISCARD counts, staging logical allocation requests and "
             "original fence waits are distinct. Software Vulkan, not native GPU "
             "or real L4D2. Never carry old DXVK3.2.1 30/90MiB threshold claims into 2.6.1."
    }
    a.out.write_text(json.dumps({"summary":result,"rows":rows},
                                indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result),flush=True)
if __name__=="__main__":main()

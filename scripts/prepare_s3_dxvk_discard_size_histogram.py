#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 plan 2.0: optional eight-bin true-DXVK v5 DISCARD+fence attribution.

Apply ONLY after genuine pinned public C45/C48/C50/C51/C62 overlays and
S3 v4 throttle probe. Original COM, D3D9 LockBuffer/ThrottleAllocation,
GPU waits, v5 receiver ABI, Host and x86 Client are not modified.
This is an additive size-versioned READ-ONLY export, default zero.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from prepare_c48_dxvk_single_lock import PIN

ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk-direct/s3_dxvk_discard_size_bins.h"

def once(s,a,b):
    n=s.count(a)
    if n!=1:raise RuntimeError(f"S3 size source drift ({n}): {a[:120]!r}")
    return s.replace(a,b,1)

def prepare(dxvk:Path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],
                                   cwd=dxvk,text=True).strip()
    if commit!=PIN:raise RuntimeError("S3 size observer refuses unpinned DXVK")
    src=dxvk/"src/d3d9/d3d9_device.cpp"
    old=src.read_text(encoding="utf-8")
    if old.count("LdbDxvkS3ThrottleStatsV1")!=1:
        raise RuntimeError("S3 size bins require original S3 v4 read-only export")
    if "LdbDxvkS3DiscardSizeHistogramV1" in old:
        raise RuntimeError("S3 size histogram overlay already installed")
    c=once(old,
      '#include "s3_dxvk_discard_throttle_probe.h"',
      '#include "s3_dxvk_discard_throttle_probe.h"\n'
      '#include "s3_dxvk_discard_size_bins.h"')
    c=once(c,
      """      m_discardMemoryCounter += desc.Size;
      if(ldb_s3_throttle::inV5()) {
        ldb_s3_throttle::add(ldb_s3_throttle::counters().discard_calls);
        ldb_s3_throttle::add(
          ldb_s3_throttle::counters().discard_buffer_bytes,desc.Size);
      }
      ThrottleAllocation();""",
      """      m_discardMemoryCounter += desc.Size;
      if(ldb_s3_throttle::inV5()) {
        ldb_s3_throttle::add(ldb_s3_throttle::counters().discard_calls);
        ldb_s3_throttle::add(
          ldb_s3_throttle::counters().discard_buffer_bytes,desc.Size);
      }
      // Exactly the ORIGINAL D3D9 accounted DISCARD, not a raw v5 flag.
      // Only the original nested ThrottleAllocation/fence belongs to
      // this resource; no command or staging memory lifetime changes.
      {
        ldb_s3_bins::DiscardScope s3SizeScope(
          uint64_t(desc.Size),ldb_s3_throttle::inV5());
        ThrottleAllocation();
      }""")
    c=once(c,
      """      if(s3Throttle)
        ldb_s3_throttle::add(ldb_s3_throttle::counters().fence_wait_qpc,
                             ldb_s3_throttle::now()-start);""",
      """      if(s3Throttle) {
        // Read the same existing QPC once and share with the old
        // inclusive total; do not add another expensive timer.
        const auto elapsed=ldb_s3_throttle::now()-start;
        ldb_s3_throttle::add(
          ldb_s3_throttle::counters().fence_wait_qpc,elapsed);
        ldb_s3_bins::noteCompletedFenceWait(elapsed);
      }""")
    c += """
// Pure additive, read-only x64 diagnostic export. V5 ABI stays identical.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkS3DiscardSizeHistogramV1(
    ldb_s3_bins::Snapshot* output,uint32_t bytes) {
  if(!output || bytes!=sizeof(ldb_s3_bins::Snapshot))return 0;
  *output=ldb_s3_bins::snapshot();
  return output->version==1?1u:0u;
}
"""
    dst=dxvk/"src/d3d9/s3_dxvk_discard_size_bins.h"
    if dst.exists():raise RuntimeError("S3 size histogram duplicate header")
    shutil.copyfile(HEADER,dst)
    src.write_text(c,encoding="utf-8",newline="\n")
    report={"candidate":"S3-DISCARD-SIZE-ATTRIBUTION",
            "plan":"2.0","public_dxvk":PIN,"default_enabled":False,
            "flag":"LDB_S3_DXVK_DISCARD_THROTTLE=1",
            "export":"LdbDxvkS3DiscardSizeHistogramV1",
            "entry":"original S3 v4 after C62 receiver",
            "source_bytes_vs_resource_bytes":"separate",
            "no_client_host_ipc_or_v5_abi_changes":True,
            "original_fence_execution_unchanged":True,
            "files":{
              "d3d9_device.cpp":{
                "before":hashlib.sha256(old.encode()).hexdigest(),
                "after":hashlib.sha256(c.encode()).hexdigest()},
              dst.name:{"sha256":hashlib.sha256(dst.read_bytes()).hexdigest()}}}
    print("S3_REAL_DXVK_SIZE_BIN_SOURCE_LOCKED_PASS")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    report=prepare(a.dxvk.resolve())
    a.manifest.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

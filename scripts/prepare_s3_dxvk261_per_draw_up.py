#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Layered source-locked official DXVK 2.6.1 original UP-per-bound-draw.

Requires only S3 original 2.6.1 global staging source overlay, not
old custom 3.2.1 C45/C62/ThrottleAllocation or S1 experimental receiver.
No new GPU/Draw/UP alloc/copy/Lock/COM call; one optional CPU-only counter.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk261/s3_dxvk261_per_draw_up.h"
EXPORT="LdbDxvkS3UPPerDraw261StatsV1"
STAGING_EXPORT="LdbDxvkS3StagingV261StatsV1"
def one(s,old,new):
    n=s.count(old)
    if n!=1:
        raise RuntimeError(f"S3 official 261 per-draw original callsite drift count={n}: {old[:110]!r}")
    return s.replace(old,new,1)
def prepare(dxvk:Path,check_only=False):
    rev=subprocess.check_output(
        ["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if rev!=PIN:
        raise RuntimeError("S3 UP observer rejects wrong original DXVK baseline")
    path=dxvk/"src/d3d9/d3d9_device.cpp"
    dest=dxvk/"src/d3d9"/HEADER.name
    old=path.read_text(encoding="utf-8")
    if STAGING_EXPORT not in old:
        raise RuntimeError("S3 UP observer requires independent v2.6.1 global staging overlay")
    if old.count(STAGING_EXPORT)!=1:
        raise RuntimeError("S3 UP observer unexpected original staging overlay duplication")
    if EXPORT in old or dest.exists():
        raise RuntimeError("S3 UP observer reapplication/duplicate refused")
    if "ThrottleAllocation()" in old or "m_discardMemoryCounter" in old:
        raise RuntimeError("S3 original official 261 UP path contaminated by old source")
    up_def="  void D3D9DeviceEx::UploadPerDrawData("
    if old.count(up_def)!=1:
        raise RuntimeError("S3 official upstream UploadPerDrawData method missing")
    if old.count("auto upSlice = AllocUPBuffer(totalUpBufferSize);")!=1:
        raise RuntimeError("S3 exact original bound-per-draw UP alloc anchor missing")
    if not HEADER.exists():
        raise RuntimeError("S3 per-Draw UP read-only header missing")
    out=one(old,
        '#include "s3_dxvk261_global_staging.h"',
        '#include "s3_dxvk261_global_staging.h"\n'
        '#include "s3_dxvk261_per_draw_up.h"')
    out=one(out,
        """    auto upSlice = AllocUPBuffer(totalUpBufferSize);

    // Now copy the actual data and bind it.""",
        """    auto upSlice = AllocUPBuffer(totalUpBufferSize);
    // Count only the ORIGINAL positive-size bound-buffer reupload,
    // not the unrelated D3D9 staging ring or all DrawPrimitiveUP calls.
    // This observer does not change allocation/copy/order or selection.
    if(ldb_s3_up261::enabled()) {
      ldb_s3_up261::recordOriginalBoundUpDraw(
        uint64_t(totalUpBufferSize),
        uint64_t(totalUpBufferSize-iboUPBufferSize),
        uint64_t(iboUPBufferSize),
        CanOnlySWVP(),dynamicSysmemVBOs,dynamicSysmemIBO);
    }

    // Now copy the actual data and bind it.""")
    out += """
// S3 v2.6.1 additional bounded read-only UP accounting.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkS3UPPerDraw261StatsV1(
    ldb_s3_up261::Snapshot* output,uint32_t bytes) {
  if(!output || bytes!=sizeof(ldb_s3_up261::Snapshot))return 0u;
  *output=ldb_s3_up261::snapshot();
  return output->version==ldb_s3_up261::Schema?1u:0u;
}
"""
    if out.count("auto upSlice = AllocUPBuffer(totalUpBufferSize);")!=1:
        raise RuntimeError("S3 UP observer accidentally changed original allocator calls")
    if out.count("std::memcpy(")!=old.count("std::memcpy("):
        raise RuntimeError("S3 official UP observer modified original C++ memcpy sites")
    result={
        "title":"S3 public DXVK261 original UP bound-draw request observer",
        "upstream_commit":PIN,
        "requires_global_staging_export":STAGING_EXPORT,
        "new_independent_export":EXPORT,
        "upstream_overlay_before_sha256":hashlib.sha256(old.encode()).hexdigest(),
        "upstream_overlay_after_sha256":hashlib.sha256(out.encode()).hexdigest(),
        "header_sha256":hashlib.sha256(HEADER.read_bytes()).hexdigest(),
        "source_wait_semantics_changed":False,
        "original_allocup_calls_unchanged":True,
        "source_memcpy_sites_unchanged":True,
        "new_gpu_or_d3d9_calls":False,
        "observer_flag":"LDB_S3_DXVK261_UPDRAW=1",
        "default_enabled":False,
        "scope":"native/public D3D9 bound vertex/index per Draw UP request",
        "not_staging_memory":True,
        "not_actual_gpu_completion":True,
        "dxvk_built":False,
        "real_game_tested":None,
    }
    if not check_only:
        shutil.copyfile(HEADER,dest)
        path.write_text(out,encoding="utf-8",newline="\n")
    print("S3_OFFICIAL_DXVK261_PER_DRAW_UP_SOURCE_LOCKED_PASS")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--check-only",action="store_true")
    a=p.parse_args()
    result=prepare(a.dxvk.resolve(),a.check_only)
    a.manifest.parent.mkdir(parents=True,exist_ok=True)
    a.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

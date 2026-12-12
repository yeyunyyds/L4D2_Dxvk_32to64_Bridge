#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 plan-2.0: source-locked, opt-in actual DXVK v5 stage timing overlay.

Run AFTER real public DXVK C45/C48/C50/C51/C62 overlays. No Host change,
no IPC/ABI modification, no own DXVK lock changes or per-write logging.
Counts/batch QPC are disabled by default. Scoped to this frozen receiver.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from prepare_c48_dxvk_single_lock import PIN

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
TARGET=Path("src/d3d9")
def once(s,old,new):
    n=s.count(old)
    if n!=1:raise RuntimeError(f"S3 pinned real DXVK anchor drift {n}: {old[:110]!r}")
    return s.replace(old,new,1)
def apply(dxvk):
    actual=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,
                                   text=True).strip()
    if actual!=PIN:raise RuntimeError("S3 refuses unpinned public DXVK source")
    base=dxvk/TARGET
    receiver=base/"c62_dxvk_buffer_upload_receiver.cpp"
    device=base/"d3d9_device.cpp"
    original=receiver.read_text(encoding="utf-8")
    source=(SRC/"c62_dxvk_buffer_upload_receiver.cpp").read_text(encoding="utf-8")
    if original!=source:
        raise RuntimeError("S3 receiver preflight changed; do not overwrite S2/S3 caches")
    original_dev=device.read_text(encoding="utf-8")
    if "C62ApplyNativeBufferUploads" not in original_dev:
        raise RuntimeError("S3 actual DXVK device C62 impl absent")
    r=once(original,'#include "c72_receiver_validation_cache.h"',
       '#include "c72_receiver_validation_cache.h"\n'
       '#include "s3_dxvk_stage_probe.h"')
    r=once(r,
      "  IDirect3DDevice9Ex* marker=nullptr;\n"
      "  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,",
      """  ldb_s3_stage::Scope s3Scope(count);
  auto* s3=s3Scope.get();
  const auto s3MarkerStart=s3?ldb_s3_stage::now():0;
  IDirect3DDevice9Ex* marker=nullptr;
  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,""")
    r=once(r,
      """    return Status::WrongDevice;
  ScopedOwners owners{};""",
      """    return Status::WrongDevice;
  if(s3)s3->marker=ldb_s3_stage::now()-s3MarkerStart;
  ScopedOwners owners{};""")
    r=once(r,
      """  if(!preflight(device,updates,count,owners,typed)) {""",
      """  const auto s3PreflightStart=s3?ldb_s3_stage::now():0;
  if(!preflight(device,updates,count,owners,typed)) {
    if(s3)s3->preflight=ldb_s3_stage::now()-s3PreflightStart;""")
    r=once(r,
      """  Status result=Status::Ok;
  try {""",
      """  if(s3) {
    s3->preflight=ldb_s3_stage::now()-s3PreflightStart;
    for(uint32_t i=0;i<count;++i)s3->bytes+=updates[i].length;
  }
  Status result=Status::Ok;
  const auto s3ApplyStart=s3?ldb_s3_stage::now():0;
  try {""")
    r=once(r,
      """  marker->Release();
  return result;
}""",
      """  if(s3) {
    s3->apply=ldb_s3_stage::now()-s3ApplyStart;
    s3->accepted=result==Status::Ok && *executed==count;
  }
  marker->Release();
  return result;
}""")
    r += """
// S3 read-only diagnostics are independent of the v5 Query ABI.
// On probe-disabled runs the snapshot remains zero except qpc_frequency.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkS3ReadStageStats(
    ldb_s3_stage::Snapshot* output,uint32_t outputBytes) {
  if(!output || outputBytes!=sizeof(ldb_s3_stage::Snapshot))return 0;
  *output=ldb_s3_stage::snapshot();
  return output->version==3?1u:0u;
}
"""
    d=once(original_dev,
       '#include "d3d9_device.h"',
       '#include "d3d9_device.h"\n#include "s3_dxvk_stage_probe.h"')
    d=once(d,
      """      ldb_c62::Result* results,uint32_t* executed) {
    D3D9DeviceLock lock=LockDevice();
    for(uint32_t i=0;i<count;++i) {""",
      """      ldb_c62::Result* results,uint32_t* executed) {
    auto* s3=ldb_s3_stage::current();
    const auto s3WaitStart=s3?ldb_s3_stage::now():0;
    D3D9DeviceLock lock=LockDevice();
    const auto s3LockAcquired=s3?ldb_s3_stage::now():0;
    if(s3)s3->wait+=s3LockAcquired-s3WaitStart;
    for(uint32_t i=0;i<count;++i) {""")
    d=once(d,
      """      const HRESULT hr=C62LockBufferUnlocked(common,u.offset,u.length,
                                             &mapped,u.flags);
      if(FAILED(hr)||!mapped)""",
      """      const auto s3OneLockStart=s3?ldb_s3_stage::now():0;
      const HRESULT hr=C62LockBufferUnlocked(common,u.offset,u.length,
                                             &mapped,u.flags);
      if(s3) {
        s3->lock+=ldb_s3_stage::now()-s3OneLockStart;
        ++s3->lock_calls;
      }
      if(FAILED(hr)||!mapped)""")
    d=once(d,
      """      std::memcpy(mapped,u.data,u.length);
      const HRESULT unlocked=C62UnlockBufferUnlocked(common);""",
      """      const auto s3CopyStart=s3?ldb_s3_stage::now():0;
      std::memcpy(mapped,u.data,u.length);
      if(s3) {
        s3->copy+=ldb_s3_stage::now()-s3CopyStart;
        s3->copy_bytes+=u.length;
      }
      const auto s3UnlockStart=s3?ldb_s3_stage::now():0;
      const HRESULT unlocked=C62UnlockBufferUnlocked(common);
      if(s3) {
        s3->unlock+=ldb_s3_stage::now()-s3UnlockStart;
        ++s3->unlocks;
      }""")
    d=once(d,
      """        throw std::runtime_error("C62 original UnlockBuffer failed");
    }
  }

  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(""",
      """        throw std::runtime_error("C62 original UnlockBuffer failed");
    }
    // Lock-held body estimate; excludes LockDevice destructor/unwind.
    // Inclusive of each nested LockBuffer/memcpy/UnlockBuffer subphase.
    if(s3)s3->held+=ldb_s3_stage::now()-s3LockAcquired;
  }

  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(""")
    # Count real DXVK resource map modes, not guessed follow-up uploads.
    # C62 wrapped C62UnlockBufferUnlocked reuses the public source body;
    # the counters are within that body and only when a v5 Scope is active.
    d=once(d,
      """    if (pResource->DecrementLockCount() != 0)
      return D3D_OK;

    // Nothing else to do for directly mapped buffers.""",
      """    if (pResource->DecrementLockCount() != 0)
      return D3D_OK;

    // S3 v3: original DXVK map-mode branch, no behavior change.
    if(auto* s3=ldb_s3_stage::current()) {
      if(pResource->GetMapMode()==D3D9_COMMON_BUFFER_MAP_MODE_BUFFER)
        ++s3->buffer_mode_unlocks;
      else
        ++s3->nonbuffer_mode_unlocks;
    }
    // Nothing else to do for directly mapped buffers.""")
    d=once(d,
      """  HRESULT D3D9DeviceEx::FlushBuffer(
        D3D9CommonBuffer*       pResource) {
    // Wait until the amount of used staging memory""",
      """  HRESULT D3D9DeviceEx::FlushBuffer(
        D3D9CommonBuffer*       pResource) {
    if(auto* s3=ldb_s3_stage::current())
      ++s3->flush_buffer_calls;
    // Wait until the amount of used staging memory""")
    d=once(d,
      """    D3D9BufferSlice slice = AllocStagingBuffer(range.max - range.min);
    void* srcData = reinterpret_cast<uint8_t*>(srcSlice->mapPtr()) + range.min;
    memcpy(slice.mapPtr, srcData, range.max - range.min);""",
      """    D3D9BufferSlice slice = AllocStagingBuffer(range.max - range.min);
    if(auto* s3=ldb_s3_stage::current()) {
      ++s3->staging_alloc_calls;
      s3->staging_alloc_bytes+=range.max-range.min;
    }
    void* srcData = reinterpret_cast<uint8_t*>(srcSlice->mapPtr()) + range.min;
    memcpy(slice.mapPtr, srcData, range.max - range.min);
    if(auto* s3=ldb_s3_stage::current()) {
      ++s3->staging_copy_calls;
      s3->staging_copy_bytes+=range.max-range.min;
    }""")
    d=once(d,
      """    pResource->DirtyRange().Clear();
    TrackBufferMappingBufferSequenceNumber(pResource);""",
      """    if(auto* s3=ldb_s3_stage::current())
      ++s3->staging_emit_cs_calls;
    pResource->DirtyRange().Clear();
    TrackBufferMappingBufferSequenceNumber(pResource);""")
    header=base/"s3_dxvk_stage_probe.h"
    if header.exists():raise RuntimeError("S3 repeated stage header overlay")
    shutil.copyfile(SRC/header.name,header)
    receiver.write_text(r,encoding="utf-8",newline="\n")
    device.write_text(d,encoding="utf-8",newline="\n")
    report={"candidate":"S3-STAGE-PROBE","plan_version":"2.0",
            "public_dxvk":PIN,"default_enabled":False,
            "probe_flag":"LDB_S3_DXVK_STAGE_PROBE=1",
            "export":"LdbDxvkS3ReadStageStats",
            "independent_v5_abi":True,
            "no_host_or_client_changes":True,
            "read_only":True,
            "known_unmeasured":["host_lookups","host_stage_copy",
                                "gpu_execution","vulkan_queue_completion",
                                "present","thread_contention_outside_device_lock"],
            "files":{}}
    for filename,old,new in ((receiver,original,r),(device,original_dev,d)):
        report["files"][filename.name]={
          "before":hashlib.sha256(old.encode()).hexdigest(),
          "after":hashlib.sha256(new.encode()).hexdigest()}
    report["files"][header.name]={"sha256":hashlib.sha256(header.read_bytes()).hexdigest()}
    print("S3_DXVK_ACTUAL_RECEIVER_STAGES_SOURCE_LOCKED_PASS")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--manifest",required=True,type=Path)
    a=p.parse_args()
    out=apply(a.dxvk.resolve())
    a.manifest.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")

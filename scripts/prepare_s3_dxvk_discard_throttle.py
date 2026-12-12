#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3: source-locked genuine x64 DXVK v5 DISCARD memory throttle/fence readout.

Applies ONLY after pinned C45/C48/C50/C51/C62 public DXVK overlays.
Original D3D9 Buffer, Lock, Throttle, Wait and v5 execution semantics are
preserved. Probe default OFF, independent stats export, no v5 ABI change.
No L4D2-specific game source, shared Host/Client or IPC modifications.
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

def once(data,old,new):
    occurrences=data.count(old)
    if occurrences!=1:
        raise RuntimeError(f"S3 throttle source anchor drift n={occurrences}: {old[:90]!r}")
    return data.replace(old,new,1)

def apply(dxvk:Path):
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if rev!=PIN:raise RuntimeError("S3 throttle only supports pinned public DXVK")
    base=dxvk/"src/d3d9"
    rc=base/"c62_dxvk_buffer_upload_receiver.cpp"
    dev=base/"d3d9_device.cpp"
    source=(SRC/"c62_dxvk_buffer_upload_receiver.cpp").read_text(encoding="utf-8")
    original=rc.read_text(encoding="utf-8")
    if original!=source:
        raise RuntimeError("S3 throttle refuses premodified C62 receiver; no stacked caches")
    original_dev=dev.read_text(encoding="utf-8")
    if original_dev.count("C62ApplyNativeBufferUploads")!=1:
        raise RuntimeError("S3 throttle requires original C62 DXVK v5 implementation")
    # M78 is grounded in the main M77 receiver, not S3's isolated C72
    # validation-cache prototype. Do NOT silently introduce C72 while
    # measuring the same game workload or changing the v5 operation count.
    r=once(original,
        '#include "c62_upload_receiver.h"',
        '#include "c62_upload_receiver.h"\n'
        '#include "s3_dxvk_discard_throttle_probe.h"')
    r=once(r,
        """  if(executed)*executed=0;
  if(!device||!object||!updates||!count||count>MaxUpdates||""",
        """  ldb_s3_throttle::V5Scope s3ThrottleScope;
  if(executed)*executed=0;
  if(!device||!object||!updates||!count||count>MaxUpdates||""")
    d=once(original_dev,
        '#include "d3d9_device.h"',
        '#include "d3d9_device.h"\n#include "s3_dxvk_discard_throttle_probe.h"')
    # In original unlocked LockBuffer DISCARD path, account full resource
    # desc.Size exactly when the original implementation does. Do not
    # change DISCARD flags, data pointer, mapping slice or native lock.
    d=once(d,
      """      m_discardMemoryCounter += desc.Size;
      ThrottleAllocation();""",
      """      m_discardMemoryCounter += desc.Size;
      if(ldb_s3_throttle::inV5()) {
        ldb_s3_throttle::add(ldb_s3_throttle::counters().discard_calls);
        ldb_s3_throttle::add(
          ldb_s3_throttle::counters().discard_buffer_bytes,desc.Size);
      }
      ThrottleAllocation();""")
    d=once(d,
      """    VkDeviceSize stagingBufferAllocated = stats.allocatedTotal;

    if (stagingBufferAllocated > m_stagingMemorySignaled + MaxMemoryPerSubmission) {""",
      """    VkDeviceSize stagingBufferAllocated = stats.allocatedTotal;
    const bool s3Throttle=ldb_s3_throttle::inV5();
    if(s3Throttle) {
      ldb_s3_throttle::add(ldb_s3_throttle::counters().throttle_calls);
      ldb_s3_throttle::updateMax(
        ldb_s3_throttle::counters().peak_allocated_including_discard_bytes,
        uint64_t(stagingBufferAllocated));
    }

    if (stagingBufferAllocated > m_stagingMemorySignaled + MaxMemoryPerSubmission) {""")
    d=once(d,
      """      if (stagingBufferAllocated <= m_stagingMemorySignaled + MaxMemoryInFlight)
        ConsiderFlush(GpuFlushType::ImplicitSynchronization);
      else
        ExecuteFlush(false);""",
      """      if (stagingBufferAllocated <= m_stagingMemorySignaled + MaxMemoryInFlight) {
        if(s3Throttle)
          ldb_s3_throttle::add(ldb_s3_throttle::counters().soft_flush_requests);
        ConsiderFlush(GpuFlushType::ImplicitSynchronization);
      } else {
        if(s3Throttle)
          ldb_s3_throttle::add(ldb_s3_throttle::counters().hard_execute_flush_calls);
        const auto start=s3Throttle?ldb_s3_throttle::now():0;
        ExecuteFlush(false);
        if(s3Throttle)
          ldb_s3_throttle::add(
            ldb_s3_throttle::counters().hard_execute_flush_qpc,
            ldb_s3_throttle::now()-start);
      }""")
    d=once(d,
      """    if (stagingBufferAllocated > MaxMemoryInFlight)
      m_dxvkDevice->waitForFence(*m_stagingBufferFence, stagingBufferAllocated - MaxMemoryInFlight);""",
      """    if (stagingBufferAllocated > MaxMemoryInFlight) {
      if(s3Throttle)
        ldb_s3_throttle::add(ldb_s3_throttle::counters().fence_wait_calls);
      const auto start=s3Throttle?ldb_s3_throttle::now():0;
      m_dxvkDevice->waitForFence(*m_stagingBufferFence,
                                 stagingBufferAllocated - MaxMemoryInFlight);
      if(s3Throttle)
        ldb_s3_throttle::add(ldb_s3_throttle::counters().fence_wait_qpc,
                             ldb_s3_throttle::now()-start);
    }""")
    d += """
// S3 diagnostic export is fully independent from the existing v3/v4/v5
// D3D9/Bridge receiver versioned ABIs. Snapshot is read-only.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkS3ThrottleStatsV1(
    ldb_s3_throttle::Snapshot* output,uint32_t bytes) {
  if(!output || bytes!=sizeof(ldb_s3_throttle::Snapshot))return 0;
  *output=ldb_s3_throttle::snapshot();
  return output->version==1?1u:0u;
}
"""
    header=base/"s3_dxvk_discard_throttle_probe.h"
    if header.exists():
        raise RuntimeError("S3 throttle duplicate receiver header overlay")
    shutil.copyfile(SRC/header.name,header)
    rc.write_text(r,encoding="utf-8",newline="\n")
    dev.write_text(d,encoding="utf-8",newline="\n")
    record={"candidate":"S3-DISCARD-THROTTLE","public_dxvk_sha":PIN,
            "plan_version":"2.0","default_enabled":False,
            "flag":"LDB_S3_DXVK_DISCARD_THROTTLE=1",
            "independent_v5_abi":True,"semantics_changed":False,
            "no_client_host_or_wire":True,"scope":"x64 DXVK per-v5 synchronous CPU",
            "cannot_measure":["GPU completed","Present displayed","L4D2 gameplay P99",
                               "Host staging copy","actual hardware driver long frames"],
            "files":{}}
    for name,before,after in ((rc,original,r),(dev,original_dev,d)):
        record["files"][name.name]={
            "before":hashlib.sha256(before.encode()).hexdigest(),
            "after":hashlib.sha256(after.encode()).hexdigest()}
    record["files"][header.name]={"sha256":hashlib.sha256(header.read_bytes()).hexdigest()}
    print("S3_REAL_DXVK_DISC_ALLOC_THROTTLE_SOURCE_LOCKED_PASS")
    return record

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    result=apply(a.dxvk.resolve())
    a.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

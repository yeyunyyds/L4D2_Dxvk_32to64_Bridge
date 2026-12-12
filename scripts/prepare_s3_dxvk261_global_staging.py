#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict unmodified official DXVK v2.6.1 x64 staging/DISCARD observer overlay.

NOT a port of pre-2.6.1 30/90MiB m_discardMemoryCounter/ThrottleAllocation.
Official v2.6.1 has independent WaitStagingBuffer (4MiB blocks, 16 blocks
in-flight x64), and mapping DiscardMapSlice is not equivalent to staging.

This script runs only on official clean DXVK commit, refuses any source
drift, preserves all original Wait/Lock/Copy/synchronization statements,
and adds one opt-in x64 D3D9 side-channel export. No Host, Client or IPC.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk261/s3_dxvk261_global_staging.h"
EXPORT="LdbDxvkS3StagingV261StatsV1"

def one(s,old,new):
    n=s.count(old)
    if n!=1:
        raise RuntimeError(f"S3 2.6.1 original source anchor drift count={n}: {old[:125]!r}")
    return s.replace(old,new,1)

def git(dxvk,*args):
    return subprocess.check_output(
        ["git",*args],cwd=dxvk,text=True,stderr=subprocess.PIPE).strip()

def patch(dxvk:Path,check_only:bool=False,
          s1_c62_manifest:Path|None=None,s1_m79_manifest:Path|None=None):
    if git(dxvk,"rev-parse","HEAD")!=PIN:
        raise RuntimeError("S3 2.6.1 observer rejects wrong DXVK commit")
    # Default remains STRICT pristine upstream. A composed S1 tree may only
    # pass when M supplies the exact verified C62 and M79 overlay manifests,
    # and its complete original device.cpp bytes equal the attested C62 result.
    composed=(s1_c62_manifest is not None or s1_m79_manifest is not None)
    if composed and not (s1_c62_manifest and s1_m79_manifest):
        raise RuntimeError("S3 composed S1 needs both original stage manifests")
    if not composed and git(dxvk,"status","--porcelain","--","src/d3d9/d3d9_device.cpp"):
        raise RuntimeError("S3 2.6.1 refuses dirty original D3D9 device")
    device=dxvk/"src/d3d9/d3d9_device.cpp"
    head=dxvk/"src/d3d9"/HEADER.name
    old=device.read_text(encoding="utf-8")
    if composed:
        c62=json.loads(s1_c62_manifest.read_text(encoding="utf-8"))
        m79=json.loads(s1_m79_manifest.read_text(encoding="utf-8"))
        if c62.get("upstream")!=PIN or c62.get("candidate")!="C62" or c62.get("abi")!=5:
            raise RuntimeError("S3 S1 C62 manifest wrong upstream/ABI")
        if m79.get("upstream")!=PIN or m79.get("schema")!="ldb.s1.dxvk261.m79-port.v1":
            raise RuntimeError("S3 S1 M79 source manifest wrong source identity")
        expected=(c62.get("files") or {}).get("d3d9_device.cpp",{}).get("after")
        if not expected or hashlib.sha256(old.encode()).hexdigest()!=expected:
            raise RuntimeError("S3 composed S1 receiver exact source SHA mismatch")
        if ("C62LockBufferUnlocked" not in old or
            "C62ApplyNativeBufferUploads" not in old or
            "C51ApplyNativeResourceDrawBatch" not in old):
            raise RuntimeError("S3 composed expected S1 device v5 and C62 missing")
        # Verify all actual M79 source files, not just the manifest label.
        for name,entry in (m79.get("files") or {}).items():
            if name.endswith(".cpp") or name.endswith(".h"):
                hits=[dxvk/"src/dxvk"/name,dxvk/"src/d3d9"/name]
                matches=[p for p in hits if p.is_file()]
                if len(matches)!=1: raise RuntimeError("S3 M79 source missing "+name)
                if hashlib.sha256(matches[0].read_bytes()).hexdigest()!=(
                        entry.get("after") or entry.get("sha256")):
                    raise RuntimeError("S3 M79 source identity differs "+name)
    if head.exists() or EXPORT in old:
        raise RuntimeError("S3 v2.6.1 observer already applied")
    if "m_discardMemoryCounter" in old or "ThrottleAllocation()" in old:
        raise RuntimeError("S3 official v2.6.1 unexpectedly has obsolete allocator")
    if old.count("WaitStagingBuffer();")!=2:
        raise RuntimeError("S3 original v2.6.1 WaitStagingBuffer call path drift")
    if "StagingBufferSize = 4ull << 20" not in (
        dxvk/"src/d3d9/d3d9_device.h").read_text(encoding="utf-8"):
        raise RuntimeError("S3 original official 2.6.1 4MiB staging block changed")
    if not HEADER.is_file():
        raise RuntimeError("S3 global staging own source header missing")

    out=one(old,'#include "d3d9_device.h"',
            '#include "d3d9_device.h"\n#include "s3_dxvk261_global_staging.h"')
    out=one(out,
        """    result.slice = m_stagingBuffer.alloc(size);
    result.mapPtr = result.slice.mapPtr(0);""",
        """    result.slice = m_stagingBuffer.alloc(size);
    // Requested logical upload bytes, not the physical Vulkan allocation
    // nor the whole D3D9 buffer; never report this as completed GPU work.
    ldb_s3_261::recordOriginalStagingRequest(uint64_t(size));
    result.mapPtr = result.slice.mapPtr(0);""")
    out=one(out,
        """    VkDeviceSize stagingBufferAllocated = m_stagingBuffer.getStatistics().allocatedTotal;

    if (stagingBufferAllocated > m_stagingMemorySignaled + MaxStagingMemoryPerSubmission) {""",
        """    VkDeviceSize stagingBufferAllocated = m_stagingBuffer.getStatistics().allocatedTotal;
    ldb_s3_261::recordWaitCheck(uint64_t(stagingBufferAllocated));

    if (stagingBufferAllocated > m_stagingMemorySignaled + MaxStagingMemoryPerSubmission) {""")
    out=one(out,
        """        ? GpuFlushType::ImplicitSynchronization
        : GpuFlushType::ExplicitFlush;

      ConsiderFlush(flushType);""",
        """        ? GpuFlushType::ImplicitSynchronization
        : GpuFlushType::ExplicitFlush;

      // Count only the original flush REQUEST type; ConsiderFlush can
      // still decide not to submit. No extra CS operation is introduced.
      ldb_s3_261::recordFlushRequest(flushType==GpuFlushType::ExplicitFlush);
      ConsiderFlush(flushType);""")
    out=one(out,
        """    if (stagingBufferAllocated > MaxStagingMemoryInFlight)
      m_dxvkDevice->waitForFence(*m_stagingBufferFence, stagingBufferAllocated - MaxStagingMemoryInFlight);""",
        """    if (stagingBufferAllocated > MaxStagingMemoryInFlight) {
      const bool s3On=ldb_s3_261::enabled();
      const uint64_t s3Start=s3On?ldb_s3_261::now():0;
      m_dxvkDevice->waitForFence(*m_stagingBufferFence, stagingBufferAllocated - MaxStagingMemoryInFlight);
      if(s3On) ldb_s3_261::recordFenceWait(ldb_s3_261::now()-s3Start);
    }""")
    out=one(out,
        """      auto bufferSlice = pResource->DiscardMapSlice();
      data = reinterpret_cast<uint8_t*>(bufferSlice->mapPtr());""",
        """      auto bufferSlice = pResource->DiscardMapSlice();
      // Effective ORIGINAL post-D3D9-flags mapping-discard, all routes.
      // Resource descriptor bytes != charged staging bytes in 2.6.1.
      ldb_s3_261::recordOriginalDiscard(uint64_t(desc.Size));
      data = reinterpret_cast<uint8_t*>(bufferSlice->mapPtr());""")
    # Both public D3D9 call paths, not only an optional custom C62 v5
    # receiver. No changes to original function signature or call order.
    out=one(out,
        """  void D3D9DeviceEx::UpdateTextureFromBuffer(
    D3D9CommonTexture* pDestTexture,
    D3D9CommonTexture* pSrcTexture,
    UINT DestSubresource,
    UINT SrcSubresource,
    VkOffset3D SrcOffset,
    VkExtent3D SrcExtent,
    VkOffset3D DestOffset) {
    // Wait until the amount of used staging memory is under a certain threshold to avoid using
    // too much memory and even more so to avoid using too much address space.
    WaitStagingBuffer();""",
        """  void D3D9DeviceEx::UpdateTextureFromBuffer(
    D3D9CommonTexture* pDestTexture,
    D3D9CommonTexture* pSrcTexture,
    UINT DestSubresource,
    UINT SrcSubresource,
    VkOffset3D SrcOffset,
    VkExtent3D SrcExtent,
    VkOffset3D DestOffset) {
    // Original texture path. This does not imply a v5 receiver route.
    {
      ldb_s3_261::ScopedOrigin s3Origin(ldb_s3_261::Texture);
      WaitStagingBuffer();
    }""")
    out=one(out,
        """  HRESULT D3D9DeviceEx::FlushBuffer(
        D3D9CommonBuffer*       pResource) {
    // Wait until the amount of used staging memory is under a certain threshold to avoid using
    // too much memory and even more so to avoid using too much address space.
    WaitStagingBuffer();""",
        """  HRESULT D3D9DeviceEx::FlushBuffer(
        D3D9CommonBuffer*       pResource) {
    // Original buffer backed-map path, not necessarily any C62 receiver.
    {
      ldb_s3_261::ScopedOrigin s3Origin(ldb_s3_261::Buffer);
      WaitStagingBuffer();
    }""")
    out += """
// S3 official v2.6.1, independent and optional, read-only x64 diagnostic.
// No v3/v4/v5 custom receiver or x86 wire capability exported here.
extern "C" __declspec(dllexport)
uint32_t __cdecl LdbDxvkS3StagingV261StatsV1(
    ldb_s3_261::Snapshot* out,uint32_t bytes) {
  if(!out || bytes!=sizeof(ldb_s3_261::Snapshot))return 0u;
  *out=ldb_s3_261::snapshot();
  return out->version==ldb_s3_261::Schema?1u:0u;
}
"""
    if out.count("WaitStagingBuffer();")!=2:
        raise RuntimeError("S3 2.6.1 route overlay accidentally changed actual Wait calls")
    if out.count("m_dxvkDevice->waitForFence(")!=old.count("m_dxvkDevice->waitForFence("):
        raise RuntimeError("S3 2.6.1 overlay changed original Vulkan wait call count")
    manifest={
      "name":"S3 official DXVK2.6.1 all-path staging observer",
      "plan":"Remote-DXVK 2.0","old_source_compatible":False,
      "public_upstream_commit":PIN,
      "upstream_sha256":hashlib.sha256(old.encode()).hexdigest(),
      "overlay_sha256":hashlib.sha256(out.encode()).hexdigest(),
      "header_sha256":hashlib.sha256(HEADER.read_bytes()).hexdigest(),
      "export":EXPORT,"enabled_env":"LDB_S3_DXVK261_OBSERVER=1",
      "default_enabled":False,
      "official_261_max_x64_staging_mib":64,
      "official_261_eager_flush_mib":64/3,
      "unchanged_original_vulkan_waits":True,
      "actual_waitroute_coverage":"public native D3D9 buffer/texture; not just C62",
      "logical_discard_not_counted_as_staging":True,
      "existing_receiver_abi_untouched":True,
      "composed_after_attested_s1_c62_m79":bool(composed),
      "s1_composed_device_sha256_before":hashlib.sha256(old.encode()).hexdigest()
          if composed else None,
      "dxvk_build_or_pixel_verified":False,
      "real_game_performance_measured":None,
    }
    if not check_only:
        shutil.copyfile(HEADER,head)
        device.write_text(out,encoding="utf-8",newline="\n")
    print("S3_OFFICIAL_DXVK261_ORIGINAL_STAGING_PATH_SOURCE_LOCKED_PASS")
    return manifest

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--dxvk",required=True,type=Path)
    parser.add_argument("--manifest",required=True,type=Path)
    parser.add_argument("--check-only",action="store_true")
    parser.add_argument("--s1-c62-manifest",type=Path)
    parser.add_argument("--s1-m79-manifest",type=Path)
    args=parser.parse_args()
    result=patch(args.dxvk.resolve(),args.check_only,
                 args.s1_c62_manifest,args.s1_m79_manifest)
    args.manifest.parent.mkdir(parents=True,exist_ok=True)
    args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

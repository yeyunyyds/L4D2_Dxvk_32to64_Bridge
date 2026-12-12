#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M79 source-locked x64 DXVK Buffer/Image null-allocation and lifetime guard.
Apply after all other DXVK source overlays; modifies only original DXVK
resource implementation files. Ordinary success path and v3/v4/v5 ABI intact.
"""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess
from prepare_c48_dxvk_single_lock import PIN

ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk-direct/m79_dxvk_oom_guard.h"
MARKER="LDB_M79_ALLOCATION_NULL"

def once(s,needle,replacement):
    if s.count(needle)!=1:
        raise RuntimeError("M79 exact-source drift count="+str(s.count(needle))+" "+needle[:90])
    return s.replace(needle,replacement,1)

def constructors(s,cls,expected):
    marker="    m_allocator->registerResource(this);"
    if s.count(marker)!=expected:
        raise RuntimeError("M79 "+cls+" resource registration source drift")
    start=s.index("  "+cls+"::"+cls+"(")
    stop=s.index("  "+cls+"::~"+cls+"(")
    segment=s[start:stop]
    # Each constructor's catch removes its raw-pointer registration when its
    # body throws. C++ automatically destroys already-constructed members;
    # the object's destructor itself is NOT called for a failed constructor.
    constructor_endings={
      "DxvkBuffer":[
        "    assignStorage(allocateStorage());",
        "    assignStorage(allocator.importBufferResource(info, allocationInfo, importInfo));"],
      "DxvkImage":[
        "    assignStorage(allocateStorage());",
        "    assignStorage(m_allocator->importImageResource(imageInfo, allocationInfo, imageHandle));"],
    }[cls]
    for ending in constructor_endings:
        old=ending+"\n  }"
        new=ending+"""
    } catch (...) {
      m_allocator->unregisterResource(this);
      throw;
    }
  }"""
        segment=once(segment,old,new)
    if segment.count(marker)!=expected:
        raise RuntimeError("M79 unexpected number of constructors")
    segment=segment.replace(marker,marker+"\n    try {")
    return s[:start]+segment+s[stop:]

def rewrite_buffer(old):
    s=once(old,'#include "dxvk_buffer.h"','#include "dxvk_buffer.h"\\n#include "../util/util_error.h"\\n#include "m79_dxvk_oom_guard.h"')
    s=constructors(s,"DxvkBuffer",2)
    signature="  Rc<DxvkResourceAllocation> DxvkBuffer::assignStorage(Rc<DxvkResourceAllocation>&& slice) {"
    s=once(s,signature,signature+"""
    // Fail atomically BEFORE moving the old storage or changing residency.
    // A null allocation must never turn into a near-null access violation.
    if (unlikely(ldb_m79::consumeBuffer()))
      slice = nullptr;
    if (unlikely(!slice)) {
      Logger::err(str::format("LDB_M79_ALLOCATION_NULL kind=buffer size=",
          m_info.size," usage=",m_info.usage," mem_flags=",m_properties));
      throw DxvkError("LDB M79: Buffer allocation failed");
    }""")
    s += """
#ifdef _WIN32
// Explicit one-shot research fault-injection entry; never automatically armed.
// No production environment toggle. 1=Buffer; 2=Image; others rejected.
extern "C" __declspec(dllexport) uint32_t __cdecl
LdbDxvkM79ArmNextAllocationNullV1(uint32_t kind) {
  if(kind==1u) { ldb_m79::nextBuffer().store(1u,std::memory_order_relaxed); return 1u; }
  if(kind==2u) { ldb_m79::nextImage().store(1u,std::memory_order_relaxed); return 1u; }
  return 0u;
}
#endif
"""
    if s.count("LDB_M79_ALLOCATION_NULL")!=1 or s.count("m_allocator->unregisterResource(this)")!=3:
        raise RuntimeError("M79 Buffer invariant failed")
    return s

def rewrite_image(old):
    s=once(old,'#include "dxvk_image.h"','#include "dxvk_image.h"\n#include "m79_dxvk_oom_guard.h"')
    s=constructors(s,"DxvkImage",2)
    signature="  Rc<DxvkResourceAllocation> DxvkImage::assignStorageWithUsage(\n          Rc<DxvkResourceAllocation>&& resource,\n    const DxvkImageUsageInfo&         usageInfo) {"
    s=once(s,signature,signature+"""
    // A failed image allocation must preserve the previous image/storage
    // state, not dereference a null Rc while mutating an existing texture.
    if (unlikely(ldb_m79::consumeImage()))
      resource = nullptr;
    if (unlikely(!resource)) {
      Logger::err(str::format("LDB_M79_ALLOCATION_NULL kind=image format=",
          m_info.format," extent=",m_info.extent.width,"x",
          m_info.extent.height,"x",m_info.extent.depth,
          " mem_flags=",m_memoryFlags));
      throw DxvkError("LDB M79: Image allocation failed");
    }""")
    if s.count("LDB_M79_ALLOCATION_NULL")!=1 or s.count("m_allocator->unregisterResource(this)")!=3:
        raise RuntimeError("M79 Image invariant failed")
    return s

def apply(dxvk:Path):
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if rev!=PIN: raise RuntimeError("M79 refuses unpinned DXVK source "+rev)
    root=dxvk/"src"/"dxvk"
    if not (dxvk/"src"/"d3d9"/"s1_v5_shader_receiver.cpp").is_file():
        raise RuntimeError("M79 requires the complete frozen S1-S3 receiver composition")
    dest=root/"m79_dxvk_oom_guard.h"
    if dest.exists(): raise RuntimeError("M79 duplicate guard")
    files={"dxvk_buffer.cpp":rewrite_buffer,"dxvk_image.cpp":rewrite_image}
    originals={name:(root/name).read_text(encoding="utf-8") for name in files}
    outputs={name:fn(originals[name]) for name,fn in files.items()}
    for name,content in outputs.items():
        if content==originals[name]: raise RuntimeError("M79 no-op "+name)
    shutil.copyfile(HEADER,dest)
    for name,content in outputs.items():
        (root/name).write_text(content,encoding="utf-8",newline="\n")
    manifest={
      "schema":"ldb.m79.dxvk.oom-guard.v1","dxvk_upstream_pin":PIN,
      "scope":"buffer+image allocation-null + constructor registration rollback",
      "s1_s2_s3_receiver_abi_unchanged":True,
      "normal_success_storage_behavior_unchanged":True,
      "explicit_test_only_injection_export":"LdbDxvkM79ArmNextAllocationNullV1",
      "gameplay_validated":False,
      "files":{name:{"before":hashlib.sha256(originals[name].encode()).hexdigest(),
                    "after":hashlib.sha256(outputs[name].encode()).hexdigest()}
               for name in files}
    }
    manifest["files"][dest.name]={"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()}
    print("M79_DXVK_OOM_GUARD_AND_REGISTER_ROLLBACK_SOURCE_PASS")
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    report=apply(a.dxvk.resolve())
    a.manifest.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":main()

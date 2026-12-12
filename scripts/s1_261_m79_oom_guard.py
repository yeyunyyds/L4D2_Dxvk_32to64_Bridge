#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Official DXVK v2.6.1 M79 research-only Buffer/Image OOM port.
Must run after C62 and S1-v5 source overlays, on a disposable checkout.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
from s1_261_c48 import PIN, once

ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT/"experiments/ipc-3.0/dxvk-direct/m79_dxvk_oom_guard.h"

def constructor_rollback(source, cls, endings):
    begin=source.index("  "+cls+"::"+cls+"(")
    end=source.index("  "+cls+"::~"+cls+"(",begin)
    fragment=source[begin:end]
    registration="    m_allocator->registerResource(this);"
    if fragment.count(registration)!=len(endings):
        raise RuntimeError(cls+" registration-count drift")
    for ending in endings:
        fragment=once(fragment,ending+"\n  }",ending+"""
    } catch (...) {
      m_allocator->unregisterResource(this);
      throw;
    }
  }""")
    fragment=fragment.replace(registration,registration+"\n    try {")
    if fragment.count("m_allocator->unregisterResource(this);")!=len(endings):
        raise RuntimeError(cls+" constructor catch coverage drift")
    return source[:begin]+fragment+source[end:]

def transform_buffer_header(src):
    # 2.6.1 implements assignStorage INLINE in dxvk_buffer.h.
    src=once(src,'#include "dxvk_memory.h"',
        '#include "dxvk_memory.h"\n#include "../util/util_error.h"\n#include "m79_dxvk_oom_guard.h"')
    anchor="""    Rc<DxvkResourceAllocation> assignStorage(Rc<DxvkResourceAllocation>&& slice) {
      Rc<DxvkResourceAllocation> result = std::move(m_storage);"""
    replacement="""    Rc<DxvkResourceAllocation> assignStorage(Rc<DxvkResourceAllocation>&& slice) {
      // Check before moving existing storage, including on relocation.
      if (unlikely(ldb_m79::consumeBuffer()))
        slice = nullptr;
      if (unlikely(!slice))
        throw DxvkError("LDB M79: Buffer allocation failed");
      Rc<DxvkResourceAllocation> result = std::move(m_storage);"""
    return once(src,anchor,replacement)

def transform_buffer_cpp(src):
    src=once(src,'#include "dxvk_buffer.h"',
        '#include "dxvk_buffer.h"\n#include "m79_dxvk_oom_guard.h"')
    src=constructor_rollback(src,"DxvkBuffer",[
        "    assignStorage(allocateStorage());",
        "    assignStorage(allocator.importBufferResource(info, allocationInfo, importInfo));"])
    # Only test fixture may explicitly arm one shot; never read an environment variable.
    src += """
#ifdef _WIN32
extern "C" __declspec(dllexport) uint32_t __cdecl
LdbDxvkM79ArmNextAllocationNullV1(uint32_t kind) {
  if (kind == 1u) {
    ldb_m79::nextBuffer().store(1u, std::memory_order_relaxed);
    return 1u;
  }
  if (kind == 2u) {
    ldb_m79::nextImage().store(1u, std::memory_order_relaxed);
    return 1u;
  }
  return 0u;
}
#endif
"""
    return src

def transform_image_cpp(src):
    src=once(src,'#include "dxvk_image.h"',
        '#include "dxvk_image.h"\n#include "../util/util_error.h"\n#include "m79_dxvk_oom_guard.h"')
    src=constructor_rollback(src,"DxvkImage",[
        "    assignStorage(allocateStorage());",
        "    assignStorage(m_allocator->importImageResource(imageInfo, allocationInfo, imageHandle));"])
    anchor="""    Rc<DxvkResourceAllocation> old = std::move(m_storage);"""
    replacement="""    // Fail before moving existing storage and mutating image view state.
    if (unlikely(ldb_m79::consumeImage()))
      resource = nullptr;
    if (unlikely(!resource))
      throw DxvkError("LDB M79: Image allocation failed");
    Rc<DxvkResourceAllocation> old = std::move(m_storage);"""
    return once(src,anchor,replacement)

def apply(dxvk):
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if revision!=PIN:
        raise RuntimeError("M79 refuses nonofficial DXVK source "+revision)
    base=dxvk/"src"
    d3d9=base/"d3d9"
    if not (d3d9/"c62_dxvk_buffer_upload_receiver.cpp").is_file():
        raise RuntimeError("M79 needs C62 real overlay")
    if not (d3d9/"s1_v5_shader_receiver.cpp").is_file():
        raise RuntimeError("M79 needs S1 v5 real overlay")
    dx=base/"dxvk"
    target=dx/"m79_dxvk_oom_guard.h"
    if target.exists():
        raise RuntimeError("M79 duplicate source injection")
    fn={
      "dxvk_buffer.h":transform_buffer_header,
      "dxvk_buffer.cpp":transform_buffer_cpp,
      "dxvk_image.cpp":transform_image_cpp,
    }
    original={name:(dx/name).read_text(encoding="utf-8") for name in fn}
    # Validate every anchor and complete construction before writing any files.
    rewritten={name:transform(original[name]) for name,transform in fn.items()}
    assert all(rewritten[n]!=original[n] for n in fn)
    if not HEADER.is_file():
        raise RuntimeError("M79 bounded injection header unavailable")
    evidence={"schema":"ldb.s1.dxvk261.m79-port.v1","upstream":PIN,
              "research_only":True,"gameplay_validated":False,
              "real_binary_built":False,"actual_oom_recovery_tested":False,
              "files":{}}
    for name in fn:
        evidence["files"][name]={"before":hashlib.sha256(original[name].encode()).hexdigest(),
                                  "after":hashlib.sha256(rewritten[name].encode()).hexdigest()}
    for name in fn:
        (dx/name).write_text(rewritten[name],encoding="utf-8",newline="\n")
    shutil.copyfile(HEADER,target)
    evidence["files"][target.name]={"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}
    print("S1_OFFICIAL_DXVK261_M79_OOM_SOURCE_OVERLAY_PASS (not compiled)")
    return evidence

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--manifest",required=True,type=Path)
    a=p.parse_args()
    report=apply(a.dxvk.resolve())
    a.manifest.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()

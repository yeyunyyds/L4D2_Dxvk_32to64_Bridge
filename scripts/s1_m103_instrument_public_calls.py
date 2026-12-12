#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""OPTIONAL DIAGNOSTIC BUILD ONLY: actual public D3D9 method entry counters.

Do not enable this instrumented DXVK binary for the paired cost run: even
disabled probes add per-public-wrapper overhead and contaminate QPC ratios.
The original experiment's source-only/fps behavior remains default OFF.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
PUBLIC=("SetStreamSource","SetIndices","SetTexture",
        "SetVertexShaderConstantF","SetPixelShaderConstantF",
        "DrawIndexedPrimitive")
GUARD=r"""
  // M103 S1 *diagnostic only*, compiled only in isolated trace CI. No game.
  std::atomic<uint32_t> g_m103TraceEnabled{0};
  std::array<std::atomic<uint64_t>,6> g_m103TraceCount{};
  extern "C" __declspec(dllexport) uint32_t __cdecl
  LdbDxvkM103PublicD3D9CallTraceV1(uint32_t operation,
                                   uint64_t* values,uint32_t slots) {
    if(!values||slots!=6u)return 0xffffffffu;
    if(operation==1u) {
      g_m103TraceEnabled.store(0u,std::memory_order_release);
      for(auto& x:g_m103TraceCount)x.store(0u,std::memory_order_relaxed);
      g_m103TraceEnabled.store(1u,std::memory_order_release);
      return 1u;
    }
    if(operation==2u)
      g_m103TraceEnabled.store(0u,std::memory_order_release);
    if(operation!=0u&&operation!=2u)return 0xffffffffu;
    for(uint32_t i=0;i<6;++i)
      values[i]=g_m103TraceCount[i].load(std::memory_order_relaxed);
    return g_m103TraceEnabled.load(std::memory_order_acquire);
  }
"""

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--dxvk",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    o=a.parse_args()
    dxvk=o.dxvk.resolve()
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,
                                     text=True).strip()
    if revision!=PIN:
        raise RuntimeError("M103 trace refuses non-official DXVK v2.6.1")
    d=dxvk/"src/d3d9"
    original=(d/"d3d9_device.cpp").read_text(encoding="utf-8")
    rec=(d/"m103_dxvk_receiver.cpp").read_text(encoding="utf-8")
    if "M103ApplyPrivateDecoded" not in original or (
       "LdbDxvkM103PrivateExecutorControlV1" not in rec):
        raise RuntimeError("M103 trace needs actual internal receiver source")
    if original.count("namespace dxvk {")!=1:
        raise RuntimeError("Unexpected DXVK source namespace")
    updated=original.replace("#include <algorithm>",
        "#include <atomic>\n#include <array>\n#include <algorithm>",1)
    updated=updated.replace("namespace dxvk {","namespace dxvk {"+GUARD,1)
    report={}
    for i,method in enumerate(PUBLIC):
        pat=(r"(  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::"+
             re.escape(method)+r"\([^)]*\) \{\n)")
        hits=list(re.finditer(pat,updated))
        if len(hits)!=1:
            raise RuntimeError(f"public wrapper anchor {method}: {len(hits)}")
        marker=(f"    if(g_m103TraceEnabled.load(std::memory_order_relaxed))\n"
                f"      g_m103TraceCount[{i}].fetch_add(1u,std::memory_order_relaxed);\n")
        match=hits[0]
        updated=updated[:match.end()]+marker+updated[match.end():]
        report[method]={"counter_id":i,"public_source_occurrences":1}
    (d/"d3d9_device.cpp").write_text(updated,encoding="utf-8",newline="\n")
    receipt={"schema":"ldb.s1.m103.instrumented-public-calls.v1",
             "official_dxvk":PIN,"M100_wire_changed":False,
             "m105_uid_v2_changed":False,"private_executor_changed":False,
             "diagnostic_build_only":True,"enable_default":False,
             "measure_cost_with_this_binary":False,
             "counters":report,
             "device_cpp_before_sha256":hashlib.sha256(original.encode()).hexdigest(),
             "device_cpp_after_sha256":hashlib.sha256(updated.encode()).hexdigest()}
    o.out.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S1_M103_SIX_REAL_D3D9_PUBLIC_CALL_WRAPPER_TRACE_INSTALLED")

if __name__=="__main__":
    main()

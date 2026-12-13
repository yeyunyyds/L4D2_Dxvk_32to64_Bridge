#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M103 PRIVATE DXVK261 receiver, independent from M105 public-setter baseline.

Only after official pinned S1 C45-C62/M79 and M103 V2 overlays.
Does not alter the unique M100 v1 wire, M105 V2 ABI, or public D3D9 methods.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"
WIRE_SHA="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff"

def once(source, old, new):
    if source.count(old)!=1:
        raise RuntimeError("M103 private DXVK261 exact-source drift: "+old[:100])
    return source.replace(old,new,1)

# All the below methods are existing C50/C51/C61 private/extracted DXVK
# implementation bodies, preserving their original state tracking / CS logic.
# The M100 DecodedBatch is already fully validated; no re-decoding here.
IMPL=r"""
  ldb_m100::Delivery D3D9DeviceEx::M103ApplyPrivateDecoded(
      const ldb_m100::DecodedBatch& decoded,
      IUnknown* const* pinned,
      const int32_t* pinIndex,
      ldb_s1m103::RecordResult* results,
      uint32_t* executed) {
    if(!results||!executed||!pinned||!pinIndex||!decoded.count||
       decoded.count>ldb_m100::MaxRecords)
      return ldb_m100::Delivery::PreflightRejectedNoEffects;
    // A single original DXVK frontend device lock. Calling these unlocked
    // original device bodies keeps state-dirty semantics & CS order identical.
    D3D9DeviceLock lock=LockDevice();
    for(uint32_t i=0;i<decoded.count;++i) {
      const auto& record=decoded.records[i];
      HRESULT hr=D3DERR_INVALIDCALL;
      switch(record.opcode) {
        case ldb_m100::Opcode::BindVB: {
          ldb_m100::BindVB in{};
          std::memcpy(&in,record.payload,sizeof(in));
          if(pinIndex[i]<0)return ldb_m100::Delivery::PartialExecutionStopNoReplay;
          hr=C51SetStreamSourceUnlocked(in.stream,
              static_cast<IDirect3DVertexBuffer9*>(pinned[pinIndex[i]]),
              in.offset,in.stride);
          break;
        }
        case ldb_m100::Opcode::BindIB: {
          if(pinIndex[i]<0)return ldb_m100::Delivery::PartialExecutionStopNoReplay;
          hr=C51SetIndicesUnlocked(
              static_cast<IDirect3DIndexBuffer9*>(pinned[pinIndex[i]]));
          break;
        }
        case ldb_m100::Opcode::BindTexture: {
          ldb_m100::BindTexture in{};
          std::memcpy(&in,record.payload,sizeof(in));
          if(pinIndex[i]<0)return ldb_m100::Delivery::PartialExecutionStopNoReplay;
          hr=D3D_OK;
          if(!InvalidSampler(in.stage))
            hr=C61SetStateTextureUnlocked(RemapSamplerState(in.stage),
                static_cast<IDirect3DBaseTexture9*>(pinned[pinIndex[i]]));
          break;
        }
        case ldb_m100::Opcode::SetVSFloat:
        case ldb_m100::Opcode::SetPSFloat: {
          ldb_m100::FloatRange range{};
          std::memcpy(&range,record.payload,sizeof(range));
          float values[4*16]{};
          std::memcpy(values,record.payload+sizeof(range),
                      size_t(range.registerCount)*sizeof(float)*4);
          if(record.opcode==ldb_m100::Opcode::SetVSFloat)
            hr=SetShaderConstants<DxsoProgramTypes::VertexShader,
                D3D9ConstantType::Float>(
                    range.startRegister,values,range.registerCount);
          else
            hr=SetShaderConstants<DxsoProgramTypes::PixelShader,
                D3D9ConstantType::Float>(
                    range.startRegister,values,range.registerCount);
          break;
        }
        case ldb_m100::Opcode::DrawIndexed: {
          ldb_m100::DrawIndexed in{};
          std::memcpy(&in,record.payload,sizeof(in));
          hr=C50DrawIndexedPrimitiveUnlocked(
              static_cast<D3DPRIMITIVETYPE>(in.primitiveType),
              in.baseVertex,in.minVertex,in.numVertices,
              in.startIndex,in.primitiveCount);
          break;
        }
        default:
          return ldb_m100::Delivery::PartialExecutionStopNoReplay;
      }
      results[i].uid=record.uid;
      results[i].hresult=static_cast<uint32_t>(hr);
      if(FAILED(hr))
        return hr==D3DERR_DEVICELOST?ldb_m100::Delivery::DeviceLost:
               ldb_m100::Delivery::PartialExecutionStopNoReplay;
      *executed=i+1;
    }
    return ldb_m100::Delivery::Accepted;
  }

"""

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument("--dxvk",type=Path,required=True)
    arg.add_argument("--manifest",type=Path,required=True)
    a=arg.parse_args()
    root=a.dxvk.resolve()
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    if rev!=PIN:
        raise RuntimeError("M103 private requires exact official DXVK 2.6.1")
    base=root/"src"/"d3d9"
    paths={x:base/x for x in ("d3d9_device.h","d3d9_device.cpp","m103_dxvk_receiver.cpp","m100_contract.h")}
    before={k:v.read_text(encoding="utf-8") for k,v in paths.items()}
    wire=before["m100_contract.h"].encode("utf-8")
    if hashlib.sha256(wire).hexdigest()!=WIRE_SHA:
        raise RuntimeError("M103 private original M100 header hash mismatch")
    if "LdbDxvkM105QueryDirectSpanReceiverV2" not in before["m103_dxvk_receiver.cpp"]:
        raise RuntimeError("M103 private requires M105 strict v2 UID oracle")
    h=once(before["d3d9_device.h"],
        '#include "s1_v5_shader_receiver.h"',
        '#include "s1_v5_shader_receiver.h"\n#include "m103_dxvk_receiver.h"')
    anchor="""    void S1ApplyNativeShaderTextureDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_s1v5::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    h=once(h,anchor,anchor+"""
    ldb_m100::Delivery M103ApplyPrivateDecoded(
        const ldb_m100::DecodedBatch& decoded,IUnknown* const* pins,
        const int32_t* pinIndex,ldb_s1m103::RecordResult* results,
        uint32_t* executed);""")
    c=once(before["d3d9_device.cpp"],
        "  void D3D9DeviceEx::C61ApplyNativeTextureDrawBatch(",
        IMPL+"  void D3D9DeviceEx::C61ApplyNativeTextureDrawBatch(")
    updates={"d3d9_device.h":h,"d3d9_device.cpp":c}
    for name,content in updates.items():
        paths[name].write_text(content,encoding="utf-8",newline="\n")
    receipt={"schema":"ldb.s1.m103.private-dxvk.v1","upstream":PIN,
       "m100_wire_sha":WIRE_SHA,"private_path_default_enabled":False,
       "host_changed":False,"m100_wire_changed":False,
       "m105_uid_v2_abi_changed":False,
       "public_d3d9_setdraw_calls_in_private_impl":0,
       "private_frontend_lock_per_block":1,
       "single_original_wire_decode":True,
       "files":{k:{"before":hashlib.sha256(before[k].encode()).hexdigest(),
                   "after":hashlib.sha256(content.encode()).hexdigest()}
               for k,content in updates.items()}}
    a.manifest.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("S1_M103_PRIVATE_DXVK261_SINGLE_LOCK_INTERNAL_APPLY_OVERLAY_PASS")

if __name__=="__main__":
    main()

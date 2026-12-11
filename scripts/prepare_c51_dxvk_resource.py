#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C51: extract original DXVK resource-bind bodies and run them in C50
state->resource->Draw under one frontend lock. Pinned disposable DXVK only.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess
from prepare_c48_dxvk_single_lock import PIN,once

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
OPERATIONS=(
    ("SetStreamSource","IDirect3DVertexBuffer9* pStreamData",
     "UINT                    StreamNumber,\n          IDirect3DVertexBuffer9* pStreamData,\n          UINT                    OffsetInBytes,\n          UINT                    Stride",
     "StreamNumber,pStreamData,OffsetInBytes,Stride"),
    ("SetIndices","IDirect3DIndexBuffer9* pIndexData",
     "IDirect3DIndexBuffer9* pIndexData",
     "pIndexData"),
    ("SetVertexShader","IDirect3DVertexShader9* pShader",
     "IDirect3DVertexShader9* pShader",
     "pShader"),
    ("SetPixelShader","IDirect3DPixelShader9* pShader",
     "IDirect3DPixelShader9* pShader",
     "pShader")
)
def apply(dxvk:Path):
    current=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if current!=PIN:raise ValueError("C51 requires pinned public DXVK")
    base=dxvk/"src/d3d9"
    if not (base/"c50_bridge_receiver.h").exists() or (base/"c51_bridge_receiver.h").exists():
        raise ValueError("C51 requires C50 overlay and refuses duplicate application")
    names=("d3d9_device.h","d3d9_device.cpp","meson.build")
    old={name:(base/name).read_text(encoding="utf-8") for name in names}
    hdr=old["d3d9_device.h"]
    if "C50ApplyNativeDrawBatch" not in hdr:raise ValueError("C51 expected C50 Draw internals")
    hdr=once(hdr,'#include "c50_bridge_receiver.h"',
             '#include "c50_bridge_receiver.h"\n#include "c51_bridge_receiver.h"')
    mark="""    void C50ApplyNativeDrawBatch(const uint8_t* bytes,uint32_t count,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    hdr=once(hdr,mark,mark+"""
    void C51ApplyNativeResourceDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c51::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);""")
    private="""    HRESULT C50DrawPrimitiveUnlocked(D3DPRIMITIVETYPE type,"""
    declarations="""    HRESULT C51SetStreamSourceUnlocked(UINT stream,IDirect3DVertexBuffer9* data,
        UINT offset,UINT stride);
    HRESULT C51SetIndicesUnlocked(IDirect3DIndexBuffer9* data);
    HRESULT C51SetVertexShaderUnlocked(IDirect3DVertexShader9* shader);
    HRESULT C51SetPixelShaderUnlocked(IDirect3DPixelShader9* shader);
"""
    hdr=once(hdr,private,declarations+private)
    cpp=old["d3d9_device.cpp"]
    # Transform ONLY the one original concrete implementation of each
    # resource binder. The untouched outer methods still acquire their locks.
    for name,paramText,fields,callArgs in OPERATIONS:
        sourceArgs="\n          "+fields if name=="SetStreamSource" else fields
        signature="  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::"+name+"("+sourceArgs+") {\n    D3D9DeviceLock lock = LockDevice();\n\n"
        newSignature="  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::"+name+"("+sourceArgs+") {\n    D3D9DeviceLock lock = LockDevice();\n    return C51"+name+"Unlocked("+callArgs+");\n  }\n\n  HRESULT D3D9DeviceEx::C51"+name+"Unlocked("+sourceArgs+") {\n"
        cpp=once(cpp,signature,newSignature)
    body=r"""
  void D3D9DeviceEx::C51ApplyNativeResourceDrawBatch(
    const uint8_t* bytes,uint32_t count,
    const ldb_c51::ResourceRef* refs,uint32_t refCount,
    ldb_c45::PerRecordResult* results,uint32_t* executed) {
    // C51 receiver validated ALL input, resource kinds, device ownership
    // and COM identity before changing one state or recording one Draw.
    D3D9DeviceLock lock=LockDevice();
    uint32_t cursor=0;
    for(uint32_t i=0;i<count;++i) {
      ldb_c51::Record h{};
      std::memcpy(&h,bytes+cursor,sizeof(h));
      cursor+=sizeof(h);
      uint32_t f[6]{};
      std::memcpy(f,bytes+cursor,h.bytes);
      cursor+=h.bytes;
      const uint32_t kind=ldb_c51::resourceKind(h.opcode);
      IUnknown* bind=nullptr;
      if(kind) {
        const uint32_t resource=ldb_c51::resourceId(h.opcode,f);
        if(resource) {
          for(uint32_t j=0;j<refCount;++j)
            if(refs[j].id==resource && refs[j].kind==kind) {
              bind=refs[j].hostLocal;
              break;
            }
          if(!bind)throw std::runtime_error("C51 missing validated resource");
        }
      }
      HRESULT hr=D3DERR_INVALIDCALL;
      switch(h.opcode) {
      case ldb_c50::RenderState:
        hr=C48SetRenderStateUnlocked(static_cast<D3DRENDERSTATETYPE>(f[0]),f[1]);
        break;
      case ldb_c50::SamplerState:
        hr=D3D_OK;
        if(!InvalidSampler(f[0]))
          hr=C48SetStateSamplerStateUnlocked(RemapSamplerState(f[0]),
            static_cast<D3DSAMPLERSTATETYPE>(f[1]),f[2]);
        break;
      case ldb_c51::StreamSource:
        hr=C51SetStreamSourceUnlocked(f[0],
          reinterpret_cast<IDirect3DVertexBuffer9*>(bind),f[2],f[3]);
        break;
      case ldb_c51::Indices:
        hr=C51SetIndicesUnlocked(reinterpret_cast<IDirect3DIndexBuffer9*>(bind));
        break;
      case ldb_c51::VertexShader:
        hr=C51SetVertexShaderUnlocked(reinterpret_cast<IDirect3DVertexShader9*>(bind));
        break;
      case ldb_c51::PixelShader:
        hr=C51SetPixelShaderUnlocked(reinterpret_cast<IDirect3DPixelShader9*>(bind));
        break;
      case ldb_c50::DrawPrimitive:
        hr=C50DrawPrimitiveUnlocked(static_cast<D3DPRIMITIVETYPE>(f[0]),f[1],f[2]);
        break;
      case ldb_c50::DrawIndexedPrimitive: {
        INT baseVertex{};
        std::memcpy(&baseVertex,&f[1],sizeof(baseVertex));
        hr=C50DrawIndexedPrimitiveUnlocked(static_cast<D3DPRIMITIVETYPE>(f[0]),
            baseVertex,f[2],f[3],f[4],f[5]);
        break;
      }
      default:
        throw std::runtime_error("C51 unknown prevalidated opcode");
      }
      results[i]=ldb_c51::PerRecordResult{h.uid,static_cast<int32_t>(hr)};
      *executed=i+1;
    }
  }

"""
    cpp=once(cpp,"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(",
             body+"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(")
    meson=once(old["meson.build"],"  'c50_dxvk_draw_receiver.cpp',",
       "  'c50_dxvk_draw_receiver.cpp',\n  'c51_dxvk_resource_receiver.cpp',")
    result={"upstream":PIN,"abi":3,"gameplay_validated":False,"status":"build_required","changed":{}}
    # Exact-source drift checked BEFORE any mutation.
    for name,source in (("d3d9_device.h",hdr),("d3d9_device.cpp",cpp),("meson.build",meson)):
        result["changed"][name]={"before":hashlib.sha256(old[name].encode()).hexdigest(),
                                "after":hashlib.sha256(source.encode()).hexdigest()}
    for name,source in (("d3d9_device.h",hdr),("d3d9_device.cpp",cpp),("meson.build",meson)):
        (base/name).write_text(source,encoding="utf-8",newline="\n")
    for name in ("c51_bridge_receiver.h","c51_dxvk_resource_receiver.cpp"):
        shutil.copyfile(SRC/name,base/name)
        result["changed"][name]={"sha256":hashlib.sha256((base/name).read_bytes()).hexdigest()}
    print("C51_DXVK_RESOURCE_DRAW_INTERNAL_OVERLAY_PASS",PIN)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path)
    args=p.parse_args()
    result=apply(args.dxvk.resolve())
    if args.manifest:
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

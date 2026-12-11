#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1: isolated, opt-in native DXVK v4 SetTexture->Draw proof overlay.

Requires exact pinned public DXVK after C45/C48/C50/C51 overlays. Does not
modify Bridge Client, Bridge Host, the proven v3 receiver or production builds.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess

from prepare_c48_dxvk_single_lock import PIN, once
from prepare_c61_dxvk_texture_unlocked import extract

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "experiments/ipc-3.0/dxvk-direct"

EXECUTOR = r"""
  // S1 isolated v4 executor: C61 receiver has authenticated all records,
  // typed COM resources and device identity before calling this function.
  void D3D9DeviceEx::C61ApplyNativeTextureDrawBatch(
    const uint8_t* bytes,uint32_t count,
    const ldb_c61::ResourceRef* refs,uint32_t refCount,
    ldb_c45::PerRecordResult* results,uint32_t* executed) {
    D3D9DeviceLock lock=LockDevice();
    uint32_t cursor=0;
    for(uint32_t i=0;i<count;++i) {
      ldb_c61::Record h{};
      std::memcpy(&h,bytes+cursor,sizeof(h));
      cursor+=sizeof(h);
      uint32_t f[6]{};
      std::memcpy(f,bytes+cursor,h.bytes);
      cursor+=h.bytes;
      const uint32_t kind=ldb_c61::resourceKind(h.opcode);
      IUnknown* bind=nullptr;
      if(kind) {
        const uint32_t id=ldb_c61::resourceId(h.opcode,f);
        if(id) {
          for(uint32_t j=0;j<refCount;++j)
            if(refs[j].id==id && refs[j].kind==kind) {
              bind=refs[j].hostLocal;
              break;
            }
          if(!bind)throw std::runtime_error("S1 v4 missing prevalidated resource");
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
      case ldb_c61::Texture:
        // Match public SetTexture: invalid sampler is a successful no-op.
        hr=D3D_OK;
        if(!InvalidSampler(f[0]))
          hr=C61SetStateTextureUnlocked(RemapSamplerState(f[0]),
            reinterpret_cast<IDirect3DBaseTexture9*>(bind));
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
        throw std::runtime_error("S1 v4 unknown prevalidated opcode");
      }
      results[i]=ldb_c61::PerRecordResult{h.uid,static_cast<int32_t>(hr)};
      *executed=i+1;
    }
  }

"""

def apply(dxvk: Path):
    current = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=dxvk,
                                      text=True).strip()
    if current != PIN:
        raise RuntimeError("S1 refuses unpinned DXVK")
    base = dxvk / "src/d3d9"
    if not (base / "c51_bridge_receiver.h").is_file():
        raise RuntimeError("S1 requires prior exact C51 overlay")
    if (base / "c61_bridge_receiver_contract.h").exists():
        raise RuntimeError("S1 refuses duplicate v4 overlay")
    # Existing separately tested C61 extraction preserves ordinary public API.
    extracted = extract(dxvk)
    paths = [base / p for p in ("d3d9_device.h", "d3d9_device.cpp", "meson.build")]
    old = {p.name: p.read_text(encoding="utf-8") for p in paths}
    header = once(old["d3d9_device.h"],
                  '#include "c51_bridge_receiver.h"',
                  '#include "c51_bridge_receiver.h"\n#include "c61_bridge_receiver_contract.h"')
    anchor = """    void C51ApplyNativeResourceDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c51::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    header = once(header, anchor, anchor + """
    void C61ApplyNativeTextureDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c61::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);""")
    cpp = once(old["d3d9_device.cpp"],
               "  void D3D9DeviceEx::C51ApplyNativeResourceDrawBatch(",
               EXECUTOR + "  void D3D9DeviceEx::C51ApplyNativeResourceDrawBatch(")
    meson = once(old["meson.build"],
                 "  'c51_dxvk_resource_receiver.cpp',",
                 "  'c51_dxvk_resource_receiver.cpp',\n  'c61_dxvk_texture_receiver.cpp',")
    assert cpp.count("D3D9DeviceEx::C61ApplyNativeTextureDrawBatch(") == 1
    assert header.count("void C61ApplyNativeTextureDrawBatch(") == 1
    assert meson.count("'c61_dxvk_texture_receiver.cpp'") == 1
    result = {
        "upstream": PIN, "abi": 4, "status": "real-dxvk-build-required",
        "runtime_enabled": False, "v3_abi_modified": False,
        "extraction": extracted, "files": {}
    }
    for p, new in zip(paths, (header, cpp, meson)):
        result["files"][p.name] = {
            "before": hashlib.sha256(old[p.name].encode()).hexdigest(),
            "after": hashlib.sha256(new.encode()).hexdigest()
        }
        p.write_text(new, encoding="utf-8", newline="\n")
    for name in ("c61_bridge_receiver_contract.h",
                 "c61_dxvk_texture_receiver.cpp"):
        shutil.copyfile(SRC / name, base / name)
        result["files"][name] = {
            "sha256": hashlib.sha256((base / name).read_bytes()).hexdigest()
        }
    print("S1_C61_REAL_DXVK_V4_TEXTURE_DIRECT_OVERLAY_PASS", PIN)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dxvk", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    opts = parser.parse_args()
    evidence = apply(opts.dxvk.resolve())
    if opts.manifest:
        opts.manifest.write_text(json.dumps(evidence, indent=2) + "\n",
                                 encoding="utf-8")

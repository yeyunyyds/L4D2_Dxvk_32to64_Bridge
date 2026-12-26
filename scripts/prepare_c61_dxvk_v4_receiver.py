#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C61 experimental-only v4 receiver source overlay after pinned C51 + unlocked setter.

Never modifies v3 entrypoint or any Bridge Client/Host binary. Source-identity
matched to the permissively licensed public DXVK revision used by C51.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from prepare_c48_dxvk_single_lock import PIN,once

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"


def apply(dxvk:Path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],
        cwd=dxvk,text=True).strip()
    if commit!=PIN:
        raise RuntimeError("C61 v4 rejects unpinned DXVK")
    root=dxvk/"src/d3d9"
    files=("d3d9_device.h","d3d9_device.cpp","meson.build")
    old={name:(root/name).read_text(encoding="utf-8") for name in files}
    hdr=old["d3d9_device.h"]
    if "C61SetStateTextureUnlocked" not in hdr or "C51ApplyNativeResourceDrawBatch" not in hdr:
        raise RuntimeError("C61 requires C51 and unlocked texture helper overlays")
    hdr=once(hdr,
        '#include "c51_bridge_receiver.h"',
        '#include "c51_bridge_receiver.h"\n#include "c61_bridge_receiver_contract.h"')
    decl="""    void C51ApplyNativeResourceDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c51::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    hdr=once(hdr,decl,decl+"""
    // ABI v4 only: original DXVK texture binder participates in single-lock
    // State->Texture->Draw with prior complete typed-COM preflight.
    void C61ApplyNativeTextureDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c61::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);""")
    cpp=old["d3d9_device.cpp"]
    start="  void D3D9DeviceEx::C51ApplyNativeResourceDrawBatch("
    after="  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive("
    if cpp.count(start)!=1 or cpp.count(after)!=1:
        raise RuntimeError("C61 pinned C51 original batch method seam drift")
    start_pos=cpp.index(start)
    end_pos=cpp.index(after,start_pos)
    if not (500 < end_pos-start_pos < 10000):
        raise RuntimeError("C61 wrong C51 batch scope")
    old_body=cpp[start_pos:end_pos]
    if old_body.count("case ldb_c51::PixelShader:")!=1:
        raise RuntimeError("C61 missing original C51 shader binder")
    body=old_body.replace("C51ApplyNativeResourceDrawBatch","C61ApplyNativeTextureDrawBatch")
    body=body.replace("ldb_c51::","ldb_c61::")
    needle="""      case ldb_c61::PixelShader:
        hr=C51SetPixelShaderUnlocked(reinterpret_cast<IDirect3DPixelShader9*>(bind));
        break;"""
    injection=needle+"""
      case ldb_c61::Texture:
        // Mirror original D3D9 SetTexture(Stage, BaseTexture). A valid
        // native Stage may refer to fixed-function, pixel or vertex sampler.
        // Remap is identical to the original public SetTexture wrapper.
        hr=D3D_OK;
        if(!InvalidSampler(f[0]))
          hr=C61SetStateTextureUnlocked(RemapSamplerState(f[0]),
            reinterpret_cast<IDirect3DBaseTexture9*>(bind));
        break;"""
    if body.count(needle)!=1:
        raise RuntimeError("C61 original PixelShader to Texture insertion drift")
    body=body.replace(needle,injection,1)
    cpp=cpp[:end_pos]+body+cpp[end_pos:]
    meson=once(old["meson.build"],"  'c51_dxvk_resource_receiver.cpp',",
        "  'c51_dxvk_resource_receiver.cpp',\n  'c61_dxvk_texture_receiver.cpp',")
    result={"revision":commit,"abi":4,"status":"source-overlay-not-runtime-validated",
            "v3_export_preserved":True,"files":{}}
    for name,current in (("d3d9_device.h",hdr),
                         ("d3d9_device.cpp",cpp),("meson.build",meson)):
        path=root/name
        result["files"][name]={
            "before":hashlib.sha256(old[name].encode()).hexdigest(),
            "after":hashlib.sha256(current.encode()).hexdigest()
        }
        path.write_text(current,encoding="utf-8",newline="\n")
    for name in ("c61_bridge_receiver_contract.h","c61_dxvk_texture_receiver.cpp"):
        dest=root/name
        if dest.exists():
            raise RuntimeError("C61 duplicate v4 receiver overlay file "+name)
        shutil.copyfile(SRC/name,dest)
        result["files"][name]={"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()}
    print("C61_DXVK_V4_TEXTURE_DRAW_SEPARATE_RECEIVER_SOURCE_OVERLAY_PASS",commit)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",type=Path,required=True)
    p.add_argument("--manifest",type=Path)
    args=p.parse_args()
    result=apply(args.dxvk.resolve())
    if args.manifest:
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

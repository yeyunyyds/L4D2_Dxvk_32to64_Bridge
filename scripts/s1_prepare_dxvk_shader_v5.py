#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 independent ABI v5 overlay after proven real-DXVK C61 v4.

This operates ONLY on pinned disposable public DXVK source; does not modify
a shared Host seam, C51/v3 or C61/v4 entrypoint. Original device APIs stay
untouched; an explicit v5 caller must opt in through separate negotiation.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from prepare_c48_dxvk_single_lock import PIN, once

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
BEGIN="\n  void D3D9DeviceEx::C61ApplyNativeTextureDrawBatch("
END="\n  void D3D9DeviceEx::C51ApplyNativeResourceDrawBatch("
VS_CASE="""      case ldb_s1v5::VertexConstF:
      case ldb_s1v5::PixelConstF: {
        // payloadValid has already checked count, range and exact bytes.
        float constant[4*ldb_s1v5::MaxConstVec]{};
        // The verified packet is byte-addressed; do not copy up to 232B
        // into a 256B uint32 temporary for every original opcode.
        std::memcpy(constant, payload+8, 16*f[1]);
        if(h.opcode==ldb_s1v5::VertexConstF)
          hr=SetShaderConstants<D3D9ShaderType::VertexShader,
              D3D9ConstantType::Float>(f[0],constant,f[1]);
        else
          hr=SetShaderConstants<D3D9ShaderType::PixelShader,
              D3D9ConstantType::Float>(f[0],constant,f[1]);
        break;
      }
"""

def verify_opcodes(text):
    # Cross-check against original pinned public Bridge enum rather than
    # silently assuming future opcode offsets or hand-edited constants.
    opening="enum D3D9Command : uint16_t {"
    if text.count(opening)!=1:
        raise RuntimeError("S1 unknown Bridge opcode header")
    region=text.split(opening,1)[1].split("};",1)[0]
    entries=[]
    for line in region.splitlines():
        item=line.split("//",1)[0].strip()
        if not item or item.startswith("/*") or item.startswith("*"):
            continue
        if item.startswith("Bridge_Terminate"):
            continue
        if not item.endswith(",") or not item[0].isalpha() and item[0]!="_":
            continue
        if "=" in item and "Bridge_Invalid" not in item:
            raise RuntimeError("S1 unexpected explicit enum assignment")
        entries.append(item.split("=",1)[0].strip().rstrip(","))
    expected={"IDirect3DDevice9Ex_SetRenderState":105,
              "IDirect3DDevice9Ex_SetTexture":113,
              "IDirect3DDevice9Ex_SetVertexShaderConstantF":142,
              "IDirect3DDevice9Ex_SetPixelShaderConstantF":157}
    for name,number in expected.items():
        if entries.index(name)!=number:
            raise RuntimeError("S1 Bridge command enum drift: "+name)
    print("S1_V5_PUBLIC_BRIDGE_CONST_OPCODE_CONTRACT_PASS")

def apply(dxvk:Path,bridge_commands:Path):
    current=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,
                                      text=True).strip()
    if current!=PIN:
        raise RuntimeError("S1 rejects mismatched DXVK")
    verify_opcodes(bridge_commands.read_text(encoding="utf-8"))
    base=dxvk/"src/d3d9"
    if not (base/"c61_dxvk_texture_receiver.cpp").exists():
        raise RuntimeError("S1 v5 requires C61 v4 overlay first")
    if (base/"s1_v5_shader_receiver.h").exists():
        raise RuntimeError("S1 v5 refuses duplicate installation")
    paths=[base/name for name in ("d3d9_device.h","d3d9_device.cpp","meson.build")]
    old={p.name:p.read_text(encoding="utf-8") for p in paths}
    header=once(old["d3d9_device.h"],
        '#include "c61_bridge_receiver_contract.h"',
        '#include "c61_bridge_receiver_contract.h"\n#include "s1_v5_shader_receiver.h"')
    decl="""    void C61ApplyNativeTextureDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c61::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    header=once(header,decl,decl+"""
    void S1ApplyNativeShaderTextureDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_s1v5::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);""")
    cpp=old["d3d9_device.cpp"]
    if cpp.count(BEGIN)!=1 or cpp.count(END)!=1:
        raise RuntimeError("S1 v5 source anchor drift (C61 executor)")
    begin=cpp.index(BEGIN)
    end=cpp.index(END,begin)
    original=cpp[begin:end]
    copied=original.replace("C61ApplyNativeTextureDrawBatch",
                            "S1ApplyNativeShaderTextureDrawBatch")
    copied=copied.replace("ldb_c61::","ldb_s1v5::")
    copied=once(copied,
        "      uint32_t f[6]{};\\n      std::memcpy(f,bytes+cursor,h.bytes);".replace("\\n","\n"),
        """      // Payload size/opcode were prevalidated by outer receiver.
      const uint8_t* payload=bytes+cursor;
      uint32_t f[6]{};
      if(ldb_s1v5::isConst(h.opcode)) {
        // Fixed fields only; the float array is copied once, in its case.
        std::memcpy(f,payload,8);
      } else {
        // All non-float native v5 payloads are <= 6 DWORDs.
        if(h.bytes>sizeof(f))throw std::runtime_error("S1 O1 payload bound");
        std::memcpy(f,payload,h.bytes);
      }""")
    copied=once(copied,"      case ldb_s1v5::Texture:",VS_CASE+"      case ldb_s1v5::Texture:")
    if "case ldb_s1v5::PixelConstF:" not in copied or (
            copied.count("void D3D9DeviceEx::S1ApplyNativeShaderTextureDrawBatch(")!=1):
        raise RuntimeError("S1 v5 executor transformation incomplete")
    cpp=cpp[:begin]+copied+cpp[begin:]
    meson=once(old["meson.build"],
        "  'c61_dxvk_texture_receiver.cpp',",
        "  'c61_dxvk_texture_receiver.cpp',\n  's1_v5_shader_receiver.cpp',")
    result={"source_revision":current,"abi":5,"v3_changed":False,
            "v4_changed":False,"runtime_enabled":False,
            "status":"actual-compilation-and-pixels-required","files":{}}
    for p,new in zip(paths,(header,cpp,meson)):
        result["files"][p.name]={
            "before":hashlib.sha256(old[p.name].encode()).hexdigest(),
            "after":hashlib.sha256(new.encode()).hexdigest()}
        p.write_text(new,encoding="utf-8",newline="\n")
    for name in ("s1_v5_shader_receiver.h","s1_v5_shader_receiver.cpp"):
        shutil.copyfile(SRC/name,base/name)
        result["files"][name]={"sha256":hashlib.sha256(
            (base/name).read_bytes()).hexdigest()}
    print("S1_V5_PINNED_DXVK_SHADER_CONSTANT_DRAW_OVERLAY_PASS",current)
    return result

if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("--dxvk",type=Path,required=True)
    arg.add_argument("--bridge-commands",type=Path,required=True)
    arg.add_argument("--manifest",type=Path)
    opts=arg.parse_args()
    evidence=apply(opts.dxvk.resolve(),opts.bridge_commands.resolve())
    if opts.manifest:
        opts.manifest.write_text(json.dumps(evidence,indent=2)+"\n",
                                 encoding="utf-8")

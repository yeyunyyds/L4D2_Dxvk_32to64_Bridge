#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C50 real internal DXVK State->Draw vertical slice on pinned C45+C48.

This is a NEW capability version, not a rewrite of the C45 ABI. It extracts
existing public Draw bodies into lock-held internal methods and drives them
from one whole-prefix-preflighted IPC Native command stream. No duplicated
DXVK renderer or bytewise CS-chunk forwarding. No game release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from prepare_c48_dxvk_single_lock import PIN,once

ROOT=Path(__file__).resolve().parents[1]
SOURCES=ROOT/"experiments/ipc-3.0/dxvk-direct"

def patch(dxvk: Path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if commit!=PIN:raise ValueError("C50 requires pinned public DXVK source")
    base=dxvk/"src"/"d3d9"
    paths={k:base/k for k in ("d3d9_device.h","d3d9_device.cpp",
                              "c45_dxvk_receiver.cpp","meson.build")}
    orig={k:p.read_text(encoding="utf-8") for k,p in paths.items()}
    header=orig["d3d9_device.h"]
    if "C48ApplyScalarPrefix" not in header:
        raise ValueError("C50 requires the C48 extracted Setter inner bodies")
    if (base/"c50_bridge_receiver.h").exists():
        raise ValueError("C50 overlay already applied")
    header=once(header,'#include "c45_bridge_receiver.h"',
                '#include "c45_bridge_receiver.h"\n#include "c50_bridge_receiver.h"')
    header=once(header,
      """    void C48ApplyScalarPrefix(const uint8_t* bytes, uint32_t records,
        ldb_c45::PerRecordResult* results, uint32_t* executed);""",
      """    void C48ApplyScalarPrefix(const uint8_t* bytes, uint32_t records,
        ldb_c45::PerRecordResult* results, uint32_t* executed);
    // C50: internal Draw + state interpreter, after full-block preflight.
    void C50ApplyNativeDrawBatch(const uint8_t* bytes,uint32_t count,
        ldb_c45::PerRecordResult* results,uint32_t* executed);""")
    header=once(header,
      "    HRESULT C48SetRenderStateUnlocked(D3DRENDERSTATETYPE state, DWORD value);",
      """    HRESULT C50DrawPrimitiveUnlocked(D3DPRIMITIVETYPE type,
        UINT first,UINT primitives);
    HRESULT C50DrawIndexedPrimitiveUnlocked(D3DPRIMITIVETYPE type,
        INT baseVertex,UINT minVertex,UINT numVertices,UINT startIndex,
        UINT primitives);
    HRESULT C48SetRenderStateUnlocked(D3DRENDERSTATETYPE state, DWORD value);""")
    cpp=orig["d3d9_device.cpp"]
    draw1="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(
          D3DPRIMITIVETYPE PrimitiveType,
          UINT             StartVertex,
          UINT             PrimitiveCount) {
    D3D9DeviceLock lock = LockDevice();

"""
    repl1="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(
          D3DPRIMITIVETYPE PrimitiveType,
          UINT             StartVertex,
          UINT             PrimitiveCount) {
    D3D9DeviceLock lock = LockDevice();
    return C50DrawPrimitiveUnlocked(PrimitiveType,StartVertex,PrimitiveCount);
  }

  HRESULT D3D9DeviceEx::C50DrawPrimitiveUnlocked(
          D3DPRIMITIVETYPE PrimitiveType,
          UINT             StartVertex,
          UINT             PrimitiveCount) {
"""
    cpp=once(cpp,draw1,repl1)
    draw2="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawIndexedPrimitive(
          D3DPRIMITIVETYPE PrimitiveType,
          INT              BaseVertexIndex,
          UINT             MinVertexIndex,
          UINT             NumVertices,
          UINT             StartIndex,
          UINT             PrimitiveCount) {
    D3D9DeviceLock lock = LockDevice();

"""
    repl2="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawIndexedPrimitive(
          D3DPRIMITIVETYPE PrimitiveType,
          INT              BaseVertexIndex,
          UINT             MinVertexIndex,
          UINT             NumVertices,
          UINT             StartIndex,
          UINT             PrimitiveCount) {
    D3D9DeviceLock lock = LockDevice();
    return C50DrawIndexedPrimitiveUnlocked(
      PrimitiveType,BaseVertexIndex,MinVertexIndex,NumVertices,StartIndex,PrimitiveCount);
  }

  HRESULT D3D9DeviceEx::C50DrawIndexedPrimitiveUnlocked(
          D3DPRIMITIVETYPE PrimitiveType,
          INT              BaseVertexIndex,
          UINT             MinVertexIndex,
          UINT             NumVertices,
          UINT             StartIndex,
          UINT             PrimitiveCount) {
"""
    cpp=once(cpp,draw2,repl2)
    body=r"""
  void D3D9DeviceEx::C50ApplyNativeDrawBatch(const uint8_t* bytes,
    uint32_t count,ldb_c45::PerRecordResult* results,uint32_t* executed) {
    // C50 called only after full-byte, device-token, per-op size validation.
    // Preserve each original D3D9 state/Draw body and CS emission verbatim.
    D3D9DeviceLock lock=LockDevice();
    uint32_t cursor=0;
    for(uint32_t i=0;i<count;++i) {
      ldb_c50::Record h{};
      std::memcpy(&h,bytes+cursor,sizeof(h));
      cursor+=sizeof(h);
      DWORD f[6]{};
      std::memcpy(f,bytes+cursor,h.bytes);
      cursor+=h.bytes;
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
        case ldb_c50::DrawPrimitive:
          hr=C50DrawPrimitiveUnlocked(static_cast<D3DPRIMITIVETYPE>(f[0]),f[1],f[2]);
          break;
        case ldb_c50::DrawIndexedPrimitive: {
          INT signedBase{};
          static_assert(sizeof(INT)==sizeof(uint32_t),"C50 signed base width");
          std::memcpy(&signedBase,&f[1],sizeof(signedBase));
          hr=C50DrawIndexedPrimitiveUnlocked(
            static_cast<D3DPRIMITIVETYPE>(f[0]),signedBase,
            f[2],f[3],f[4],f[5]);
          break;
        }
        default:
          // Impossible after strict preflight. Never report a successful
          // partially skipped opcode.
          throw std::runtime_error("C50 unrecognized preflighted opcode");
      }
      results[i]=ldb_c50::PerRecordResult{h.uid,static_cast<int32_t>(hr)};
      *executed=i+1;
    }
  }

"""
    cpp=once(cpp,
      "  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(",
      body+"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(")
    meson=once(orig["meson.build"],
      "  'c45_dxvk_receiver.cpp',\n  'd3d9_main.cpp',",
      "  'c45_dxvk_receiver.cpp',\n  'c50_dxvk_draw_receiver.cpp',\n  'd3d9_main.cpp',")
    amended={"d3d9_device.h":header,"d3d9_device.cpp":cpp,"meson.build":meson}
    manifest={"public_dxvk_source_commit":PIN,"abi":2,
              "real_device_tested":False,"gameplay_tested":False,
              "two_pass_preflight":True,"direct_dxvk_draw_internal":True,
              "changes":{}}
    for name,body in amended.items():
        manifest["changes"][name]={
            "before":hashlib.sha256(orig[name].encode()).hexdigest(),
            "after":hashlib.sha256(body.encode()).hexdigest()}
    # No writes before all exact source checks have succeeded.
    for name,body in amended.items():
        paths[name].write_text(body,encoding="utf-8",newline="\n")
    for name in ("c50_bridge_receiver.h","c50_dxvk_draw_receiver.cpp"):
        shutil.copyfile(SOURCES/name,base/name)
        manifest["changes"][name]={"sha256":hashlib.sha256((base/name).read_bytes()).hexdigest()}
    print("C50_DXVK_INTERNAL_STATE_DRAW_OVERLAY_PASS",PIN)
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--manifest",type=Path)
    args=p.parse_args()
    result=patch(args.dxvk.resolve())
    if args.manifest:
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 DXVK 2.6.1 C48: turn C45 receiver into a single-lock DXVK-owned scalar executor.

Only applies to disposable, pinned public DXVK source after C45 overlay.
Regular Bridge runtime, Client, Host and DXVK releases are unaffected.
"""
import argparse
from pathlib import Path
import hashlib
import json
import subprocess

PIN="2b1a284f8453baa2bd193709b67e5183074c74ba"

def once(src: str, target: str, replacement: str):
    if src.count(target)!=1:
        raise ValueError("C48 DXVK exact-source seam drift: "+target[:100])
    return src.replace(target,replacement,1)

def apply(root: Path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    if commit!=PIN:raise ValueError("C48 refuses unpinned DXVK commit: "+commit)
    paths={name:root/"src/d3d9"/name for name in
           ("d3d9_device.h","d3d9_device.cpp","c45_dxvk_receiver.cpp","c45_bridge_receiver.h")}
    current={name:path.read_text(encoding="utf-8") for name,path in paths.items()}
    if "LdbDxvkQueryBatchV1" not in current["c45_dxvk_receiver.cpp"]:
        raise ValueError("C48 requires prior C45 exported receiver")
    header=current["d3d9_device.h"]
    header=once(header,
       "    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID riid, void** ppvObject);",
       """    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID riid, void** ppvObject);

    // C48 opt-in experimental DXVK-owned batch. Preflight is performed by
    // C45 external receiver before this member is invoked.
    void C48ApplyScalarPrefix(const uint8_t* bytes, uint32_t records,
        ldb_c45::PerRecordResult* results, uint32_t* executed);""")
    header=once(header,"  private:\n\n    template<bool AllowFlush = true, typename Cmd>",
      """  private:
    HRESULT C48SetRenderStateUnlocked(D3DRENDERSTATETYPE state, DWORD value);
    HRESULT C48SetStateSamplerStateUnlocked(DWORD sampler,
        D3DSAMPLERSTATETYPE type,DWORD value);

    template<bool AllowFlush = true, typename Cmd>""")
    header=once(header,'#pragma once', '#pragma once\n#include "c45_bridge_receiver.h"')

    cpp=current["d3d9_device.cpp"]
    render_head="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::SetRenderState(D3DRENDERSTATETYPE State, DWORD Value) {
    D3D9DeviceLock lock = LockDevice();

"""
    render_new="""  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::SetRenderState(D3DRENDERSTATETYPE State, DWORD Value) {
    D3D9DeviceLock lock = LockDevice();
    return C48SetRenderStateUnlocked(State,Value);
  }

  HRESULT D3D9DeviceEx::C48SetRenderStateUnlocked(D3DRENDERSTATETYPE State, DWORD Value) {
"""
    cpp=once(cpp,render_head,render_new)

    sampler_head="""  HRESULT D3D9DeviceEx::SetStateSamplerState(
    DWORD               StateSampler,
    D3DSAMPLERSTATETYPE Type,
    DWORD               Value) {
    D3D9DeviceLock lock = LockDevice();

"""
    sampler_new="""  HRESULT D3D9DeviceEx::SetStateSamplerState(
    DWORD               StateSampler,
    D3DSAMPLERSTATETYPE Type,
    DWORD               Value) {
    D3D9DeviceLock lock = LockDevice();
    return C48SetStateSamplerStateUnlocked(StateSampler,Type,Value);
  }

  HRESULT D3D9DeviceEx::C48SetStateSamplerStateUnlocked(
    DWORD               StateSampler,
    D3DSAMPLERSTATETYPE Type,
    DWORD               Value) {
"""
    cpp=once(cpp,sampler_head,sampler_new)

    body=r"""
  void D3D9DeviceEx::C48ApplyScalarPrefix(
    const uint8_t* bytes,uint32_t records,
    ldb_c45::PerRecordResult* results,uint32_t* executed) {
    // The entire batch owns ONE D3D9 device lock. Ordinary D3D9 calls still
    // use their original lock and the identical extracted state bodies.
    D3D9DeviceLock lock=LockDevice();
    uint32_t cursor=0;
    for(uint32_t i=0;i<records;++i) {
      ldb_c45::Record h{};
      std::memcpy(&h,bytes+cursor,sizeof(h));
      cursor+=sizeof(h);
      DWORD fields[3]{};
      std::memcpy(fields,bytes+cursor,h.bytes);
      cursor+=h.bytes;
      HRESULT hr=D3D_OK;
      if(h.opcode==ldb_c45::SetRenderState) {
        hr=C48SetRenderStateUnlocked(
          static_cast<D3DRENDERSTATETYPE>(fields[0]),fields[1]);
      } else {
        // Preserve the original SetSamplerState wrapper validation AND
        // RemapSamplerState before entering its extracted state-update body.
        if(!InvalidSampler(fields[0])) {
          const uint32_t sampler=RemapSamplerState(fields[0]);
          hr=C48SetStateSamplerStateUnlocked(sampler,
             static_cast<D3DSAMPLERSTATETYPE>(fields[1]),fields[2]);
        }
      }
      results[i]=ldb_c45::PerRecordResult{h.uid,static_cast<int32_t>(hr)};
      *executed=i+1;
    }
  }

"""
    cpp=once(cpp,
      "  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::SetRenderState(D3DRENDERSTATETYPE State, DWORD Value) {",
      body+"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::SetRenderState(D3DRENDERSTATETYPE State, DWORD Value) {")

    receiver=current["c45_dxvk_receiver.cpp"]
    first=receiver.index("  try {\n    uint32_t cursor = 0;")
    last=receiver.index("  } catch (...) {",first)
    receiver=receiver[:first]+"""  try {
    // Identical C45 preflight, device attestation and UID/HRESULT format;
    // ONLY replace one-at-a-time locks with a single DXVK device lock.
    concrete->C48ApplyScalarPrefix(raw,count,out,executed);
"""+receiver[last:]
    changes={"d3d9_device.h":header,"d3d9_device.cpp":cpp,
             "c45_dxvk_receiver.cpp":receiver}
    # All assumptions checked in memory before any source mutation.
    manifest={"upstream_pin":PIN,"C45_ABI":1,"C48_single_device_lock":True,
              "gameplay_tested":False,"changes":{}}
    for name,changed in changes.items():
        original=current[name]
        if original==changed:
            raise ValueError("C48 produced no change: "+name)
        manifest["changes"][name]={
            "before":hashlib.sha256(original.encode()).hexdigest(),
            "after":hashlib.sha256(changed.encode()).hexdigest()}
    for name,changed in changes.items():
        paths[name].write_text(changed,encoding="utf-8",newline="\n")
    print("C48_DXVK_SINGLE_LOCK_OVERLAY_PASS",manifest["upstream_pin"])
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dxvk",required=True,type=Path)
    p.add_argument("--manifest",type=Path)
    args=p.parse_args()
    result=apply(args.dxvk.resolve())
    if args.manifest:
        args.manifest.parent.mkdir(parents=True,exist_ok=True)
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Official DXVK 2.6.1 C62 source-locked port: VB/IB uploads under one lock.

Apply ONLY to disposable public DXVK after C51 pinned overlays. Existing
D3D9, C51 v3 and independent C61 v4 entrypoints are not replaced.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess
from s1_261_c48 import PIN,once

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"experiments/ipc-3.0/dxvk-direct"

def apply(dxvk:Path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if commit!=PIN: raise RuntimeError("C62 requires pinned public DXVK source")
    base=dxvk/"src/d3d9"
    names=("d3d9_device.cpp","d3d9_device.h","meson.build")
    old={name:(base/name).read_text(encoding="utf-8") for name in names}
    h=old["d3d9_device.h"]
    if "C51ApplyNativeResourceDrawBatch" not in h or "C62ApplyNativeBufferUploads" in h:
        raise RuntimeError("C62 needs C51 and refuses repeated transform")
    h=once(h,'#include "c51_bridge_receiver.h"',
          '#include "c51_bridge_receiver.h"\n#include "c62_upload_receiver.h"')
    mark="""    void C51ApplyNativeResourceDrawBatch(const uint8_t* bytes,uint32_t count,
        const ldb_c51::ResourceRef* refs,uint32_t refCount,
        ldb_c45::PerRecordResult* results,uint32_t* executed);"""
    h=once(h,mark,mark+"""
    // C62 experimental x64-only proof. No pointers cross x86 IPC.
    void C62ApplyNativeBufferUploads(const ldb_c62::Update* updates,
        uint32_t count,ldb_c62::Result* results,uint32_t* executed);""")
    marker="""    HRESULT C51SetStreamSourceUnlocked(UINT stream,IDirect3DVertexBuffer9* data,"""
    h=once(h,marker,
       """    HRESULT C62LockBufferUnlocked(D3D9CommonBuffer* resource,
        UINT offset,UINT length,void** out,DWORD flags);
    HRESULT C62UnlockBufferUnlocked(D3D9CommonBuffer* resource);
"""+marker)
    c=old["d3d9_device.cpp"]
    lock_header="""  HRESULT D3D9DeviceEx::LockBuffer(
          D3D9CommonBuffer*       pResource,
          UINT                    OffsetToLock,
          UINT                    SizeToLock,
          void**                  ppbData,
          DWORD                   Flags) {
    D3D9DeviceLock lock = LockDevice();

"""
    lock_wrapper=lock_header+"""    return C62LockBufferUnlocked(
      pResource,OffsetToLock,SizeToLock,ppbData,Flags);
  }

  HRESULT D3D9DeviceEx::C62LockBufferUnlocked(
          D3D9CommonBuffer*       pResource,
          UINT                    OffsetToLock,
          UINT                    SizeToLock,
          void**                  ppbData,
          DWORD                   Flags) {
"""
    c=once(c,lock_header,lock_wrapper)
    unlock_header="""  HRESULT D3D9DeviceEx::UnlockBuffer(
        D3D9CommonBuffer*       pResource) {
    D3D9DeviceLock lock = LockDevice();

"""
    unlock_wrapper=unlock_header+"""    return C62UnlockBufferUnlocked(pResource);
  }

  HRESULT D3D9DeviceEx::C62UnlockBufferUnlocked(
        D3D9CommonBuffer*       pResource) {
"""
    c=once(c,unlock_header,unlock_wrapper)
    body=r"""
  // C62: original public D3D9 LockBuffer/UnlockBuffer semantics are reused
  // unmodified except lock ownership. All descriptors were preflight-typed,
  // size/flag checked, device identity matched and retained via strong QI
  // refs in the calling v5 receiver. No partial-call scalar fallback.
  void D3D9DeviceEx::C62ApplyNativeBufferUploads(
      const ldb_c62::Update* updates,uint32_t count,
      ldb_c62::Result* results,uint32_t* executed) {
    D3D9DeviceLock lock=LockDevice();
    for(uint32_t i=0;i<count;++i) {
      const auto& u=updates[i];
      D3D9CommonBuffer* common=nullptr;
      if(u.kind==ldb_c62::VertexBuffer) {
        auto* buffer=static_cast<D3D9VertexBuffer*>(
            static_cast<IDirect3DVertexBuffer9*>(u.hostLocal));
        common=buffer->GetCommonBuffer();
      }else if(u.kind==ldb_c62::IndexBuffer) {
        auto* buffer=static_cast<D3D9IndexBuffer*>(
            static_cast<IDirect3DIndexBuffer9*>(u.hostLocal));
        common=buffer->GetCommonBuffer();
      }else throw std::runtime_error("C62 preflight kind changed");
      void* mapped=nullptr;
      const HRESULT hr=C62LockBufferUnlocked(common,u.offset,u.length,
                                             &mapped,u.flags);
      if(FAILED(hr)||!mapped)
        throw std::runtime_error("C62 original LockBuffer failed");
      std::memcpy(mapped,u.data,u.length);
      const HRESULT unlocked=C62UnlockBufferUnlocked(common);
      results[i]={u.id,static_cast<int32_t>(unlocked)};
      *executed=i+1;
      if(FAILED(unlocked))
        throw std::runtime_error("C62 original UnlockBuffer failed");
    }
  }

"""
    c=once(c,"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(",
           body+"  HRESULT STDMETHODCALLTYPE D3D9DeviceEx::DrawPrimitive(")
    meson=once(old["meson.build"],"  'c51_dxvk_resource_receiver.cpp',",
       "  'c51_dxvk_resource_receiver.cpp',\n  'c62_dxvk_buffer_upload_receiver.cpp',")
    updates={"d3d9_device.cpp":c,"d3d9_device.h":h,"meson.build":meson}
    result={"upstream":PIN,"candidate":"C62","abi":5,
      "v3_unchanged":True,"v4_unchanged":True,
      "status":"source-overlay-not-validated-in-game","files":{}}
    # All source anchors and destination existence checked before any mutation.
    for name in ("c62_upload_receiver.h","c62_dxvk_buffer_upload_receiver.cpp"):
        if (base/name).exists():
            raise RuntimeError("C62 refuses existing receiver: "+name)
    for name,value in updates.items():
        result["files"][name]={
          "before":hashlib.sha256(old[name].encode()).hexdigest(),
          "after":hashlib.sha256(value.encode()).hexdigest()}
        (base/name).write_text(value,encoding="utf-8",newline="\n")
    for name in ("c62_upload_receiver.h","c62_dxvk_buffer_upload_receiver.cpp"):
        dest=base/name
        if dest.exists(): raise RuntimeError("C62 duplicate overlay: "+name)
        shutil.copyfile(SOURCE/name,dest)
        result["files"][name]={"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()}
    print("C62_DXVK_PINNED_SINGLE_LOCK_VB_IB_UPLOAD_OVERLAY_PASS",PIN)
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--dxvk",type=Path,required=True)
    parser.add_argument("--manifest",type=Path)
    args=parser.parse_args()
    result=apply(args.dxvk.resolve())
    if args.manifest:
        args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

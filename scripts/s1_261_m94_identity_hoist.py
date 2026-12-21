#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 M94 test-only same-binary v5 preflight COM identity hoist.
Never enabled by an environment variable or the Host. Default OFF.
Exactly official DXVK v2.6.1 on a disposable checkout.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
from s1_261_c48 import PIN

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/"experiments/ipc-3.0/dxvk-direct/s1_v5_shader_receiver.cpp"

def once(src,old,new):
    if src.count(old)!=1:
        raise RuntimeError("M94 exact original source drift: "+old[:110])
    return src.replace(old,new,1)

def apply(dxvk):
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=dxvk,text=True).strip()
    if rev!=PIN:raise RuntimeError("M94 requires official DXVK 2.6.1 pin")
    root=dxvk/"src/d3d9"
    target=root/"s1_v5_shader_receiver.cpp"
    before=target.read_text(encoding="utf-8")
    if before!=ORIGINAL.read_text(encoding="utf-8"):
        raise RuntimeError("M94 must modify only the exact original accepted v5 receiver")
    src=before
    src=once(src, '#include <array>\n#include <cstring>',
       '#include <array>\n#include <atomic>\n#include <cstring>')
    src=once(src, 'using namespace ldb_s1v5;\n',
       '''using namespace ldb_s1v5;
// Explicit x64 fixture-only switch. The production Host never calls this.
// Capture once before each preflight: never toggle mid-submit.
std::atomic<uint32_t> g_m94ReuseDeviceIdentity{0u};
''')
    target1='''bool resolve(Validated& e) {'''
    src=once(src,target1,'''// Same canonical COM IUnknown pointer check, but with one device QI shared
// across the entire resource sidecar instead of one per ResourceRef.
bool sameIdentityWithRoot(IUnknown* root,IDirect3DDevice9* owner) {
  if(!root || !owner)return false;
  IUnknown* other=nullptr;
  const HRESULT hr=owner->QueryInterface(IID_IUnknown,
      reinterpret_cast<void**>(&other));
  const bool equal=SUCCEEDED(hr) && other==root;
  if(other)other->Release();
  return equal;
}
struct ScopedDeviceIdentity {
  IUnknown* root=nullptr;
  ~ScopedDeviceIdentity() {if(root)root->Release();}
};
bool resolve(Validated& e) {''')
    anchor='''  if(resourceCount>MaxRefs || (resourceCount && !resources))return false;
  for(uint32_t i=0;i<resourceCount;++i) {'''
    replacement='''  if(resourceCount>MaxRefs || (resourceCount && !resources))return false;
  const bool reuse=g_m94ReuseDeviceIdentity.load(std::memory_order_relaxed)==1u;
  ScopedDeviceIdentity shared{};
  if(reuse && resourceCount) {
    if(FAILED(device->QueryInterface(IID_IUnknown,
         reinterpret_cast<void**>(&shared.root))) || !shared.root)
      return false;
  }
  for(uint32_t i=0;i<resourceCount;++i) {'''
    src=once(src,anchor,replacement)
    src=once(src,'''    if(!resolve(out.entries[i]) || !sameIdentity(device,out.entries[i].owner))
      return false;''',
       '''    if(!resolve(out.entries[i]))return false;
    if(reuse ? !sameIdentityWithRoot(shared.root,out.entries[i].owner)
             : !sameIdentity(device,out.entries[i].owner))
      return false;''')
    src+='''

// Explicit fixture-only mode control. operation=0 reads, operation=1 sets
// bounded 0/1. No changes to original v5 ABI or endpoint behavior.
extern "C" __declspec(dllexport) uint32_t __cdecl
LdbDxvkM94IdentityReuseControlV1(uint32_t operation,uint32_t value) {
  if(operation==0u)
    return g_m94ReuseDeviceIdentity.load(std::memory_order_relaxed);
  if(operation==1u && value<=1u) {
    g_m94ReuseDeviceIdentity.store(value,std::memory_order_relaxed);
    return value;
  }
  return 0xffffffffu;
}
'''
    destsha=hashlib.sha256(src.encode()).hexdigest()
    target.write_text(src,encoding="utf-8",newline="\n")
    return {"schema":"ldb.s1.m94.identity-hoist.v1",
            "official_upstream":PIN,
            "default_enabled":False,"test_export":"LdbDxvkM94IdentityReuseControlV1",
            "v5_abi_unchanged":True,"host_client_changed":False,
            "original_sha256":hashlib.sha256(before.encode()).hexdigest(),
            "after_sha256":destsha,
            "tested_in_game":False}

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--dxvk",required=True,type=Path)
    a.add_argument("--manifest",required=True,type=Path)
    opts=a.parse_args()
    r=apply(opts.dxvk.resolve())
    opts.manifest.write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    print("S1_M94_OFFICIAL261_TEST_ONLY_V5_IDENTITY_REUSE_OVERLAY_PASS")

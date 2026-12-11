// SPDX-License-Identifier: MIT
// C62 experimental v5: same-process Host-local VB/IB upload batches.
// All buffers and byte spans must be resolved from x64 Host-owned storage.
// No D3D9 resource pointer or data pointer ever crosses x86 IPC.
#include "d3d9_device.h"
#include "c62_upload_receiver.h"
#include <array>

namespace {
using namespace ldb_c62;
struct Owner {
  IUnknown* typed=nullptr; // QI holds a strong ref until synchronous return
  IDirect3DDevice9* device=nullptr;
  ~Owner(){ if(typed)typed->Release(); if(device)device->Release(); }
  Owner()=default;
  Owner(const Owner&)=delete;
  Owner& operator=(const Owner&)=delete;
};
bool sameIdentity(IDirect3DDevice9* a,IDirect3DDevice9* b) {
  if(!a||!b)return false;
  IUnknown* pa=nullptr,*pb=nullptr;
  const auto ra=a->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&pa));
  const auto rb=b->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&pb));
  const bool equal=SUCCEEDED(ra)&&SUCCEEDED(rb)&&pa==pb;
  if(pa)pa->Release();
  if(pb)pb->Release();
  return equal;
}
struct ScopedOwners {
  std::array<Owner,MaxUpdates> entries{};
};
bool preflight(IDirect3DDevice9* dev,const Update* updates,
               uint32_t count,ScopedOwners& kept,
               std::array<Update,MaxUpdates>& typed) {
  uint64_t total=0;
  for(uint32_t i=0;i<count;++i) {
    const auto& u=updates[i];
    // Restrict to exactly the dynamic DEFAULT-pool buffers observed in
    // the hot upload path. No READONLY, DONOTWAIT or dirty-state overrides.
    if(!u.id||!u.hostLocal||!u.data||!u.length||
       u.length>MaxSingleBytes||u.kind<1||u.kind>2||
       (u.flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))||
       (u.flags&(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))==
         (D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))
      return false;
    total+=u.length;
    if(total>MaxTotalBytes)return false;
    auto& owner=kept.entries[i];
    UINT bufferSize=0;
    DWORD usage=0;
    D3DPOOL pool=D3DPOOL_DEFAULT;
    if(u.kind==VertexBuffer) {
      IDirect3DVertexBuffer9* vb=nullptr;
      if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DVertexBuffer9),
                 reinterpret_cast<void**>(&vb)))||!vb)return false;
      owner.typed=vb;
      D3DVERTEXBUFFER_DESC d{};
      if(FAILED(vb->GetDevice(&owner.device))||FAILED(vb->GetDesc(&d)))return false;
      bufferSize=d.Size;usage=d.Usage;pool=d.Pool;
    } else {
      IDirect3DIndexBuffer9* ib=nullptr;
      if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DIndexBuffer9),
                 reinterpret_cast<void**>(&ib)))||!ib)return false;
      owner.typed=ib;
      D3DINDEXBUFFER_DESC d{};
      if(FAILED(ib->GetDevice(&owner.device))||FAILED(ib->GetDesc(&d)))return false;
      bufferSize=d.Size;usage=d.Usage;pool=d.Pool;
    }
    if(pool!=D3DPOOL_DEFAULT || !(usage&D3DUSAGE_DYNAMIC) ||
       u.offset>bufferSize || u.length>bufferSize-u.offset ||
       !sameIdentity(dev,owner.device))
      return false;
    typed[i]=u;
    typed[i].hostLocal=owner.typed; // authoritative QI typed COM object
  }
  return true;
}
Status __cdecl submit(IDirect3DDevice9* device,uint32_t object,
    const Update* updates,uint32_t count,Result* results,
    uint32_t capacity,uint32_t* executed) {
  if(executed)*executed=0;
  if(!device||!object||!updates||!count||count>MaxUpdates||
     !results||!executed||capacity<count)return Status::BadInput;
  IDirect3DDevice9Ex* marker=nullptr;
  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,
            reinterpret_cast<void**>(&marker)))||!marker)
    return Status::WrongDevice;
  ScopedOwners owners{};
  std::array<Update,MaxUpdates> typed{};
  if(!preflight(device,updates,count,owners,typed)) {
    marker->Release();
    return Status::Unsupported;
  }
  Status result=Status::Ok;
  try {
    // One real DXVK LockDevice around ordered uploads. The original
    // LockBuffer/UnlockBuffer implementations still handle DISCARD,
    // NOOVERWRITE, staging, dirty ranges and Command Stream ordering.
    auto* concrete=static_cast<dxvk::D3D9DeviceEx*>(marker);
    concrete->C62ApplyNativeBufferUploads(typed.data(),count,
      results,executed);
  }catch(...) {
    // If any update was applied, ordinary Host replay MUST NOT retry it.
    result=Status::PartialFailure;
  }
  marker->Release();
  return result;
}
}
extern "C" __declspec(dllexport)
const ldb_c62::Receiver* __cdecl LdbDxvkQueryBufferUploadsV5(
    uint32_t abi,uint32_t fingerprint) {
  static const Receiver r{sizeof(Receiver),Abi,Fingerprint,0,
                          MaxUpdates,MaxSingleBytes,MaxTotalBytes,&submit};
  return abi==Abi && fingerprint==Fingerprint?&r:nullptr;
}

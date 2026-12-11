// SPDX-License-Identifier: MIT
// C62 experimental v5: same-process Host-local VB/IB upload batches.
// All buffers and byte spans must be resolved from x64 Host-owned storage.
// No D3D9 resource pointer or data pointer ever crosses x86 IPC.
#include "d3d9_device.h"
#include "c62_upload_receiver.h"
#include "c72_receiver_validation_cache.h"
#include <array>

namespace {
using namespace ldb_c62;
struct Owner {
  IUnknown* typed=nullptr; // QI retains one reference until synchronous return
  IDirect3DDevice9* device=nullptr;
  UINT bufferSize=0;
  DWORD usage=0;
  D3DPOOL pool=D3DPOOL_DEFAULT;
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
  // C72/S3: repeated interleaved writes to the SAME x64 Host object reuse
  // its validated COM type/device/size, with an existing strong reference.
  // A different object pointer, source ID, or kind always misses the cache.
  // The fixed four-entry window costs no allocations and bounds lookup time.
  ldb_c72::RecentValidated<4> recent{};
  for(uint32_t i=0;i<count;++i) {
    const auto& u=updates[i];
    // Preserve C62's complete per-update size/flags checks, even on hits.
    if(!u.id||!u.hostLocal||!u.data||!u.length||
       u.length>MaxSingleBytes||u.kind<1||u.kind>2||
       (u.flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))||
       (u.flags&(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))==
         (D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE))
      return false;
    total+=u.length;
    if(total>MaxTotalBytes)return false;
    uint32_t ownerIndex=0;
    if(!recent.find(u.hostLocal,u.id,u.kind,ownerIndex)) {
      // The i-th slot is unused on a miss even after cache eviction.
      // Retain both COM references until all execution/return is finished.
      ownerIndex=i;
      auto& owner=kept.entries[ownerIndex];
      if(u.kind==VertexBuffer) {
        IDirect3DVertexBuffer9* vb=nullptr;
        if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DVertexBuffer9),
                   reinterpret_cast<void**>(&vb)))||!vb)return false;
        owner.typed=vb;
        D3DVERTEXBUFFER_DESC d{};
        if(FAILED(vb->GetDevice(&owner.device))||FAILED(vb->GetDesc(&d)))
          return false;
        owner.bufferSize=d.Size;owner.usage=d.Usage;owner.pool=d.Pool;
      } else {
        IDirect3DIndexBuffer9* ib=nullptr;
        if(FAILED(u.hostLocal->QueryInterface(__uuidof(IDirect3DIndexBuffer9),
                   reinterpret_cast<void**>(&ib)))||!ib)return false;
        owner.typed=ib;
        D3DINDEXBUFFER_DESC d{};
        if(FAILED(ib->GetDevice(&owner.device))||FAILED(ib->GetDesc(&d)))
          return false;
        owner.bufferSize=d.Size;owner.usage=d.Usage;owner.pool=d.Pool;
      }
      if(owner.pool!=D3DPOOL_DEFAULT ||
         !(owner.usage&D3DUSAGE_DYNAMIC) ||
         !sameIdentity(dev,owner.device))
        return false;
      recent.add(u.hostLocal,u.id,u.kind,ownerIndex);
    }
    const auto& owner=kept.entries[ownerIndex];
    if(u.offset>owner.bufferSize ||
       u.length>owner.bufferSize-u.offset)
      return false;
    typed[i]=u;
    typed[i].hostLocal=owner.typed; // pinned, authenticated typed COM object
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

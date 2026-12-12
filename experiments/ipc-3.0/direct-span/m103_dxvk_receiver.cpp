// SPDX-License-Identifier: MIT
// M103: experimental real DXVK D3D9 receiver consuming original borrowed
// M100 v1 bytes; 1 structural decoding pass, no Host scalar replay.
// Must be compiled INSIDE the custom official DXVK 2.6.1 d3d9 DLL.
#include "m103_dxvk_receiver.h"
#include <array>
#include <cstring>
#include <limits>
#include <windows.h>

#if defined(_MSC_VER)
// D3D9 headers declare the VB, IB and texture IIDs. Link their SDK
// definitions into this DLL without linking the system D3D9 runtime.
#pragma comment(lib, "dxguid.lib")
#endif

namespace {
using namespace ldb_m100;
using namespace ldb_s1m103;
struct Pinned {
  IUnknown* providerRef=nullptr; // one ref owned by S3 until ReleasePin
  IUnknown* typed=nullptr;       // typed QI reference, released on return
};
struct ScopedPins {
  const Registry* provider;
  std::array<Pinned,MaxRecords> values{};
  uint32_t count=0;
  explicit ScopedPins(const Registry* p) :provider(p) {}
  ~ScopedPins() {
    for(uint32_t i=0;i<count;++i) {
      if(values[i].typed)values[i].typed->Release();
      if(values[i].providerRef)
        provider->releasePin(provider->context,values[i].providerRef);
    }
  }
};
bool sameDevice(IDirect3DDevice9* expected,IDirect3DDevice9* actual) {
  if(!actual||!expected)return false;
  IUnknown* lhs=nullptr,*rhs=nullptr;
  const HRESULT a=expected->QueryInterface(IID_IUnknown,
                             reinterpret_cast<void**>(&lhs));
  const HRESULT b=actual->QueryInterface(IID_IUnknown,
                             reinterpret_cast<void**>(&rhs));
  const bool match=SUCCEEDED(a)&&SUCCEEDED(b)&&lhs==rhs;
  if(lhs)lhs->Release();
  if(rhs)rhs->Release();
  return match;
}
bool pinResource(const Registry* provider,const ResourceToken& token,
                 IDirect3DDevice9* device,Pinned& slot) {
  const IID* id=nullptr;
  switch(Kind(token.kind)) {
    case Kind::VertexBuffer:id=&IID_IDirect3DVertexBuffer9;break;
    case Kind::IndexBuffer:id=&IID_IDirect3DIndexBuffer9;break;
    case Kind::Texture2D:id=&IID_IDirect3DTexture9;break;
    default:return false;
  }
  // The S3 provider guarantees a strong x64 ref and generation/epoch match;
  // S1 independently verifies the actual COM type and owning device.
  if(!provider->resolvePin(provider->context,&token,device,
                           &slot.providerRef) || !slot.providerRef)
    return false;
  if(FAILED(slot.providerRef->QueryInterface(*id,
                       reinterpret_cast<void**>(&slot.typed))) ||
     !slot.typed)return false;
  IDirect3DDevice9* owner=nullptr;
  HRESULT hr=E_FAIL;
  if(token.kind==uint16_t(Kind::VertexBuffer))
    hr=static_cast<IDirect3DVertexBuffer9*>(slot.typed)->GetDevice(&owner);
  else if(token.kind==uint16_t(Kind::IndexBuffer))
    hr=static_cast<IDirect3DIndexBuffer9*>(slot.typed)->GetDevice(&owner);
  else
    hr=static_cast<IDirect3DTexture9*>(slot.typed)->GetDevice(&owner);
  const bool valid=SUCCEEDED(hr) && sameDevice(device,owner);
  if(owner)owner->Release();
  return valid;
}
Delivery __cdecl submit(IDirect3DDevice9* device,
    const uint8_t* borrowed,uint32_t bytes,const BlockHeader* trusted,
    uint32_t grantedCapacity,uint32_t negotiatedCaps,const Registry* provider,
    RecordResult* results,uint32_t capacity,uint32_t* executed) {
  if(executed)*executed=0;
  if(!device||!borrowed||!trusted||!provider||!provider->resolvePin||
     !provider->releasePin || provider->size!=sizeof(Registry)||
     provider->reserved || !results || !executed || !capacity)
    return Delivery::PreflightRejectedNoEffects;
  if(!envelope(borrowed,bytes,*trusted,grantedCapacity,negotiatedCaps))
    return Delivery::PreflightRejectedNoEffects;
  DecodedBatch decoded{};
  if(decodeOnce(borrowed,bytes,*trusted,decoded)!=Delivery::Accepted ||
     !decoded.count||decoded.count>capacity)
    return Delivery::PreflightRejectedNoEffects;
  // Unlike the original native v5 routine, decodeOnce already caches the
  // authoritative record headers, body addresses and UIDs; do not decode again.
  ScopedPins pins(provider);
  std::array<int32_t,MaxRecords> resourceIndex{};
  resourceIndex.fill(-1);
  // Pre-resolve ALL resources before any state mutation; including the last.
  for(uint32_t i=0;i<decoded.count;++i) {
    const auto& r=decoded.records[i];
    const auto op=r.opcode;
    if(i && r.uid<=decoded.records[i-1].uid)
      return Delivery::PreflightRejectedNoEffects;
    if(op==Opcode::BindVB||op==Opcode::BindIB||op==Opcode::BindTexture) {
      ResourceToken token{};std::memcpy(&token,r.payload,sizeof(token));
      if(pins.count>=MaxRecords)return Delivery::PreflightRejectedNoEffects;
      Pinned& dst=pins.values[pins.count];
      // Advance count BEFORE resolve so a failed partial pin is released.
      resourceIndex[i]=int32_t(pins.count++);
      if(!pinResource(provider,token,device,dst))
        return Delivery::PreflightRejectedNoEffects;
    }
  }
  // No callback on this path has invoked any D3D9 mutating setter.
  for(uint32_t i=0;i<decoded.count;++i) {
    const auto& r=decoded.records[i];
    HRESULT hr=E_INVALIDARG;
    switch(r.opcode) {
      case Opcode::BindVB: {
        BindVB args{};std::memcpy(&args,r.payload,sizeof(args));
        auto* vb=static_cast<IDirect3DVertexBuffer9*>(
             pins.values[size_t(resourceIndex[i])].typed);
        hr=device->SetStreamSource(args.stream,vb,args.offset,args.stride);
        break;
      }
      case Opcode::BindIB: {
        auto* ib=static_cast<IDirect3DIndexBuffer9*>(
             pins.values[size_t(resourceIndex[i])].typed);
        hr=device->SetIndices(ib);break;
      }
      case Opcode::BindTexture: {
        BindTexture args{};std::memcpy(&args,r.payload,sizeof(args));
        auto* texture=static_cast<IDirect3DTexture9*>(
             pins.values[size_t(resourceIndex[i])].typed);
        hr=device->SetTexture(args.stage,texture);break;
      }
      case Opcode::SetVSFloat:
      case Opcode::SetPSFloat: {
        FloatRange range{};std::memcpy(&range,r.payload,sizeof(range));
        std::array<float,64> values{}; // bound by M100 <=16 float4
        std::memcpy(values.data(),r.payload+sizeof(range),
                    size_t(range.registerCount)*16);
        hr=r.opcode==Opcode::SetVSFloat
           ?device->SetVertexShaderConstantF(range.startRegister,
                                              values.data(),range.registerCount)
           :device->SetPixelShaderConstantF(range.startRegister,
                                             values.data(),range.registerCount);
        break;
      }
      case Opcode::DrawIndexed: {
        DrawIndexed d{};std::memcpy(&d,r.payload,sizeof(d));
        hr=device->DrawIndexedPrimitive(D3DPRIMITIVETYPE(d.primitiveType),
                 d.baseVertex,d.minVertex,d.numVertices,
                 d.startIndex,d.primitiveCount);break;
      }
      default:return Delivery::PartialExecutionStopNoReplay;
    }
    results[i].uid=r.uid;
    results[i].hresult=uint32_t(hr);
    if(FAILED(hr)) {
      // Any earlier mutation may have reached DXVK; DO NOT scalar replay.
      return hr==D3DERR_DEVICELOST?Delivery::DeviceLost:
             Delivery::PartialExecutionStopNoReplay;
    }
    *executed=i+1;
  }
  return Delivery::Accepted;
}
} // namespace

extern "C" __declspec(dllexport)
const ldb_s1m103::Receiver* __cdecl
LdbDxvkM103QueryDirectSpanReceiverV1(uint32_t abi,uint32_t fingerprint) {
  static const ldb_s1m103::Receiver candidate{
    sizeof(ldb_s1m103::Receiver),
    ldb_s1m103::NativeAbi,ldb_s1m103::Fingerprint,0,
    ldb_m100::MaxRecords,ldb_m100::MaxRecords,&submit};
  return abi==ldb_s1m103::NativeAbi &&
         fingerprint==ldb_s1m103::Fingerprint?&candidate:nullptr;
}

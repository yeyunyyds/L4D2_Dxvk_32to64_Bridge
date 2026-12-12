// SPDX-License-Identifier: MIT
// M103: experimental real DXVK D3D9 receiver consuming original borrowed
// M100 v1 bytes; 1 structural decoding pass, no Host scalar replay.
// Must be compiled INSIDE the custom official DXVK 2.6.1 d3d9 DLL.
#include "m103_m105_consume.h"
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
struct Proof {
  const ldb_m105::DeviceKey& key;
  const ldb_m105::ResourceApi& api;
  ldb_m105::PinnedResource pins[MaxRecords]{};
  Costs* costs;
};
struct Sample {
  Costs* costs;
  uint64_t Costs::*field;
  ULONG64 start=0;
  Sample(Costs* c,uint64_t Costs::*f):costs(c),field(f) {
    if(costs && !QueryThreadCycleTime(GetCurrentThread(),&start))
      costs->clockFailed=true;
  }
  ~Sample() {
    if(!costs)return;
    ULONG64 end=0;
    if(!QueryThreadCycleTime(GetCurrentThread(),&end) || end<start)
      costs->clockFailed=true;
    else costs->*field+=end-start;
  }
};
struct Pinned {
  IUnknown* providerRef=nullptr; // one ref owned by S3 until ReleasePin
  IUnknown* typed=nullptr;       // typed QI reference, released on return
};
struct ScopedPins {
  const Registry* provider;
  std::array<Pinned,MaxRecords> values{};
  uint32_t count=0;
  Proof* proof;
  ScopedPins(const Registry* p,Proof* checked):provider(p),proof(checked) {}
  ~ScopedPins() {
    Sample sample(proof?proof->costs:nullptr,&Costs::release);
    for(uint32_t i=0;i<count;++i) {
      if(values[i].typed)values[i].typed->Release();
      if(proof) {
        if(values[i].providerRef)
          proof->api.releasePin(proof->api.context,proof->key,&proof->pins[i]);
      } else if(values[i].providerRef) {
        provider->releasePin(provider->context,values[i].providerRef);
      }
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
                 IDirect3DDevice9* device,Pinned& slot,Proof* proof,uint32_t index) {
  Costs* costs=proof?proof->costs:nullptr;
  const IID* id=nullptr;
  switch(Kind(token.kind)) {
    case Kind::VertexBuffer:id=&IID_IDirect3DVertexBuffer9;break;
    case Kind::IndexBuffer:id=&IID_IDirect3DIndexBuffer9;break;
    case Kind::Texture2D:id=&IID_IDirect3DTexture9;break;
    default:return false;
  }
  // The S3 provider guarantees a strong x64 ref and generation/epoch match;
  // S1 independently verifies the actual COM type and owning device.
  if(proof) {
    Sample sample(costs,&Costs::resolve);
    if(costs)++costs->pinCalls;
    auto& pin=proof->pins[index];
    if(!proof->api.resolveAndPin(proof->api.context,proof->key,token,&pin))
      return false;
    slot.providerRef=static_cast<IUnknown*>(pin.hostLocalObject);
    if(!slot.providerRef) {
      proof->api.releasePin(proof->api.context,proof->key,&pin);
      return false;
    }
    if(pin.hostDeviceId!=proof->key.hostDeviceId)return false;
  } else if(!provider->resolvePin(provider->context,&token,device,
                                  &slot.providerRef) || !slot.providerRef)
    return false;
  Sample sample(costs,&Costs::comChecks);
  if(costs)++costs->qiCalls;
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
  if(costs && SUCCEEDED(hr) && owner)costs->qiCalls+=2;
  const bool valid=SUCCEEDED(hr) && sameDevice(device,owner);
  if(owner)owner->Release();
  return valid;
}
Delivery submitImpl(IDirect3DDevice9* device,
    const uint8_t* borrowed,uint32_t bytes,const BlockHeader* trusted,
    uint32_t grantedCapacity,uint32_t negotiatedCaps,const Registry* provider,
    RecordResult* results,uint32_t capacity,uint32_t* executed,Proof* proof) {
  if(executed)*executed=0;
  if(!device||!borrowed||!trusted||!results||!executed||!capacity)
    return Delivery::PreflightRejectedNoEffects;
  if(!proof && (!provider||!provider->resolvePin||!provider->releasePin||
                provider->size!=sizeof(Registry)||provider->reserved))
    return Delivery::PreflightRejectedNoEffects;
  if(negotiatedCaps!=SupportedCapabilities ||
     !envelope(borrowed,bytes,*trusted,grantedCapacity,negotiatedCaps))
    return Delivery::PreflightRejectedNoEffects;
  BlockHeader actual{};
  std::memcpy(&actual,borrowed,sizeof(actual));
  if(actual.requiredCaps!=SupportedCapabilities ||
     actual.recordCount!=trusted->recordCount ||
     actual.firstSequence>UINT64_MAX-actual.recordCount)
    return Delivery::PreflightRejectedNoEffects;
  Costs* costs=proof?proof->costs:nullptr;
  DecodedBatch decoded{};
  {
    Sample sample(costs,&Costs::decodeWithFnv);
    if(costs)++costs->decodeCalls;
    if(decodeOnce(borrowed,bytes,*trusted,decoded)!=Delivery::Accepted ||
       !decoded.count||decoded.count>capacity)
      return Delivery::PreflightRejectedNoEffects;
  }
  if(costs) {
    costs->records=decoded.count;
    costs->descriptorBytes=sizeof(decoded);
    costs->fnvBytes=actual.payloadBytes;
    costs->pinStorageBytes=sizeof(ScopedPins)+sizeof(proof->pins);
    costs->indexBytes=sizeof(int32_t)*MaxRecords;
  }
  if(proof) {
    // UID authority is the old queue, never a new counter or a Host body scan.
    Sample sample(costs,&Costs::verifyUid);
    for(uint32_t i=0;i<decoded.count;++i) {
      if(costs)++costs->uidChecks;
      if(!proof->api.verifyOriginalUid(proof->api.context,proof->key,
           trusted->firstSequence+i,decoded.records[i].uid))
        return Delivery::PreflightRejectedNoEffects;
    }
  }
  // Unlike the original native v5 routine, decodeOnce already caches the
  // authoritative record headers, body addresses and UIDs; do not decode again.
  ScopedPins pins(provider,proof);
  std::array<int32_t,MaxRecords> resourceIndex{};
  resourceIndex.fill(-1);
  // Pre-resolve ALL resources before any state mutation; including the last.
  for(uint32_t i=0;i<decoded.count;++i) {
    const auto& r=decoded.records[i];
    const auto op=r.opcode;
    if(!proof && i && r.uid<=decoded.records[i-1].uid)
      return Delivery::PreflightRejectedNoEffects;
    if(op==Opcode::BindVB||op==Opcode::BindIB||op==Opcode::BindTexture) {
      ResourceToken token{};std::memcpy(&token,r.payload,sizeof(token));
      if(pins.count>=MaxRecords)return Delivery::PreflightRejectedNoEffects;
      Pinned& dst=pins.values[pins.count];
      // Advance count BEFORE resolve so a failed partial pin is released.
      resourceIndex[i]=int32_t(pins.count++);
      if(!pinResource(provider,token,device,dst,proof,pins.count-1))
        return Delivery::PreflightRejectedNoEffects;
    }
  }
  Sample applying(costs,&Costs::apply);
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
Delivery __cdecl submit(IDirect3DDevice9* device,const uint8_t* borrowed,
    uint32_t bytes,const BlockHeader* trusted,uint32_t grantedCapacity,
    uint32_t negotiatedCaps,const Registry* provider,RecordResult* results,
    uint32_t capacity,uint32_t* executed) {
  return submitImpl(device,borrowed,bytes,trusted,grantedCapacity,
      negotiatedCaps,provider,results,capacity,executed,nullptr);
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

// Exact M105 callback signature; the original Host still owns device binding,
// ordered queue authorization, slot transitions and the only completion ACK.
extern "C" __declspec(dllexport) ldb_m100::Delivery __cdecl
LdbDxvkM103ConsumeVerifiedM105V1(void* ctx,const ldb_m105::DeviceKey& key,
    const uint8_t* bytes,uint32_t size,const ldb_m100::BlockHeader& h,
    const ldb_m105::ResourceApi& api) {
  using namespace ldb_m105;
  auto* c=static_cast<ldb_s1m103::VerifiedContext*>(ctx);
  constexpr auto reject=ldb_m100::Delivery::PreflightRejectedNoEffects;
  if(!c||c->size!=sizeof(*c))return reject;
  c->executed=0;
  if(c->costs)*c->costs={};
  if(!v1Ready(c->handshake,CanonicalM100V1Fingerprint) ||
     !api.verifyOriginalUid || !api.resolveAndPin || !api.releasePin ||
     !key.sessionNonce || !key.streamId || !key.deviceEpoch || !key.hostDeviceId ||
     key.sessionNonce!=c->binding.sessionNonce || key.streamId!=c->binding.streamId ||
     key.deviceEpoch!=c->binding.deviceEpoch || key.hostDeviceId!=c->binding.hostDeviceId ||
     key.sessionNonce!=h.sessionNonce || key.streamId!=h.streamId ||
     key.deviceEpoch!=h.deviceEpoch || h.requiredCaps!=FullV1Capabilities ||
     h.reservedCapacity>ldb_m100::MaxBlockBytes)return reject;
  Proof proof{key,api,{},c->costs};
  return submitImpl(c->device,bytes,size,&h,h.reservedCapacity,
      FullV1Capabilities,nullptr,c->results,c->capacity,&c->executed,&proof);
}
static_assert(std::is_same<decltype(&LdbDxvkM103ConsumeVerifiedM105V1),
              ldb_m105::ConsumeBorrowedFn>::value,"M105 receiver signature drift");

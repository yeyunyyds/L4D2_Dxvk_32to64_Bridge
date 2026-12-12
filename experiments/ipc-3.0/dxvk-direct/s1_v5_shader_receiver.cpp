// SPDX-License-Identifier: MIT
// S1 research-only DXVK ABI v5: typed textures + VS/PS float constants.
// Original resource IDs are resolved to actual COM pointers inside x64 only.
#include "d3d9_device.h"
#include "s1_v5_shader_receiver.h"
#include <array>
#include <cstring>

namespace {
using namespace ldb_s1v5;
struct Validated {
  ResourceRef key{};
  void* typed=nullptr; // QI holds a reference until the entire batch returns.
  IDirect3DDevice9* owner=nullptr;
};
struct ScopedRefs {
  std::array<Validated,MaxRefs> entries{};
  uint32_t count=0;
  ~ScopedRefs() {
    for(uint32_t i=0;i<count;++i) {
      if(entries[i].typed)
        reinterpret_cast<IUnknown*>(entries[i].typed)->Release();
      if(entries[i].owner)entries[i].owner->Release();
    }
  }
};
bool sameIdentity(IDirect3DDevice9* a,IDirect3DDevice9* b) {
  if(!a||!b)return false;
  IUnknown* pa=nullptr,*pb=nullptr;
  HRESULT ra=a->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&pa));
  HRESULT rb=b->QueryInterface(IID_IUnknown,reinterpret_cast<void**>(&pb));
  const bool equal=SUCCEEDED(ra)&&SUCCEEDED(rb)&&pa==pb;
  if(pa)pa->Release();
  if(pb)pb->Release();
  return equal;
}
bool resolve(Validated& e) {
  if(!e.key.hostLocal || !e.key.id)return false;
  const IID* iid=nullptr;
  switch(e.key.kind) {
    case VertexBuffer:iid=&__uuidof(IDirect3DVertexBuffer9);break;
    case IndexBuffer:iid=&__uuidof(IDirect3DIndexBuffer9);break;
    case VertexProgram:iid=&__uuidof(IDirect3DVertexShader9);break;
    case PixelProgram:iid=&__uuidof(IDirect3DPixelShader9);break;
    case TextureKind:iid=&__uuidof(IDirect3DBaseTexture9);break;
    default:return false;
  }
  if(FAILED(e.key.hostLocal->QueryInterface(*iid,&e.typed))||!e.typed)return false;
  switch(e.key.kind) {
    case VertexBuffer:
      return SUCCEEDED(static_cast<IDirect3DVertexBuffer9*>(e.typed)->GetDevice(&e.owner));
    case IndexBuffer:
      return SUCCEEDED(static_cast<IDirect3DIndexBuffer9*>(e.typed)->GetDevice(&e.owner));
    case VertexProgram:
      return SUCCEEDED(static_cast<IDirect3DVertexShader9*>(e.typed)->GetDevice(&e.owner));
    case PixelProgram:
      return SUCCEEDED(static_cast<IDirect3DPixelShader9*>(e.typed)->GetDevice(&e.owner));
    case TextureKind:
      return SUCCEEDED(static_cast<IDirect3DBaseTexture9*>(e.typed)->GetDevice(&e.owner));
    default:return false;
  }
}
bool preflight(const uint8_t* raw,uint32_t length,uint32_t records,uint32_t deviceId,
    const ResourceRef* resources,uint32_t resourceCount,
    IDirect3DDevice9* device,ScopedRefs& out) {
  if(resourceCount>MaxRefs || (resourceCount && !resources))return false;
  for(uint32_t i=0;i<resourceCount;++i) {
    const ResourceRef ref=resources[i];
    if(!ref.id || !ref.hostLocal)return false;
    for(uint32_t j=0;j<i;++j)
      if(ref.id==resources[j].id && ref.kind==resources[j].kind)return false;
    out.entries[i].key=ref;
    out.count=i+1;
    if(!resolve(out.entries[i]) || !sameIdentity(device,out.entries[i].owner))
      return false;
  }
  bool haveDraw=false;
  uint32_t cursor=0;
  for(uint32_t i=0;i<records;++i) {
    if(cursor>length || length-cursor<sizeof(Record))return false;
    Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=sizeof(h);
    if(h.lane!=ldb_c45::NativeLane || h.object!=deviceId ||
       h.bytes>length-cursor || !payloadValid(h.opcode,raw+cursor,h.bytes))
      return false;
    // All command bytes/lengths are fully checked by payloadValid above.
    // ShaderConstantF can carry 232 bytes but never references a resource;
    // do not zero/copy a 256-byte temporary for each native record.
    const auto type=resourceKind(h.opcode);
    if(type) {
      uint32_t data[6]{};
      if(h.bytes>sizeof(data))return false;
      std::memcpy(data,raw+cursor,h.bytes);
      const uint32_t id=resourceId(h.opcode,data);
      if(id) {
        bool found=false;
        for(uint32_t j=0;j<out.count;++j) {
          if(out.entries[j].key.id==id &&
             out.entries[j].key.kind==type) {found=true;break;}
        }
        if(!found)return false; // DO NOT execute partial native prefix.
      }
    }
    haveDraw |= h.opcode==ldb_c50::DrawPrimitive ||
                h.opcode==ldb_c50::DrawIndexedPrimitive;
    cursor+=h.bytes;
  }
  return haveDraw && cursor==length;
}
Status __cdecl submit(IDirect3DDevice9* device,uint32_t object,
    const uint8_t* raw,uint32_t length,uint32_t count,
    const ResourceRef* resourceRefs,uint32_t resourceCount,
    PerRecordResult* result,uint32_t capacity,uint32_t* executed) {
  if(executed)*executed=0;
  if(!device || !raw || !result || !executed || !count ||
     count>MaxRecords || capacity<count || !length ||
     length>count*(sizeof(Record)+ldb_c50::MaxRecordBytes))
    return Status::BadInput;
  IDirect3DDevice9Ex* marker=nullptr;
  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,
       reinterpret_cast<void**>(&marker)))||!marker)return Status::WrongDevice;
  ScopedRefs refs{};
  if(!preflight(raw,length,count,object,resourceRefs,resourceCount,device,refs)) {
    marker->Release();
    return Status::Unsupported;
  }
  auto* concrete=static_cast<dxvk::D3D9DeviceEx*>(marker);
  Status outcome=Status::Ok;
  try {
    std::array<ldb_s1v5::ResourceRef,MaxRefs> validated{};
    // The indexed array now contains authenticated, typed DXVK pointers
    // valid only for the synchronous receiver invocation.
    for(uint32_t i=0;i<refs.count;++i) {
      validated[i]=refs.entries[i].key;
      validated[i].hostLocal=reinterpret_cast<IUnknown*>(refs.entries[i].typed);
    }
    concrete->S1ApplyNativeShaderTextureDrawBatch(raw,count,
       validated.data(),refs.count,result,executed);
  }catch(...){
    // No replay if any Draw/state may already be in DXVK's CS stream.
    outcome=Status::PartialFailure;
  }
  marker->Release();
  return outcome;
}
} // anonymous namespace

extern "C" __declspec(dllexport)
const ldb_s1v5::ReceiverV5* __cdecl LdbDxvkQueryShaderTextureDrawBatchV5(
    uint32_t abi,uint32_t fingerprint) {
  static const ReceiverV5 receiver{
    sizeof(ReceiverV5),Abi,Fingerprint,0,
    ldb_c50::RenderState,ldb_c50::SamplerState,
    ldb_c50::DrawPrimitive,ldb_c50::DrawIndexedPrimitive,
    ldb_c51::StreamSource,ldb_c51::Indices,
    ldb_c51::VertexShader,ldb_c51::PixelShader,
    Texture,VertexConstF,PixelConstF,0,MaxRecords,MaxRefs,&submit};
  return abi==Abi && fingerprint==Fingerprint?&receiver:nullptr;
}

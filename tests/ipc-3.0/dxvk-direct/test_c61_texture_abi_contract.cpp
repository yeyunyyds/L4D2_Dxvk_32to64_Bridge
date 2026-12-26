// SPDX-License-Identifier: MIT
// C61 future v4 ABI: contract-only test, no DXVK DLL or real Host activation.
// Real texture COM lifetime is in C60; true direct SetTexture needs v4 DXVK.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <stdexcept>
#include <unordered_map>
#include <vector>
#include "c61_host_texture_snapshot_contract.h"

namespace {
void require(bool pass,const char* msg) {
  if(!pass)throw std::runtime_error(msg);
}
using Resources=std::unordered_map<uint32_t,IDirect3DResource9*>;
using VertexShaders=std::unordered_map<uint32_t,IDirect3DVertexShader9*>;
using PixelShaders=std::unordered_map<uint32_t,IDirect3DPixelShader9*>;
struct Batch {
  std::vector<uint8_t> bytes;
  uint32_t count=0;
  void append(uint16_t op,std::initializer_list<uint32_t> words) {
    require(words.size()==ldb_c61::words(op),"C61 Native record body width");
    const ldb_c61::Record r{op,ldb_c45::NativeLane,
       100+count,999,static_cast<uint32_t>(words.size()*4)};
    const size_t off=bytes.size();
    bytes.resize(off+sizeof(r)+words.size()*4);
    std::memcpy(bytes.data()+off,&r,sizeof(r));
    std::memcpy(bytes.data()+off+sizeof(r),words.begin(),words.size()*4);
    ++count;
  }
};
bool snap(const Batch& b,const Resources& resources,
          const VertexShaders& vs,const PixelShaders& ps,
          ldb_c61::Snapshot& result) {
  return ldb_c61::build(b.bytes.data(),
      static_cast<uint32_t>(b.bytes.size()),b.count,resources,vs,ps,result);
}
IUnknown* get(const ldb_c61::Snapshot& a,uint32_t id,uint32_t kind) {
  for(uint32_t i=0;i<a.count;++i)
    if(a.refs[i].id==id && a.refs[i].kind==kind)
      return a.refs[i].hostLocal;
  return nullptr;
}
}
int main() {
  try {
    // Address tokens ONLY; no COM method called in this contract test.
    alignas(void*) std::array<uint8_t,64> oldTexture{},newTexture{},vertex{},index{};
    auto* oldTex=reinterpret_cast<IDirect3DResource9*>(oldTexture.data());
    auto* newTex=reinterpret_cast<IDirect3DResource9*>(newTexture.data());
    auto* vb=reinterpret_cast<IDirect3DResource9*>(vertex.data());
    auto* ib=reinterpret_cast<IDirect3DResource9*>(index.data());
    Resources resources{{41,oldTex},{42,vb},{43,ib}};
    VertexShaders shaders{};
    PixelShaders pixels{};
    require(ldb_c61::Abi==4 && ldb_c51::Abi==3 &&
            ldb_c61::Fingerprint!=ldb_c51::Fingerprint,
            "C61 v4 must not silently alter v3");
    require(ldb_c61::Texture==113 &&
            ldb_c61::words(ldb_c61::Texture)==2 &&
            ldb_c61::resourceKind(ldb_c61::Texture)==ldb_c61::TextureKind,
            "C61 texture opcode or field count drift");
    Batch input{};
    input.append(ldb_c61::Texture,{0,41});
    input.append(ldb_c61::Texture,{0,41}); // same texture deduplicated
    input.append(ldb_c51::StreamSource,{0,42,0,24});
    input.append(ldb_c51::Indices,{43});
    input.append(ldb_c50::DrawIndexedPrimitive,{4,0,0,3,0,1});
    ldb_c61::Snapshot before{};
    require(snap(input,resources,shaders,pixels,before) && before.count==3,
            "C61 live texture VB IB resource snapshot or dedup failure");
    require(get(before,41,ldb_c61::TextureKind)==
              static_cast<IUnknown*>(oldTex),
            "C61 original texture ID failed");
    require(get(before,42,ldb_c51::VertexBuffer)==
              static_cast<IUnknown*>(vb),
            "C61 legacy v3 VB mapping drift");
    std::puts("C61_TYPED_TEXTURE_SNAPSHOT_AND_V3_COMMAND_COMPAT_PASS");
    resources.erase(41);
    ldb_c61::Snapshot after{};
    require(!snap(input,resources,shaders,pixels,after),
            "C61 released texture ID accepted");
    std::puts("C61_RELEASED_TEXTURE_ID_FAIL_CLOSED_PASS");
    resources[41]=newTex;
    require(snap(input,resources,shaders,pixels,after)&&after.count==3,
            "C61 recycled numeric ID rejected");
    require(get(after,41,ldb_c61::TextureKind)==
              static_cast<IUnknown*>(newTex) &&
            get(after,41,ldb_c61::TextureKind)!=
              get(before,41,ldb_c61::TextureKind),
            "C61 stale texture object cached across batches");
    std::puts("C61_RECYCLED_TEXTURE_ID_NEW_POINTER_PASS");
    resources.clear();
    require(!snap(input,resources,shaders,pixels,after),
            "C61 texture after simulated Reset must reject");
    std::puts("C61_RESET_EPOCH_CLEARED_MAP_REJECT_PASS");
    // The null texture unbind is legal and must never require a resource
    // entry or produce a bogus x64 nullptr entry in the side-car table.
    Batch unbind{};
    unbind.append(ldb_c61::Texture,{0,0});
    unbind.append(ldb_c50::DrawPrimitive,{4,0,1});
    require(snap(unbind,resources,shaders,pixels,after)&&after.count==0,
            "C61 null texture unbind rejected/created bogus ref");
    std::puts("C61_NULL_TEXTURE_BIND_NO_REF_PASS");
    // A bogus Native length or trailing bytes is an atomic reject.
    auto malformed=input;
    malformed.bytes.push_back(0);
    resources={{41,newTex},{42,vb},{43,ib}};
    require(!snap(malformed,resources,shaders,pixels,after),
            "C61 trailing resource packet bytes accepted");
    malformed=input;
    auto* header=reinterpret_cast<ldb_c61::Record*>(malformed.bytes.data());
    header->bytes=0xffffffffu;
    require(!snap(malformed,resources,shaders,pixels,after),
            "C61 malformed texture packet header accepted");
    std::puts("C61_MALFORMED_NATIVE_TEXTURE_REJECT_PASS");
    std::puts("C61_V4_TEXTURE_ABI_AND_LIFETIME_CONTRACT_PASS");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"C61_V4_TEXTURE_CONTRACT_FAIL %s\n",e.what());
    return 1;
  }
}

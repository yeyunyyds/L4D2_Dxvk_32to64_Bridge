// SPDX-License-Identifier: MIT
// C56: exact shared C53 Host resource snapshot epoch semantics.
// Test resources are address tokens only; no COM method is ever called here.
// Production DXVK's scoped QI/owner validation is covered in C51/C54.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
#include <unordered_map>
#include <vector>
#include "../../experiments/ipc-3.0/dxvk-direct/c53_host_resource_snapshot.h"

namespace {
void ok(bool condition,const char* reason) {
  if(!condition) throw std::runtime_error(reason);
}
using Res=std::unordered_map<uint32_t,IDirect3DResource9*>;
using Vs=std::unordered_map<uint32_t,IDirect3DVertexShader9*>;
using Ps=std::unordered_map<uint32_t,IDirect3DPixelShader9*>;
struct Batch {
  std::vector<uint8_t> raw;
  uint32_t count=0;
  void append(uint16_t opcode,std::initializer_list<uint32_t> fields) {
    ok(fields.size()==ldb_c51::words(opcode),"bad test record width");
    const ldb_c51::Record record{opcode,ldb_c45::NativeLane,100+count,
                                  900,static_cast<uint32_t>(fields.size()*4)};
    const size_t old=raw.size();
    raw.resize(old+sizeof(record)+fields.size()*sizeof(uint32_t));
    std::memcpy(raw.data()+old,&record,sizeof(record));
    std::memcpy(raw.data()+old+sizeof(record),fields.begin(),
                fields.size()*sizeof(uint32_t));
    ++count;
  }
};
ldb_c53::Snapshot snapshot(const Batch& batch,const Res& res,
                            const Vs& vs,const Ps& ps,bool expected=true) {
  ldb_c53::Snapshot out{};
  const bool result=ldb_c53::build(batch.raw.data(),
               static_cast<uint32_t>(batch.raw.size()),batch.count,
               res,vs,ps,out);
  ok(result==expected,"shared C53 Host resource map acceptance mismatch");
  if(!result)ok(out.count<=ldb_c51::MaxRefs,"bad failed-snapshot count");
  return out;
}
void reference(const ldb_c53::Snapshot& snap,uint32_t id,uint32_t kind,
               IUnknown* expected) {
  for(uint32_t i=0;i<snap.count;++i)
    if(snap.refs[i].id==id && snap.refs[i].kind==kind) {
      ok(snap.refs[i].hostLocal==expected,"stale/foreign resource pointer");
      return;
    }
  throw std::runtime_error("resource ID/type missing from snapshot");
}
}
int main() {
  try {
    // These live stack addresses are deliberately not COM objects. We only
    // compare the Host-local pointer values; no QI/GetDevice/Release occurs.
    alignas(void*) std::array<uint8_t,64> oldBuffer{},newBuffer{},index{},shader{};
    auto* original=reinterpret_cast<IDirect3DResource9*>(oldBuffer.data());
    auto* recycled=reinterpret_cast<IDirect3DResource9*>(newBuffer.data());
    auto* indices=reinterpret_cast<IDirect3DResource9*>(index.data());
    auto* vertexShader=reinterpret_cast<IDirect3DVertexShader9*>(shader.data());
    Res resources{{21,original},{22,indices}};
    Vs vs{{70,vertexShader}};
    Ps ps{};
    Batch first{};
    first.append(ldb_c51::StreamSource,{0,21,0,20});
    first.append(ldb_c51::Indices,{22});
    first.append(ldb_c51::StreamSource,{0,21,0,20}); // dedup
    first.append(ldb_c51::VertexShader,{70});
    first.append(ldb_c50::DrawIndexedPrimitive,{4,0,0,3,0,1});
    const auto a=snapshot(first,resources,vs,ps);
    ok(a.count==3,"distinct typed snapshot count");
    reference(a,21,ldb_c51::VertexBuffer,static_cast<IUnknown*>(original));
    reference(a,22,ldb_c51::IndexBuffer,static_cast<IUnknown*>(indices));
    reference(a,70,ldb_c51::VertexProgram,static_cast<IUnknown*>(vertexShader));
    std::puts("C56_SOURCE_SHARED_SNAPSHOT_DEDUP_PASS");

    // Real Release barrier: Host table no longer owns ID 21, so a fresh
    // Native batch that refers to it must fail closed, BEFORE any DXVK call.
    resources.erase(21);
    snapshot(first,resources,vs,ps,false);
    std::puts("C56_AFTER_RELEASE_STALE_ID_REJECT_PASS");

    // Recycled numerical ID MUST resolve to the new object on the next
    // batch, not a stale pointer cached from a previous successful batch.
    resources[21]=recycled;
    const auto b=snapshot(first,resources,vs,ps);
    ok(b.count==a.count,"recycled ID distinct mapping count");
    reference(b,21,ldb_c51::VertexBuffer,static_cast<IUnknown*>(recycled));
    ok(b.refs[0].hostLocal!=a.refs[0].hostLocal,"reused id held old pointer");
    std::puts("C56_SAME_NUMERIC_ID_NEW_HOST_OBJECT_PASS");

    // A per-device Reset barrier clears every map. The same packet cannot
    // run against a freed device-era resource even if its ID is unchanged.
    resources.clear();
    vs.clear();
    snapshot(first,resources,vs,ps,false);
    std::puts("C56_RESET_CLEARED_MAP_REJECT_PASS");
    resources[21]=recycled;
    resources[22]=indices;
    vs[70]=vertexShader;
    reference(snapshot(first,resources,vs,ps),21,ldb_c51::VertexBuffer,
              static_cast<IUnknown*>(recycled));

    // Wrong type and missing typed maps must reject, not coerce a buffer
    // ID or retrieve a vertex shader from an unrelated resource table.
    Batch wrong{};
    wrong.append(ldb_c51::PixelShader,{70});
    wrong.append(ldb_c50::DrawPrimitive,{4,0,1});
    snapshot(wrong,resources,vs,ps,false);
    std::puts("C56_TYPED_MAP_MISMATCH_REJECT_PASS");

    // Native byte length must be exact. No prefix acceptance or overread.
    auto malformed=first;
    malformed.raw.push_back(0);
    snapshot(malformed,resources,vs,ps,false);
    malformed=first;
    auto* h=reinterpret_cast<ldb_c51::Record*>(malformed.raw.data());
    h->lane=ldb_c45::NativeLane+1;
    snapshot(malformed,resources,vs,ps,false);
    malformed=first;
    h=reinterpret_cast<ldb_c51::Record*>(malformed.raw.data());
    h->bytes=UINT32_MAX;
    snapshot(malformed,resources,vs,ps,false);
    std::puts("C56_MALFORMED_NATIVE_FAIL_CLOSED_PASS");
    std::puts("C56_HOST_RESOURCE_EPOCH_MAP_SEMANTICS_PASS");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"C56_HOST_RESOURCE_EPOCH_FAIL %s\n",e.what());
    return 1;
  }
}

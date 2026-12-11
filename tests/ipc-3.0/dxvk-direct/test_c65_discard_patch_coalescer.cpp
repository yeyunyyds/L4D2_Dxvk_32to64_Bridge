// SPDX-License-Identifier: MIT
// Conservative CPU-only equivalence model; does NOT prove D3D9 GPU-visible
// semantics, residency, performance, partial failures or in-game safety.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include "c65_discard_patch_coalescer.h"
namespace {
void require(bool good,const char* reason){
  if(!good)throw std::runtime_error(reason);
}
struct V { float x,y,z,rhw;uint32_t color; };
const V triangle[3]={
  {14.5f,14.5f,.5f,1.f,0xffe02828u},
  {112.5f,14.5f,.5f,1.f,0xff2250e8u},
  {64.5f,111.5f,.5f,1.f,0xff45cc38u}
};
const uint16_t indices[3]={0,1,2};
using ldb_c65::Input;
using ldb_c65::Output;
void run() {
  std::vector<std::vector<uint8_t>> owned;
  std::vector<Input> input;
  owned.reserve(32);input.reserve(32);
  auto append=[&](uint32_t id,uint32_t kind,uint32_t offset,
                  uint32_t flags,const void* bytes,uint32_t size){
    const auto* src=static_cast<const uint8_t*>(bytes);
    owned.emplace_back(src,src+size);
    input.push_back({id,kind,offset,size,flags,owned.back().data()});
  };
  append(41,ldb_c62::VertexBuffer,0,D3DLOCK_DISCARD,triangle,sizeof(triangle));
  append(42,ldb_c62::IndexBuffer,0,D3DLOCK_DISCARD,indices,sizeof(indices));
  for(unsigned i=0;i<3;++i) {
    const auto* c=reinterpret_cast<const uint8_t*>(&triangle[i].color);
    for(unsigned part=0;part<2;++part)
      append(41,ldb_c62::VertexBuffer,
             i*sizeof(V)+offsetof(V,color)+2*part,
             D3DLOCK_NOOVERWRITE,c+2*part,2);
    append(42,ldb_c62::IndexBuffer,2*i,D3DLOCK_NOOVERWRITE,indices+i,2);
  }
  for(unsigned i=0;i<8;++i){
    const unsigned index=i%3,byte=i%4;
    const auto* color=reinterpret_cast<const uint8_t*>(&triangle[index].color);
    append(41,ldb_c62::VertexBuffer,
      index*sizeof(V)+offsetof(V,color)+byte,
      D3DLOCK_NOOVERWRITE,color+byte,1);
  }
  require(input.size()==19,"expected 19 original distinct Unlock records");
  std::vector<Output> compressed;
  require(ldb_c65::coalesce(input.data(),uint32_t(input.size()),compressed)
          ==ldb_c65::Status::Safe && compressed.size()==2,
          "C65 19-to-2 conservative coalescing failed");
  // Compare reference byte-accurate sequential mapping against the two
  // merged effective DISCARD updates on the same initialized intervals.
  std::array<uint8_t,sizeof(triangle)> refVB{},mergedVB{};
  std::array<uint8_t,sizeof(indices)> refIB{},mergedIB{};
  refVB.fill(0x81);refIB.fill(0x81);
  mergedVB.fill(0x81);mergedIB.fill(0x81);
  for(const auto& p:input) {
    if(p.kind==ldb_c62::VertexBuffer) {
      if(p.flags==D3DLOCK_DISCARD)refVB.fill(0x81);
      std::memcpy(refVB.data()+p.offset,p.bytes,p.length);
    }else{
      if(p.flags==D3DLOCK_DISCARD)refIB.fill(0x81);
      std::memcpy(refIB.data()+p.offset,p.bytes,p.length);
    }
  }
  for(const auto& p:compressed) {
    if(p.kind==ldb_c62::VertexBuffer) {
      if(p.flags==D3DLOCK_DISCARD)mergedVB.fill(0x81);
      std::memcpy(mergedVB.data()+p.offset,p.bytes.data(),p.bytes.size());
    }else {
      if(p.flags==D3DLOCK_DISCARD)mergedIB.fill(0x81);
      std::memcpy(mergedIB.data()+p.offset,p.bytes.data(),p.bytes.size());
    }
  }
  require(refVB==mergedVB && refIB==mergedIB,
          "C65 first-DISCARD-plus-patches byte mismatch");
  std::puts("C65_TINY_VB_IB_19_TO_2_CPU_BYTE_PARITY_PASS");
  // Guarantee merged bytes own their storage when PSCS/shared heap is reused.
  owned[0][0]^=0xff;
  require(compressed[0].bytes[0]==refVB[0],
          "C65 output retained mutable borrowed IPC pointer");
  std::puts("C65_OWNED_BYTES_SURVIVE_IPC_REUSE_PASS");
  auto bad=input;
  bad[1].flags=D3DLOCK_NOOVERWRITE;
  require(ldb_c65::coalesce(bad.data(),uint32_t(bad.size()),compressed)
          ==ldb_c65::Status::Ineligible && compressed.empty(),
          "C65 patch before first DISCARD accepted");
  bad=input;
  bad[2].flags=D3DLOCK_DISCARD;
  require(ldb_c65::coalesce(bad.data(),uint32_t(bad.size()),compressed)
          ==ldb_c65::Status::Ineligible,
          "C65 repeated DISCARD merged");
  bad=input;
  bad[2].offset=UINT32_MAX;
  require(ldb_c65::coalesce(bad.data(),uint32_t(bad.size()),compressed)
          ==ldb_c65::Status::Ineligible,
          "C65 overflow/out-of-range patch accepted");
  bad=input;
  bad[2].flags=0;
  require(ldb_c65::coalesce(bad.data(),uint32_t(bad.size()),compressed)
          ==ldb_c65::Status::Ineligible,
          "C65 bare Lock side effects incorrectly merged");
  bad=input;
  bad[2].kind=ldb_c62::IndexBuffer;
  require(ldb_c65::coalesce(bad.data(),uint32_t(bad.size()),compressed)
          ==ldb_c65::Status::Ineligible,
          "C65 same id changed type without barrier");
  std::puts("C65_DISCARD_EPOCH_AND_NOOVERWRITE_RANGE_FAIL_CLOSED_PASS");
  std::puts("C65_CPU_ONLY_DYNAMIC_UPLOAD_COALESCER_CONTRACT_PASS");
}
}
int main() {
  try {run();return 0;}
  catch(const std::exception& e){
    std::fprintf(stderr,"C65_CPU_MODEL_FAIL %s\n",e.what());return 1;
  }
}

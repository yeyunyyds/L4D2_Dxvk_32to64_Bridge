// SPDX-License-Identifier: MIT
// Authentic C63 Host-owned arena byte-lifetime and C68 two-phase mutation
// contract. Real x86/x64/Reset/DXVK parity is a separate CI stage.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include "c63_host_upload_queue.h"
#include "c68_host_owned_inplace.h"

namespace {
void require(bool value,const char* message) {
  if(!value)throw std::runtime_error(message);
}
constexpr uint32_t VB=ldb_c62::VertexBuffer, IB=ldb_c62::IndexBuffer;
IUnknown* owner(uint32_t id,uint32_t kind) {
  if(id==41 && kind==VB)return reinterpret_cast<IUnknown*>(uintptr_t(0x1041));
  if(id==42 && kind==IB)return reinterpret_cast<IUnknown*>(uintptr_t(0x1042));
  return nullptr;
}
void run() {
  ldb_c63::Pending pending;
  std::array<uint8_t,60> vb{},expectedVB{};
  std::array<uint8_t,6> ib{},expectedIB{};
  for(unsigned i=0;i<vb.size();++i)vb[i]=uint8_t(i+31);
  for(unsigned i=0;i<ib.size();++i)ib[i]=uint8_t(i+90);
  expectedVB=vb;expectedIB=ib;
  auto add=[&](uint32_t uid,uint32_t id,uint32_t kind,uint32_t offset,
               uint32_t flags,const void* src,uint32_t length) {
    require(pending.enqueue(uid,id,kind,offset,flags,src,length),
            "C68 C63 enqueue rejected");
  };
  add(1,41,VB,0,D3DLOCK_DISCARD,vb.data(),uint32_t(vb.size()));
  add(2,42,IB,0,D3DLOCK_DISCARD,ib.data(),uint32_t(ib.size()));
  for(unsigned i=0;i<17;++i) {
    const bool vertex=(i%3)!=0;
    const uint32_t offset=vertex ? (i*3)%59 : (i*2)%6;
    const uint8_t value=uint8_t(0xa0+i);
    add(i+3,vertex?41:42,vertex?VB:IB,offset,D3DLOCK_NOOVERWRITE,
        &value,1);
    if(vertex)expectedVB[offset]=value;
    else expectedIB[offset]=value;
  }
  require(pending.count()==19,"C68 requires 19 source records");
  // Prove original ephemeral upload payload may be destroyed/reused.
  vb.fill(0xee);ib.fill(0xdd);
  uint32_t executed=0;
  const auto result=pending.flushWithArena(owner,
    [&](const ldb_c62::Update* updates,uint32_t n,uint32_t* done,
        uint8_t* arena,size_t arenaBytes) {
      require(n==19,"C68 expected all original logical Uploads");
      std::array<ldb_c62::Update,ldb_c62::MaxUpdates> compact{};
      uint32_t reduced=0;
      require(ldb_c68::coalesceOwned(updates,n,arena,arenaBytes,compact,reduced)
              && reduced==2,"C68 19 to 2 owned arena merge failed");
      require(compact[0].data==arena,"C68 first output not source arena");
      std::array<uint8_t,60> actualVB{};
      std::array<uint8_t,6> actualIB{};
      for(unsigned j=0;j<reduced;++j) {
        const auto& u=compact[j];
        if(u.kind==VB) {
          require(u.length==actualVB.size(),"C68 VB region mismatched");
          std::memcpy(actualVB.data(),u.data,u.length);
        } else {
          require(u.length==actualIB.size(),"C68 IB region mismatched");
          std::memcpy(actualIB.data(),u.data,u.length);
        }
      }
      require(actualVB==expectedVB && actualIB==expectedIB,
              "C68 merged mutable arena not equivalent to 19 Unlocks");
      *done=n;executed=reduced;
      return ldb_c62::Status::Ok;
    });
  require(result==ldb_c63::FlushResult::Complete && pending.empty() &&
          executed==2,"C68 Host complete/acknowledge mismatch");
  std::puts("C68_C63_OWNED_ARENA_19_TO_2_BYTE_PARITY_PASS");

  // Full preflight is essential: failed candidates may take legacy C66
  // owned-copy fallback and MUST find the original bytes unchanged.
  ldb_c63::Pending rejected;
  std::array<uint8_t,4> base{1,2,3,4};
  uint8_t patch=77;
  require(rejected.enqueue(1,41,VB,0,D3DLOCK_DISCARD,base.data(),4),
          "C68 rejection seed");
  require(rejected.enqueue(2,41,VB,4,D3DLOCK_NOOVERWRITE,&patch,1),
          "C68 illegal interval queue seed");
  const auto negative=rejected.flushWithArena(owner,
    [&](const ldb_c62::Update* updates,uint32_t n,uint32_t* done,
        uint8_t* arena,size_t bytes) {
      const std::vector<uint8_t> before(arena,arena+bytes);
      std::array<ldb_c62::Update,ldb_c62::MaxUpdates> compact{};
      uint32_t out=123;
      require(!ldb_c68::coalesceOwned(updates,n,arena,bytes,compact,out)
              && out==0,"C68 incorrectly merged out-of-interval patch");
      require(std::memcmp(arena,before.data(),bytes)==0,
              "C68 rejection modified data before scalar/C66 fallback");
      // Refuse provenance spoofing of any member of this owned allocation.
      auto fake=std::array<ldb_c62::Update,2>{updates[0],updates[1]};
      fake[1].offset=0; // valid range, invalid *owned span provenance*
      fake[1].data=arena;
      require(!ldb_c68::coalesceOwned(fake.data(),n,arena,bytes,compact,out),
              "C68 accepted non-packed/aliased arena input");
      *done=n;return ldb_c62::Status::Ok;
    });
  require(negative==ldb_c63::FlushResult::Complete,
          "C68 negative case failed to preserve original queue route");
  std::puts("C68_PREVALIDATE_REJECT_UNTOUCHED_AND_PROVENANCE_PASS");

  // Submission failures may have executed some writes: never replay.
  ldb_c63::Pending partial;
  require(partial.enqueue(1,41,VB,0,D3DLOCK_DISCARD,base.data(),4),
          "C68 partial DISCARD seed");
  require(partial.enqueue(2,41,VB,0,D3DLOCK_NOOVERWRITE,&patch,1),
          "C68 partial patch seed");
  require(partial.flushWithArena(owner,
    [](const ldb_c62::Update* updates,uint32_t n,uint32_t* done,
       uint8_t* arena,size_t bytes) {
      std::array<ldb_c62::Update,ldb_c62::MaxUpdates> compact{};
      uint32_t reduced=0;
      require(ldb_c68::coalesceOwned(updates,n,arena,bytes,compact,reduced),
              "C68 partial seed preflight failed");
      *done=1;
      return ldb_c62::Status::PartialFailure;
    })==ldb_c63::FlushResult::Partial && !partial.empty(),
    "C68 partial DXVK result incorrectly resumed/replayed");
  std::puts("C68_PARTIAL_EXECUTION_FAIL_CLOSED_PASS");
}
}
int main() {
  try {run();return 0;}
  catch(const std::exception& e){
    std::fprintf(stderr,"C68_OWNED_ARENA_CPU_FAIL %s\n",e.what());
    return 1;
  }
}

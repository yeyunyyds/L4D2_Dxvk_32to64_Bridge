// SPDX-License-Identifier: MIT
// S2 C72: authentic C63-owned byte lifetime, lossless NOOVERWRITE span fusion,
// and fail-closed contract. Host->DXVK v5 integration remains separate.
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
#include "c72_adjacent_nooverwrite_fusion.h"

namespace {
constexpr uint32_t VB=ldb_c62::VertexBuffer,IB=ldb_c62::IndexBuffer;
void check(bool ok,const char* msg) {
  if(!ok) throw std::runtime_error(msg);
}
IUnknown* owner(uint32_t id) {
  return reinterpret_cast<IUnknown*>(uintptr_t(id==41 ? 0x1041 : 0x1042));
}
using Up=ldb_c62::Update;
using Output=std::array<Up,ldb_c62::MaxUpdates>;
using Memory=std::array<std::array<uint8_t,256>,2>;
Memory replay(const Up* updates,uint32_t count) {
  Memory memory{};
  for(auto& item:memory)item.fill(0x5a);
  for(uint32_t i=0;i<count;++i) {
    const auto& u=updates[i];
    check(u.id==41 || u.id==42,"C72 test unknown resource");
    check(u.offset<=256 && u.length<=256-u.offset,
          "C72 test resource range");
    auto& dest=memory[u.id==41?0:1];
    if(u.flags==D3DLOCK_DISCARD)dest.fill(0);
    std::memcpy(dest.data()+u.offset,u.data,u.length);
  }
  return memory;
}
void parity(const Up* a,uint32_t na,const Up* b,uint32_t nb) {
  check(replay(a,na)==replay(b,nb),"C72 byte replay parity mismatch");
}
void ownershipAndPositive() {
  ldb_c63::Pending pending;
  std::array<uint8_t,16> vb{};
  std::array<uint8_t,6> ib{};
  for(size_t i=0;i<vb.size();++i)vb[i]=uint8_t(10+i);
  for(size_t i=0;i<ib.size();++i)ib[i]=uint8_t(90+i);
  const auto add=[&](uint32_t uid,uint32_t id,uint32_t kind,
                     uint32_t offset,uint32_t flags,const uint8_t* data,
                     uint32_t n) {
    check(pending.enqueue(uid,id,kind,offset,flags,data,n),
          "C72 genuine C63 enqueue rejected");
  };
  for(uint32_t i=0;i<4;++i)
    add(i+1,41,VB,4*i,D3DLOCK_NOOVERWRITE,vb.data()+4*i,4);
  add(5,42,IB,2,D3DLOCK_DISCARD,ib.data(),2);
  add(6,42,IB,4,D3DLOCK_NOOVERWRITE,ib.data()+2,2);
  add(7,42,IB,6,D3DLOCK_NOOVERWRITE,ib.data()+4,2);
  vb.fill(0xee);ib.fill(0xdd); // Source IPC memory must no longer matter.
  const auto result=pending.flushWithArena(
    [](uint32_t id,uint32_t kind)->IUnknown* {
      if(id==41 && kind==VB)return owner(id);
      if(id==42 && kind==IB)return owner(id);
      return nullptr;
    },
    [&](const Up* incoming,uint32_t n,uint32_t* executed,
        uint8_t* arena,size_t bytes)->ldb_c62::Status {
      check(n==7,"C72 expected seven original records");
      const std::vector<uint8_t> before(arena,arena+bytes);
      Output output{};
      uint32_t reduced=0;
      check(ldb_c72::fuseAdjacent(incoming,n,arena,bytes,output,reduced)
              ==ldb_c72::Status::Fused && reduced==3,
            "C72 expected seven-to-three without allocation");
      check(output[0].length==16 && output[0].data==arena,
            "C72 VB fused view does not reuse first owned bytes");
      check(output[1].flags==D3DLOCK_DISCARD &&
            output[2].flags==D3DLOCK_NOOVERWRITE &&
            output[2].length==4,"C72 incorrectly changed DISCARD boundary");
      check(std::memcmp(arena,before.data(),bytes)==0,
            "C72 mutated original Host-owned bytes");
      parity(incoming,n,output.data(),reduced);
      *executed=n;return ldb_c62::Status::Ok;
    });
  check(result==ldb_c63::FlushResult::Complete && pending.empty(),
        "C72 original logical acknowledgments failed");
  std::puts("C72_HOST_OWNED_7_TO_3_NO_COPY_PARITY_PASS");
}
void adversarial() {
  std::array<uint8_t,8> arena{1,2,3,4,5,6,7,8};
  Up first{41,VB,0,4,D3DLOCK_NOOVERWRITE,owner(41),arena.data()};
  Up second{41,VB,4,4,D3DLOCK_NOOVERWRITE,owner(41),arena.data()+4};
  std::array<Up,2> updates{first,second};
  const auto original=arena;
  Output out{};
  uint32_t n=0;
  auto run=[&](ldb_c72::Status expected,uint32_t count) {
    const auto status=ldb_c72::fuseAdjacent(updates.data(),2,
                                           arena.data(),arena.size(),out,n);
    check(status==expected && n==count,"C72 adversarial preflight/status");
    check(arena==original,"C72 input memory changed during adversarial run");
  };
  run(ldb_c72::Status::Fused,1);
  updates[1].offset=6;run(ldb_c72::Status::Unchanged,2);
  updates[1].offset=2;run(ldb_c72::Status::Unchanged,2);
  updates[1].offset=4;
  updates[1].id=42;run(ldb_c72::Status::Unchanged,2);
  updates[1]=second;updates[1].hostLocal=owner(42);
  run(ldb_c72::Status::Unchanged,2);
  updates[1]=second;updates[1].kind=IB;
  run(ldb_c72::Status::Unchanged,2);
  updates[1]=second;updates[1].flags=D3DLOCK_DISCARD;
  run(ldb_c72::Status::Unchanged,2);
  updates[1]=second;updates[1].flags=0;
  run(ldb_c72::Status::Unchanged,2);
  updates[1]=second;updates[1].data=arena.data();
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;updates[1].flags=D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE;
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;updates[1].offset=UINT32_MAX;
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;updates[1].length=0;
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;updates[1].hostLocal=nullptr;
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;updates[1].kind=999;
  run(ldb_c72::Status::Invalid,0);
  updates[1]=second;
  check(ldb_c72::fuseAdjacent(updates.data(),2,arena.data(),7,out,n)
         ==ldb_c72::Status::Invalid && n==0,
        "C72 accepted incomplete packed arena");
  check(ldb_c72::fuseAdjacent(updates.data(),129,arena.data(),8,out,n)
         ==ldb_c72::Status::Invalid && n==0,
        "C72 accepted excessive update count");
  check(ldb_c72::fuseAdjacent(nullptr,2,arena.data(),8,out,n)
         ==ldb_c72::Status::Invalid && n==0,
        "C72 accepted null update pointer");
  check(arena==original,"C72 negative cases mutated arena");
  std::vector<uint8_t> large(80000,0x73);
  updates={Up{41,VB,0,40000,D3DLOCK_NOOVERWRITE,owner(41),large.data()},
           Up{41,VB,40000,40000,D3DLOCK_NOOVERWRITE,owner(41),
              large.data()+40000}};
  check(ldb_c72::fuseAdjacent(updates.data(),2,large.data(),large.size(),out,n)
        ==ldb_c72::Status::Unchanged && n==2,
        "C72 merged past the single v5 update limit");
  std::puts("C72_STRICT_PROVENANCE_BOUNDARY_AND_FLAGS_PASS");
}
uint32_t next(uint32_t& state) {
  state^=state<<13;state^=state>>17;state^=state<<5;return state;
}
void randomizedParity() {
  uint32_t seed=0x720af123u;
  size_t fusedCases=0;
  for(unsigned trial=0;trial<4000;++trial) {
    const uint32_t count=1+next(seed)%64;
    std::vector<Up> records(count);
    std::vector<uint8_t> arena;
    arena.reserve(count*8);
    for(uint32_t i=0;i<count;++i) {
      auto& u=records[i];
      const auto choose=next(seed);
      u.id=(choose&1)?41:42;
      u.kind=u.id==41?VB:IB;
      u.hostLocal=owner(u.id);
      u.length=1+next(seed)%8;
      u.flags=(next(seed)%10<7)?D3DLOCK_NOOVERWRITE:
              ((next(seed)&1)?D3DLOCK_DISCARD:0);
      u.offset=next(seed)%(257-u.length);
      if(i && next(seed)%4==0 &&
         records[i-1].id==u.id &&
         records[i-1].flags==D3DLOCK_NOOVERWRITE &&
         records[i-1].offset+records[i-1].length+u.length<=256) {
        u.flags=D3DLOCK_NOOVERWRITE;
        u.offset=records[i-1].offset+records[i-1].length;
      }
      for(uint32_t j=0;j<u.length;++j)
        arena.push_back(uint8_t(next(seed)));
    }
    size_t cursor=0;
    for(auto& r:records) {
      r.data=arena.data()+cursor;
      cursor+=r.length;
    }
    const auto before=arena;
    Output output{};
    uint32_t reduced=0;
    const auto status=ldb_c72::fuseAdjacent(records.data(),count,
       arena.data(),arena.size(),output,reduced);
    check(status!=ldb_c72::Status::Invalid,"C72 valid random batch rejected");
    check(reduced<=count && reduced!=0,"C72 invalid random output count");
    check((status==ldb_c72::Status::Fused)==(reduced<count),
          "C72 result classification incorrect");
    check(arena==before,"C72 randomized source mutation");
    parity(records.data(),count,output.data(),reduced);
    if(status==ldb_c72::Status::Fused)++fusedCases;
  }
  check(fusedCases>100,"C72 randomized suite insufficient fusion coverage");
  std::printf("C72_RANDOM_4000_BATCH_REPLAY_PARITY_PASS fused=%zu\n",
              fusedCases);
}
void partialFailure() {
  ldb_c63::Pending pending;
  std::array<uint8_t,8> data{1,2,3,4,5,6,7,8};
  check(pending.enqueue(1,41,VB,0,D3DLOCK_NOOVERWRITE,data.data(),4),
        "C72 partial enqueue one");
  check(pending.enqueue(2,41,VB,4,D3DLOCK_NOOVERWRITE,data.data()+4,4),
        "C72 partial enqueue two");
  const auto result=pending.flushWithArena(
    [](uint32_t id,uint32_t)->IUnknown* {return owner(id);},
    [](const Up* source,uint32_t count,uint32_t* executed,
       uint8_t* arena,size_t len)->ldb_c62::Status {
      Output output{};uint32_t reduced=0;
      check(ldb_c72::fuseAdjacent(source,count,arena,len,output,reduced)
            ==ldb_c72::Status::Fused && reduced==1,
            "C72 partial preflight");
      *executed=1;return ldb_c62::Status::PartialFailure;
    });
  check(result==ldb_c63::FlushResult::Partial &&
        pending.count()==2,"C72 partial failure incorrectly replayed or cleared");
  std::puts("C72_PARTIAL_EXECUTION_FAIL_CLOSED_PASS");
}
}
int main() {
  try {
    ownershipAndPositive();
    adversarial();
    randomizedParity();
    partialFailure();
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"C72_CPU_CONTRACT_FAIL %s\n",e.what());
    return 1;
  }
}

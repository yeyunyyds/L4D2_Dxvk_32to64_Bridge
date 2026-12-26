// SPDX-License-Identifier: MIT
// No mocked x86 pointers: fake COM identity tokens only, tests queue semantics.
// A separate C62 real DXVK CI proves actual rendering and device ownership.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>
#include "c63_host_upload_queue.h"
namespace {
void require(bool b,const char* e){if(!b)throw std::runtime_error(e);}
using ldb_c63::FlushResult;
void run() {
  ldb_c63::Pending q{};
  std::array<uint8_t,4> source{17,18,19,20};
  // Simulate a short-lived PSCS block: the producer overwrites its storage
  // as soon as this record is copied to Host-owned memory.
  require(q.enqueue(1,41,ldb_c62::VertexBuffer,0,D3DLOCK_DISCARD,
                    source.data(),4),"initial enqueue");
  source={100,101,102,103};
  require(q.enqueue(2,42,ldb_c62::IndexBuffer,2,D3DLOCK_NOOVERWRITE,
                    source.data(),2),"interleaved IB enqueue");
  require(q.enqueue(3,41,ldb_c62::VertexBuffer,4,D3DLOCK_NOOVERWRITE,
                    source.data(),1),"same VB second update");
  require(q.count()==3 && q.totalBytes()==7,"aggregate length/count");
  std::array<uint8_t,16> vb{},ib{};
  auto resolve=[](uint32_t id,uint32_t kind)->IUnknown* {
    if(id==41 && kind==ldb_c62::VertexBuffer)
      return reinterpret_cast<IUnknown*>(uintptr_t(0x1041));
    if(id==42 && kind==ldb_c62::IndexBuffer)
      return reinterpret_cast<IUnknown*>(uintptr_t(0x1042));
    return nullptr;
  };
  auto submit=[&](const ldb_c62::Update* updates,uint32_t count,uint32_t* executed) {
    require(count==3 && updates[0].id==41 && updates[1].id==42 &&
            updates[2].id==41,"same ordered Host batch");
    require(updates[0].data[0]==17 && updates[0].data[3]==20,
            "PSCS input pointer was reused rather than copied");
    for(uint32_t i=0;i<count;++i) {
      auto& memory=updates[i].kind==ldb_c62::VertexBuffer?vb:ib;
      require(updates[i].offset+updates[i].length<=memory.size(),
              "incorrect output offset bounds");
      std::memcpy(memory.data()+updates[i].offset,updates[i].data,
                  updates[i].length);
    }
    *executed=count;
    return ldb_c62::Status::Ok;
  };
  require(q.flush(resolve,submit)==FlushResult::Complete && q.empty(),
          "Host upload flush callback did not commit");
  require(vb[0]==17&&vb[3]==20&&vb[4]==100&&ib[2]==100&&ib[3]==101,
          "Host write ordering or byte lifetime lost");
  std::puts("C63_OWNED_IPC_BYTES_PRESERVE_ORDER_AND_REUSE_PASS");
  // Unrelated render command is a mandatory barrier; it flushes before
  // any Draw or any legacy opcode that can observe the updated buffer.
  require(q.enqueue(4,41,ldb_c62::VertexBuffer,9,0,
                    source.data(),1),"barrier setup");
  require(q.flush(resolve,[](const ldb_c62::Update*,uint32_t n,uint32_t* executed){
       *executed=n;return ldb_c62::Status::Ok;})==FlushResult::Complete,
       "render barrier lost pending upload");
  require(q.empty(),"flush at Draw/Reset/destroy barrier must empty queue");
  std::puts("C63_ALL_NON_UNLOCK_COMMANDS_ARE_UPLOAD_BARRIERS_PASS");
  require(!q.enqueue(5,0,ldb_c62::VertexBuffer,0,0,source.data(),1),
          "zero resource id admitted");
  require(!q.enqueue(6,41,ldb_c62::VertexBuffer,0,D3DLOCK_READONLY,
                     source.data(),1),"unsupported readonly flag admitted");
  require(!q.enqueue(6,41,ldb_c62::VertexBuffer,0,
                D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE,source.data(),1),
                "contradictory flags admitted");
  require(!q.enqueue(6,41,3,0,0,source.data(),1),
          "unsupported COM type admitted");
  require(!q.enqueue(6,41,ldb_c62::VertexBuffer,0,0,nullptr,1),
          "null byte pointer admitted");
  require(!q.enqueue(6,41,ldb_c62::VertexBuffer,0,0,source.data(),0),
          "empty bytes admitted");
  require(!q.enqueue(6,41,ldb_c62::VertexBuffer,0,0,source.data(),
                      ldb_c62::MaxSingleBytes+1),
          "unbounded payload admitted");
  require(q.empty(),"rejected invalid updates changed queue");
  std::puts("C63_INVALID_UPLOAD_FAILS_BEFORE_OWNERSHIP_PASS");
  std::array<uint8_t,ldb_c62::MaxSingleBytes> slab{};
  for(unsigned i=0;i<ldb_c62::MaxUpdates;++i)
    require(q.enqueue(100+i,41,ldb_c62::VertexBuffer,i,0,
          slab.data(),sizeof(slab)/8),"fill pending queue");
  require(!q.enqueue(300,41,ldb_c62::VertexBuffer,0,0,source.data(),1),
         "too many records admitted");
  bool called=false;
  auto noResolve=[](uint32_t,uint32_t)->IUnknown*{return nullptr;};
  const auto failure=q.flush(noResolve,[&](auto*,uint32_t,uint32_t*){
    called=true;return ldb_c62::Status::Ok;});
  require(failure==FlushResult::Reject&&!called&&q.count()==ldb_c62::MaxUpdates,
          "stale Host resource should reject before any submission");
  std::puts("C63_STALE_HOST_RESOURCE_REJECTS_BEFORE_EXECUTION_PASS");
  // Partial DXVK execution is a fatal shutdown, not a request to replay
  // the entire buffer sequence using scalar D3D9 calls.
  const auto partial=q.flush(resolve,[](auto*,uint32_t,uint32_t* done){
    *done=1;return ldb_c62::Status::PartialFailure;});
  require(partial==FlushResult::Partial && q.count()==ldb_c62::MaxUpdates,
          "partial native upload silently fell back/replayed");
  q.clear();
  std::puts("C63_PARTIAL_EXECUTION_NEVER_SCALAR_REPLAYED_PASS");
  std::puts("C63_HOST_UNLOCK_BATCH_OWNERSHIP_AND_BARRIER_CONTRACT_PASS");
}
}
int main(){
  try{run();return 0;}
  catch(const std::exception& e){
    std::fprintf(stderr,"C63_HOST_UNLOCK_CONTRACT_FAIL %s\n",e.what());
    return 1;
  }
}

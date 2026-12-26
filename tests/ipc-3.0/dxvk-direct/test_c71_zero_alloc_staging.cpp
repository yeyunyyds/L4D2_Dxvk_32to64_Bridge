// SPDX-License-Identifier: MIT
// C71/S3: bounded Host staging descriptor publication must not allocate.
// Synthetic identity tokens only; real DXVK/gaming validation is separate.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <stdexcept>
#include "c63_host_upload_queue.h"

namespace {
std::atomic<bool> denyAlloc{false};
std::atomic<uint64_t> allocCount{0};
void need(bool ok,const char* message) {
  if(!ok) throw std::runtime_error(message);
}
IUnknown* resolve(uint32_t id,uint32_t kind) {
  return id==41 && kind==ldb_c62::VertexBuffer
    ? reinterpret_cast<IUnknown*>(uintptr_t(0x1041)) : nullptr;
}
void run() {
  using namespace ldb_c63;
  constexpr uint32_t N=ldb_c62::MaxUpdates;
  Pending q;
  std::array<uint8_t,N> source{};
  for(uint32_t i=0;i<N;++i) {
    source[i]=uint8_t(i);
    need(q.enqueue(i+1,41,ldb_c62::VertexBuffer,i,
                   i ? D3DLOCK_NOOVERWRITE:D3DLOCK_DISCARD,
                   &source[i],1),"MaxUpdates enqueue failed");
  }
  // PSCS producer's original byte storage can be clobbered now.
  source.fill(0xee);
  bool good=true;
  uint32_t consumed=0;
  const uint64_t before=allocCount.load();
  denyAlloc.store(true);
  auto status=q.flushWithArena(resolve,
    [&](const ldb_c62::Update* u,uint32_t count,uint32_t* executed,
        uint8_t* arena,size_t arenaBytes) {
      good &= (count==N && arenaBytes==N && u[0].data==arena);
      for(uint32_t i=0;i<count;++i) {
        good &= u[i].data==arena+i && u[i].length==1 &&
                u[i].offset==i && u[i].data[0]==uint8_t(i);
      }
      consumed=count;
      *executed=count;
      return ldb_c62::Status::Ok;
    });
  denyAlloc.store(false);
  need(status==FlushResult::Complete && q.empty() &&
       good && consumed==N && allocCount.load()==before,
       "C71 flush allocated, changed data, or lost a record");
  std::puts("C71_MAX128_HOST_STAGING_NO_HEAP_ALLOCATION_PASS");

  // Resolve all identities before submit; rejecting a stale resource must
  // neither call the receiver nor clear the owned queue.
  uint8_t x=5,y=7;
  need(q.enqueue(200,41,ldb_c62::VertexBuffer,0,0,&x,1),"rejection seed A");
  need(q.enqueue(201,42,ldb_c62::VertexBuffer,1,0,&y,1),"rejection seed B");
  bool called=false;
  const auto fail=q.flushWithArena(resolve,
    [&](const auto*,uint32_t,uint32_t*,uint8_t*,size_t) {
      called=true;return ldb_c62::Status::Ok;
    });
  need(fail==FlushResult::Reject && !called && q.count()==2,
       "C71 stale resource bypassed preflight");
  const auto resume=q.flushWithArena(
    [](uint32_t id,uint32_t)->IUnknown* {
      return reinterpret_cast<IUnknown*>(uintptr_t(id+0x1000));
    },
    [](const auto* u,uint32_t n,uint32_t* executed,
       uint8_t*,size_t) {
      if(n!=2 || u[0].data[0]!=5 || u[1].data[0]!=7)
        return ldb_c62::Status::Unsupported;
      *executed=n;return ldb_c62::Status::Ok;
    });
  need(resume==FlushResult::Complete && q.empty(),
       "C71 preflight rejection altered owned bytes");
  std::puts("C71_PRE-SUBMIT_REJECT_RETRY_BYTE_PARITY_PASS");

  need(q.enqueue(202,41,ldb_c62::VertexBuffer,0,0,&x,1),
       "partial seed");
  auto partial=q.flushWithArena(resolve,
    [](const auto*,uint32_t,uint32_t* executed,uint8_t*,size_t) {
      *executed=1;return ldb_c62::Status::PartialFailure;
    });
  need(partial==FlushResult::Partial && !q.empty(),
       "C71 partial execution incorrectly replayed/cleared");
  std::puts("C71_PARTIAL_EXECUTION_FAIL_CLOSED_PASS");
}
} // namespace

void* operator new(std::size_t size) {
  if(denyAlloc.load()) throw std::bad_alloc();
  auto* ptr=std::malloc(size ? size : 1);
  if(!ptr) throw std::bad_alloc();
  allocCount.fetch_add(1);
  return ptr;
}
void* operator new[](std::size_t size) {return ::operator new(size);}
void operator delete(void* ptr) noexcept {std::free(ptr);}
void operator delete[](void* ptr) noexcept {std::free(ptr);}
void operator delete(void* ptr,std::size_t) noexcept {std::free(ptr);}
void operator delete[](void* ptr,std::size_t) noexcept {std::free(ptr);}

int main() {
  try {run();return 0;}
  catch(const std::exception& e) {
    denyAlloc.store(false);
    std::fprintf(stderr,"C71_STAGING_FAIL: %s\n",e.what());
    return 1;
  }
}

// SPDX-License-Identifier: MIT
// C73: no-copy single-upload lifetime and exactly-once outcome contract.
// Real paired x86 Client + x64 Host + DXVK pixel parity is a separate gate.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include "c73_borrowed_single_upload.h"
namespace {
using ldb_c73::Outcome;
using ldb_c62::Status;
void need(bool b,const char* why) {if(!b)throw std::runtime_error(why);}
void run() {
  std::array<uint8_t,8> incoming{1,3,5,7,9,11,13,15};
  auto u=ldb_c62::Update{41,ldb_c62::VertexBuffer,0,
                         uint32_t(incoming.size()),D3DLOCK_DISCARD,
                         reinterpret_cast<IUnknown*>(uintptr_t(0x1041)),
                         incoming.data()};
  uint32_t attempts=0;
  auto apply=[&](const ldb_c62::Update* raw,ldb_c62::Result* output,
                 uint32_t* executed)->Status {
    ++attempts;
    need(raw==&u && raw->data==incoming.data() &&
         raw->data[0]==1 && raw->data[7]==15,
         "borrowed pointer was repacked/copied or expired");
    *output={raw->id,0};
    *executed=1;
    return Status::Ok;
  };
  need(ldb_c73::tryBorrowed(false,true,true,true,u,apply)==Outcome::Bypass,
       "opt-in gate lost");
  need(ldb_c73::tryBorrowed(true,false,true,true,u,apply)==Outcome::Bypass,
       "multi-record batch illegally borrowed");
  need(ldb_c73::tryBorrowed(true,true,false,true,u,apply)==Outcome::Bypass,
       "pending queue illegally overtaken");
  need(ldb_c73::tryBorrowed(true,true,true,false,u,apply)==Outcome::Bypass,
       "un-pinned IPC memory borrowed");
  need(attempts==0,"ineligible case submitted to DXVK");
  need(ldb_c73::tryBorrowed(true,true,true,true,u,apply)==Outcome::Complete &&
       attempts==1,"scoped synchronous one-record upload failed");
  // No callback retains the byte pointer. Host may now release IPC credit.
  incoming.fill(0xee);
  need(incoming[0]==0xee,"producer memory not reusable after completion");
  std::puts("C73_SINGLE_BORROWED_INPUT_POINTER_SYNC_BEFORE_RELEASE_PASS");

  // Only a preflight Unsupported with executed=0 may fallback before
  // consumption. A partially executed or contradictory backend response is
  // fatal to avoid duplicate GPU writes.
  auto unsupported=[](const auto*,ldb_c62::Result*,uint32_t* executed){
    *executed=0;return Status::Unsupported;
  };
  need(ldb_c73::tryBorrowed(true,true,true,true,u,unsupported)==Outcome::Bypass,
       "zero-executed preflight fallback forbidden");
  auto partial=[](const auto*,ldb_c62::Result*,uint32_t* executed){
    *executed=1;return Status::PartialFailure;
  };
  need(ldb_c73::tryBorrowed(true,true,true,true,u,partial)==Outcome::Fatal,
       "partially executed upload retried");
  auto badReceipt=[](const auto*,ldb_c62::Result* output,uint32_t* executed){
    *output={999,0};*executed=1;return Status::Ok;
  };
  need(ldb_c73::tryBorrowed(true,true,true,true,u,badReceipt)==Outcome::Fatal,
       "incorrect Host ID receipt accepted");
  auto badHr=[](const auto* raw,ldb_c62::Result* output,uint32_t* executed){
    *output={raw->id,static_cast<int32_t>(0x8876086Cu)};
    *executed=1;return Status::Ok;
  };
  need(ldb_c73::tryBorrowed(true,true,true,true,u,badHr)==Outcome::Fatal,
       "failed COM HRESULT accepted");
  std::puts("C73_UNSUPPORTED_ZERO_EXEC_FALLBACK_AND_PARTIAL_FATAL_PASS");

  auto invalid=u;invalid.flags=D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE;
  need(ldb_c73::tryBorrowed(true,true,true,true,invalid,apply)==Outcome::Bypass,
       "invalid contradictory flags forwarded");
  invalid=u;invalid.data=nullptr;
  need(ldb_c73::tryBorrowed(true,true,true,true,invalid,apply)==Outcome::Bypass,
       "null data borrowed");
  std::puts("C73_BORROWED_ELIGIBILITY_PREVALIDATION_PASS");
}
}
int main() {
  try {run();return 0;}
  catch(const std::exception& e) {
    std::fprintf(stderr,"C73_BORROWED_SAFETY_FAIL: %s\n",e.what());
    return 1;
  }
}

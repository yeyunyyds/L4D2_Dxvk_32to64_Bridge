// SPDX-License-Identifier: MIT
#pragma once
#include "log/log.h"
#include "noabort_trace.h"
#include <cstdint>
#include <thread>
#include <mutex>

// NoAbort A deliberately leaves the original writer's TLS stale on foreign revoke.
// Diagnostic experiment only. The ordinary FIFO mutex serializes revocations.
class LdbLease120 {
  std::thread::id primary{};
  unsigned owner=0, nextUid=0, records=0, bytes=0;
  uint64_t block=0;
  void reportForeign() noexcept {
    const unsigned n=++noabort::total;
    auto& r=noabort::recent[(n-1)%8];
    r.sequence=0;
    r.owner=owner;
    r.caller=GetCurrentThreadId();
    r.tick=GetTickCount();
    r.uid=nextUid;
    r.blockLow=unsigned(block);
    r.blockHigh=unsigned(block>>32);
    r.records=records;
    r.bytes=bytes;
    void* frames[10]{};
    CaptureStackBackTrace(1,10,frames,nullptr);
    for(int i=0;i<10;++i) r.stack[i]=unsigned(reinterpret_cast<uintptr_t>(frames[i]));
    r.sequence=n;
    if(n>8 && (n&(n-1))) return;
    char line[512]{};
    std::snprintf(line,sizeof(line),
      "M125_NOABORT_FOREIGN_REVOKE variant=%s n=%u owner=%u caller=%u grant_uid=%u grant_block=%llu grant_records=%u grant_bytes=%u stack=%p,%p,%p,%p,%p,%p,%p,%p,%p,%p",
      noabort::variant,n,owner,r.caller.load(),nextUid,static_cast<unsigned long long>(block),records,bytes,
      frames[0],frames[1],frames[2],frames[3],frames[4],frames[5],frames[6],frames[7],frames[8],frames[9]);
    try { bridge_util::Logger::warn(line); } catch(...) {}
  }
  bool armed=false; // guarded by normal
public:
  void snapshot(unsigned uid,uint64_t sequence,unsigned count,unsigned size) noexcept {
    if(!armed)return;
    nextUid=uid;
    block=sequence;
    records=count;
    bytes=size;
  }
#ifdef LDB_NOABORT_C
  std::atomic<bool> active{false},normalHeld{false},valid{false};
  void leaveNormal() noexcept { normalHeld=false; }
  struct Probe {
    LdbLease120& lease;
    explicit Probe(LdbLease120& writer) noexcept : lease(writer) {
      lease.active=true;
      if(!lease.valid && ++noabort::stale==1)
        bridge_util::Logger::warn("M125_C_STALE_ATTEMPT");
      if(lease.normalHeld && ++noabort::overlaps==1)
        bridge_util::Logger::warn("M125_C_OVERLAP");
    }
    ~Probe(){lease.active=false;}
  };
#endif
  bool lockedReady=false; // only accessed under the ordinary FIFO mutex
  template<bool Raw> void grant(bool indexed) noexcept {
    if constexpr(Raw)arm(indexed);
    else lockedReady=true;
  }
  inline static thread_local LdbLease120* span125=nullptr;
  void arm(bool indexed) noexcept {
    const auto me=std::this_thread::get_id();
    if(indexed && primary==std::thread::id{})primary=me;
    if(me!=primary)return;
    if(!owner)owner=GetCurrentThreadId();
#ifdef LDB_NOABORT_C
    valid=true;
#endif
    armed=true;
    span125=this;
  }
  void revoke() noexcept {
#ifdef LDB_NOABORT_C
    normalHeld=true;
    valid=false;
    if(active && ++noabort::overlaps==1)
      bridge_util::Logger::warn("M125_C_OVERLAP");
#endif
    if(!armed){lockedReady=false;return;}
    if(span125!=this)reportForeign();
    span125=nullptr;
    armed=false;
  }
};

// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_submit.h"
#include <atomic>
#include <mutex>

namespace dxvk::hev2submit {
struct Ticket {
  uint64_t token=0;
  uint32_t subscribers=0;
};
struct Stream {
  static constexpr unsigned capacity=192;
  void* device;
  uint64_t owner,epoch,start,missed;
  unsigned head,count,reserved;
  LdbSubmitEvent events[capacity];
  void push(const LdbSubmitEvent& e) {
    events[(head+count)%capacity]=e;
    ++count;
  }
};
inline Stream streams[32]{};
inline std::atomic<unsigned> active{0};
inline uint64_t serial=0;
inline std::mutex gate;
inline uint32_t watch(uint64_t owner,void* device,uint64_t epoch) {
  if (!owner || !device || !epoch) return 0;
  std::lock_guard<std::mutex> guard(gate);
  for (auto& s:streams) if (s.owner==owner && s.device==device) return 0;
  for (auto& s:streams) if (!s.owner) {
    s.owner=owner; s.device=device; s.epoch=epoch; s.start=serial;
    s.head=s.count=s.reserved=0; s.missed=0;
    active.fetch_add(1,std::memory_order_release);
    return 1;
  }
  return 0;
}
inline uint32_t stop(uint64_t owner,void* device) {
  if (!owner || !device) return 0;
  std::lock_guard<std::mutex> guard(gate);
  for (auto& s:streams) if (s.owner==owner && s.device==device) {
    s.owner=0; s.device=nullptr;
    active.fetch_sub(1,std::memory_order_release);
    return 1;
  }
  return 0;
}
inline uint32_t readEvents(uint64_t owner,void* device,LdbSubmitEvent* out,
                           uint32_t capacity,uint32_t* count,uint64_t* missed) {
  if (!count || !missed) return 0;
  *count=0; *missed=0;
  if (!owner || !device || !out || !capacity) return 0;
  std::lock_guard<std::mutex> guard(gate);
  for (auto& s:streams) if (s.owner==owner && s.device==device) {
    *missed=s.missed;
    while (s.count && *count<capacity) {
      out[(*count)++]=s.events[s.head];
      s.head=(s.head+1)%Stream::capacity;
      --s.count;
    }
    return 1;
  }
  return 0;
}
// Reserve the complete sequence up front. A slow reader loses whole attempts.
inline Ticket begin(void* device,uint64_t hint) {
  Ticket t{};
  std::lock_guard<std::mutex> guard(gate);
  if (serial==UINT64_MAX) return t;
  t.token=++serial;
  for (unsigned i=0;i<32;++i) {
    auto& s=streams[i];
    if (s.device!=device || !s.owner) continue;
    if (s.count+s.reserved+3>Stream::capacity) { ++s.missed; continue; }
    t.subscribers|=1u<<i;
    s.reserved+=2;
    s.push({t.token,s.epoch,hint,0,0,LDB_Q_BEGIN,0});
  }
  return t;
}
inline void report(Ticket t,uint32_t phase,int32_t result,uint64_t hint,
                   uint64_t graphics,uint64_t transfer) {
  if (!t.subscribers) return;
  std::lock_guard<std::mutex> guard(gate);
  for (unsigned i=0;i<32;++i) if (t.subscribers&(1u<<i)) {
    auto& s=streams[i];
    if (!s.owner || t.token<=s.start) continue;
    s.reserved-=phase==LDB_Q_RESULT && result!=0 ? 2u : 1u;
    s.push({t.token,s.epoch,hint,graphics,transfer,phase,result});
  }
}
}

// SPDX-License-Identifier: MIT
// S3 plan 2.0: independent opt-in true-DXVK v5 DISCARD allocation/fence
// observer, not a new synchronization policy or a modified v5 ABI.
// Keep original ThrottleAllocation/ExecuteFlush/waitForFence semantics.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <atomic>
#include <cstdint>

namespace ldb_s3_throttle {
struct Snapshot {
  uint32_t size=sizeof(Snapshot),version=1;
  uint64_t frequency=0,v5_ingress=0;
  uint64_t discard_calls=0,discard_buffer_bytes=0;
  uint64_t throttle_calls=0,soft_flush_requests=0,hard_execute_flush_calls=0;
  uint64_t fence_wait_calls=0,hard_execute_flush_qpc=0,fence_wait_qpc=0;
  uint64_t peak_allocated_including_discard_bytes=0;
};
inline bool enabled() noexcept {
  static const bool on=[] {
    char v[4]{};
    return GetEnvironmentVariableA("LDB_S3_DXVK_DISCARD_THROTTLE",v,sizeof(v))
      ==1 && v[0]=='1';
  }();
  return on;
}
inline thread_local uint32_t v5depth=0;
inline bool inV5() noexcept {return v5depth>0;}
inline uint64_t now() noexcept {
  LARGE_INTEGER x{};
  return QueryPerformanceCounter(&x)?uint64_t(x.QuadPart):0;
}
struct Counters {
  std::atomic<uint64_t> v5_ingress{0};
  std::atomic<uint64_t> discard_calls{0},discard_buffer_bytes{0};
  std::atomic<uint64_t> throttle_calls{0},soft_flush_requests{0};
  std::atomic<uint64_t> hard_execute_flush_calls{0},fence_wait_calls{0};
  std::atomic<uint64_t> hard_execute_flush_qpc{0},fence_wait_qpc{0};
  std::atomic<uint64_t> peak_allocated_including_discard_bytes{0};
};
inline Counters& counters() noexcept {
  static Counters result;
  return result;
}
inline void add(std::atomic<uint64_t>& target,uint64_t delta=1) noexcept {
  target.fetch_add(delta,std::memory_order_relaxed);
}
inline void updateMax(std::atomic<uint64_t>& target,uint64_t value) noexcept {
  auto prior=target.load(std::memory_order_relaxed);
  while(prior<value && !target.compare_exchange_weak(
      prior,value,std::memory_order_relaxed,std::memory_order_relaxed)) {}
}
class V5Scope {
  bool active_=false;
public:
  V5Scope() noexcept : active_(enabled()) {
    if(active_) { ++v5depth; add(counters().v5_ingress); }
  }
  ~V5Scope() noexcept {if(active_)--v5depth;}
  V5Scope(const V5Scope&)=delete;
  V5Scope& operator=(const V5Scope&)=delete;
};
inline Snapshot snapshot() noexcept {
  Snapshot out{};
  LARGE_INTEGER freq{};
  if(QueryPerformanceFrequency(&freq))out.frequency=uint64_t(freq.QuadPart);
  const auto& v=counters();
  out.v5_ingress=v.v5_ingress.load(std::memory_order_relaxed);
  out.discard_calls=v.discard_calls.load(std::memory_order_relaxed);
  out.discard_buffer_bytes=v.discard_buffer_bytes.load(std::memory_order_relaxed);
  out.throttle_calls=v.throttle_calls.load(std::memory_order_relaxed);
  out.soft_flush_requests=v.soft_flush_requests.load(std::memory_order_relaxed);
  out.hard_execute_flush_calls=v.hard_execute_flush_calls.load(std::memory_order_relaxed);
  out.fence_wait_calls=v.fence_wait_calls.load(std::memory_order_relaxed);
  out.hard_execute_flush_qpc=v.hard_execute_flush_qpc.load(std::memory_order_relaxed);
  out.fence_wait_qpc=v.fence_wait_qpc.load(std::memory_order_relaxed);
  out.peak_allocated_including_discard_bytes=
      v.peak_allocated_including_discard_bytes.load(std::memory_order_relaxed);
  return out;
}
} // namespace ldb_s3_throttle

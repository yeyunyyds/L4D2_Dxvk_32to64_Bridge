// SPDX-License-Identifier: MIT
// S3 Remote-DXVK plan 2.0: standalone official DXVK v2.6.1 original-path
// read-only D3D9 staging/wait and DISCARD map observer, x64 diagnostic only.
// No new memory policy, Vulkan API call, custom C62/v5, x86 IPC or game hook.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <atomic>
#include <cstdint>

namespace ldb_s3_261 {
inline constexpr uint32_t Schema=1u;
enum Origin: uint32_t { Other=0u, Texture=1u, Buffer=2u, OriginCount=3u };
struct Snapshot {
  uint32_t size=sizeof(Snapshot),version=Schema;
  uint64_t frequency=0;
  uint64_t original_discard_map_calls=0,original_discard_desc_bytes=0;
  uint64_t original_staging_alloc_requests=0,original_staging_requested_bytes=0;
  uint64_t wait_staging_checks=0;
  uint64_t checks_by_origin[OriginCount]{};
  uint64_t soft_flush_requests=0,explicit_flush_requests=0;
  uint64_t original_fence_wait_calls=0,original_fence_wait_qpc=0;
  uint64_t fence_calls_by_origin[OriginCount]{};
  uint64_t fence_qpc_by_origin[OriginCount]{};
  uint64_t max_reported_staging_allocated_bytes=0;
  uint64_t max_observed_discard_desc_bytes=0;
};
struct Counters {
  std::atomic<uint64_t> original_discard_map_calls{0},original_discard_desc_bytes{0};
  std::atomic<uint64_t> original_staging_alloc_requests{0},original_staging_requested_bytes{0};
  std::atomic<uint64_t> wait_staging_checks{0};
  std::atomic<uint64_t> checks_by_origin[OriginCount]{};
  std::atomic<uint64_t> soft_flush_requests{0},explicit_flush_requests{0};
  std::atomic<uint64_t> original_fence_wait_calls{0},original_fence_wait_qpc{0};
  std::atomic<uint64_t> fence_calls_by_origin[OriginCount]{};
  std::atomic<uint64_t> fence_qpc_by_origin[OriginCount]{};
  std::atomic<uint64_t> max_reported_staging_allocated_bytes{0};
  std::atomic<uint64_t> max_observed_discard_desc_bytes{0};
};
inline Counters& counters() noexcept {
  static Counters x;return x;
}
inline bool enabled() noexcept {
  static const bool e=[] {
    char buf[4]{};
    return GetEnvironmentVariableA("LDB_S3_DXVK261_OBSERVER",buf,sizeof(buf))
      ==1 && buf[0]=='1';
  }();
  return e;
}
inline uint64_t now() noexcept {
  LARGE_INTEGER x{};
  return QueryPerformanceCounter(&x)?uint64_t(x.QuadPart):0;
}
inline void add(std::atomic<uint64_t>& dst,uint64_t n=1) noexcept {
  dst.fetch_add(n,std::memory_order_relaxed);
}
inline void updateMax(std::atomic<uint64_t>& dst,uint64_t n) noexcept {
  auto prev=dst.load(std::memory_order_relaxed);
  while(prev<n&&!dst.compare_exchange_weak(
      prev,n,std::memory_order_relaxed,std::memory_order_relaxed)){}
}
inline Origin& currentOrigin() noexcept {
  static thread_local Origin s=Other;return s;
}
class ScopedOrigin {
  bool active_=false;
  Origin previous_=Other;
public:
  explicit ScopedOrigin(Origin value) noexcept :active_(enabled()) {
    // The original game path remains unchanged if the diagnostic is OFF.
    if(active_){ previous_=currentOrigin();currentOrigin()=value; }
  }
  ~ScopedOrigin() noexcept {if(active_)currentOrigin()=previous_;}
  ScopedOrigin(const ScopedOrigin&)=delete;
  ScopedOrigin& operator=(const ScopedOrigin&)=delete;
};
inline void recordOriginalDiscard(uint64_t descSize) noexcept {
  if(!enabled())return;
  add(counters().original_discard_map_calls);
  add(counters().original_discard_desc_bytes,descSize);
  updateMax(counters().max_observed_discard_desc_bytes,descSize);
}
inline void recordOriginalStagingRequest(uint64_t size) noexcept {
  if(!enabled())return;
  add(counters().original_staging_alloc_requests);
  add(counters().original_staging_requested_bytes,size);
}
inline void recordWaitCheck(uint64_t allocated) noexcept {
  if(!enabled())return;
  auto& c=counters();
  add(c.wait_staging_checks);
  add(c.checks_by_origin[currentOrigin()]);
  updateMax(c.max_reported_staging_allocated_bytes,allocated);
}
inline void recordFlushRequest(bool explicitFlush) noexcept {
  if(!enabled())return;
  add(explicitFlush?counters().explicit_flush_requests:
                    counters().soft_flush_requests);
}
inline void recordFenceWait(uint64_t ticks) noexcept {
  if(!enabled())return;
  auto& c=counters();
  add(c.original_fence_wait_calls);
  add(c.original_fence_wait_qpc,ticks);
  add(c.fence_calls_by_origin[currentOrigin()]);
  add(c.fence_qpc_by_origin[currentOrigin()],ticks);
}
inline Snapshot snapshot() noexcept {
  Snapshot out{};
  LARGE_INTEGER f{};
  if(QueryPerformanceFrequency(&f))out.frequency=uint64_t(f.QuadPart);
  const auto& c=counters();
  out.original_discard_map_calls=c.original_discard_map_calls.load(std::memory_order_relaxed);
  out.original_discard_desc_bytes=c.original_discard_desc_bytes.load(std::memory_order_relaxed);
  out.original_staging_alloc_requests=c.original_staging_alloc_requests.load(std::memory_order_relaxed);
  out.original_staging_requested_bytes=c.original_staging_requested_bytes.load(std::memory_order_relaxed);
  out.wait_staging_checks=c.wait_staging_checks.load(std::memory_order_relaxed);
  for(uint32_t i=0;i<OriginCount;++i) {
    out.checks_by_origin[i]=c.checks_by_origin[i].load(std::memory_order_relaxed);
    out.fence_calls_by_origin[i]=c.fence_calls_by_origin[i].load(std::memory_order_relaxed);
    out.fence_qpc_by_origin[i]=c.fence_qpc_by_origin[i].load(std::memory_order_relaxed);
  }
  out.soft_flush_requests=c.soft_flush_requests.load(std::memory_order_relaxed);
  out.explicit_flush_requests=c.explicit_flush_requests.load(std::memory_order_relaxed);
  out.original_fence_wait_calls=c.original_fence_wait_calls.load(std::memory_order_relaxed);
  out.original_fence_wait_qpc=c.original_fence_wait_qpc.load(std::memory_order_relaxed);
  out.max_reported_staging_allocated_bytes=
      c.max_reported_staging_allocated_bytes.load(std::memory_order_relaxed);
  out.max_observed_discard_desc_bytes=
      c.max_observed_discard_desc_bytes.load(std::memory_order_relaxed);
  return out;
}
} // namespace ldb_s3_261

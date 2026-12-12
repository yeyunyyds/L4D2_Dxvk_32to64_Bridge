// SPDX-License-Identifier: MIT
// S3 plan 2.0: bounded real-DXVK dynamic buffer DISCARD-size bucket observer.
// Independent C++17 helper, no COM, no transport, no alloc, no event log.
// It is NOT connected to the v5 receiver until the separate pinned DXVK
// source-locked overlay and real pixel/route test prove correct installation.
#pragma once
#include <atomic>
#include <cstdint>

namespace ldb_s3_bins {
// Size classes describe ORIGINAL D3D9 resource desc.Size, NOT source payload.
// bin 0: (0,64KiB], 1: (64KiB,256KiB], 2: (256KiB,1MiB],
// 3: (1MiB,4MiB], 4: (4MiB,8MiB], 5: (8MiB,16MiB],
// 6: (16MiB,32MiB], 7: (>32MiB).
inline constexpr uint32_t bucket(uint64_t bytes) noexcept {
  return bytes<=64ull*1024?0u:
         bytes<=256ull*1024?1u:
         bytes<=1024ull*1024?2u:
         bytes<=4ull*1024*1024?3u:
         bytes<=8ull*1024*1024?4u:
         bytes<=16ull*1024*1024?5u:
         bytes<=32ull*1024*1024?6u:7u;
}
struct Snapshot {
  uint32_t size=sizeof(Snapshot);
  uint32_t version=1;
  uint64_t discard_calls[8]{};
  uint64_t discard_resource_bytes[8]{};
  uint64_t attributed_fence_wait_calls[8]{};
  uint64_t attributed_fence_wait_qpc[8]{};
  uint64_t max_discard_resource_size_bytes=0;
};
struct Counters {
  std::atomic<uint64_t> discard_calls[8]{};
  std::atomic<uint64_t> discard_resource_bytes[8]{};
  std::atomic<uint64_t> attributed_fence_wait_calls[8]{};
  std::atomic<uint64_t> attributed_fence_wait_qpc[8]{};
  std::atomic<uint64_t> max_discard_resource_size_bytes{0};
};
inline Counters& counters() noexcept {
  static Counters values;
  return values;
}
inline int& currentlyScopedBucket() noexcept {
  static thread_local int value=-1;
  return value;
}
inline void updateMax(uint64_t bytes) noexcept {
  auto& a=counters().max_discard_resource_size_bytes;
  uint64_t prev=a.load(std::memory_order_relaxed);
  while(prev<bytes && !a.compare_exchange_weak(
      prev,bytes,std::memory_order_relaxed,std::memory_order_relaxed)){}
}
// An ORIGINAL DXVK LockBuffer DISCARD accounting operation increments this
// exactly once, inside its actual original branch. Never count a raw v5 flag
// which the original D3D9 implementation may have ignored.
class DiscardScope {
  int prior_=-1;
public:
  explicit DiscardScope(uint64_t resourceSize,bool actuallyCounts) noexcept
    :prior_(currentlyScopedBucket()) {
    if(!actuallyCounts) {currentlyScopedBucket()=-1;return;}
    const auto index=bucket(resourceSize);
    counters().discard_calls[index].fetch_add(1,std::memory_order_relaxed);
    counters().discard_resource_bytes[index].fetch_add(
        resourceSize,std::memory_order_relaxed);
    updateMax(resourceSize);
    currentlyScopedBucket()=int(index);
  }
  DiscardScope(const DiscardScope&)=delete;
  DiscardScope& operator=(const DiscardScope&)=delete;
  ~DiscardScope() noexcept {currentlyScopedBucket()=prior_;}
};
inline void noteCompletedFenceWait(uint64_t elapsedQpc) noexcept {
  const auto scoped=currentlyScopedBucket();
  if(scoped<0 || scoped>7)return;
  counters().attributed_fence_wait_calls[scoped].fetch_add(
      1,std::memory_order_relaxed);
  counters().attributed_fence_wait_qpc[scoped].fetch_add(
      elapsedQpc,std::memory_order_relaxed);
}
inline Snapshot snapshot() noexcept {
  Snapshot out{};
  const auto& c=counters();
  for(unsigned i=0;i<8;++i) {
    out.discard_calls[i]=c.discard_calls[i].load(std::memory_order_relaxed);
    out.discard_resource_bytes[i]=c.discard_resource_bytes[i].load(
        std::memory_order_relaxed);
    out.attributed_fence_wait_calls[i]=c.attributed_fence_wait_calls[i].load(
        std::memory_order_relaxed);
    out.attributed_fence_wait_qpc[i]=c.attributed_fence_wait_qpc[i].load(
        std::memory_order_relaxed);
  }
  out.max_discard_resource_size_bytes=
      c.max_discard_resource_size_bytes.load(std::memory_order_relaxed);
  return out;
}
} // namespace ldb_s3_bins

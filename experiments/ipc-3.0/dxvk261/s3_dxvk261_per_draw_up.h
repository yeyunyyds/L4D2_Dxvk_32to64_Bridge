// SPDX-License-Identifier: MIT
// S3 official public DXVK v2.6.1: independent original bound-VB/IB
// UploadPerDrawData UP ring occupancy/copy request observer.
//
// NOT m_stagingBuffer / WaitStagingBuffer / Vulkan fence telemetry.
// No source Client/Host/wire/FSR/opcode changes and no per-Draw logging.
// Read only, opt-in; default OFF.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <atomic>
#include <cstdint>
namespace ldb_s3_up261 {
constexpr uint32_t Schema=1u;
struct Snapshot {
  uint32_t size=sizeof(Snapshot),version=Schema;
  uint64_t original_bound_up_draws=0;
  uint64_t original_bound_up_requested_bytes=0;
  uint64_t original_bound_vb_requested_bytes=0;
  uint64_t original_bound_ib_requested_bytes=0;
  uint64_t original_swvp_bound_up_draws=0;
  uint64_t original_vb_present_up_draws=0;
  uint64_t original_ib_present_up_draws=0;
  uint64_t original_max_one_draw_up_request_bytes=0;
};
struct Counters {
  std::atomic<uint64_t> original_bound_up_draws{0};
  std::atomic<uint64_t> original_bound_up_requested_bytes{0};
  std::atomic<uint64_t> original_bound_vb_requested_bytes{0};
  std::atomic<uint64_t> original_bound_ib_requested_bytes{0};
  std::atomic<uint64_t> original_swvp_bound_up_draws{0};
  std::atomic<uint64_t> original_vb_present_up_draws{0};
  std::atomic<uint64_t> original_ib_present_up_draws{0};
  std::atomic<uint64_t> original_max_one_draw_up_request_bytes{0};
};
inline Counters& counters() noexcept {
  static Counters c;return c;
}
inline bool enabled() noexcept {
  static const bool on=[] {
    char value[4]{};
    return GetEnvironmentVariableA("LDB_S3_DXVK261_UPDRAW",value,sizeof(value))
      ==1 && value[0]=='1';
  }();
  return on;
}
inline void add(std::atomic<uint64_t>& c,uint64_t val=1u) noexcept {
  c.fetch_add(val,std::memory_order_relaxed);
}
inline void updateMax(std::atomic<uint64_t>& c,uint64_t bytes) noexcept {
  auto previous=c.load(std::memory_order_relaxed);
  while(previous<bytes&&!c.compare_exchange_weak(
      previous,bytes,std::memory_order_relaxed,std::memory_order_relaxed)){}
}
inline void recordOriginalBoundUpDraw(uint64_t total,uint64_t vb,uint64_t ib,
    bool onlySwvp,bool copiesVB,bool copiesIB) noexcept {
  // Caller already checks enabled(); original allocator and copies have
  // already selected the exact size. This is logical CPU UP request bytes,
  // not completed GPU upload bytes or Dxvk staging allocation.
  auto& c=counters();
  add(c.original_bound_up_draws);
  add(c.original_bound_up_requested_bytes,total);
  add(c.original_bound_vb_requested_bytes,vb);
  add(c.original_bound_ib_requested_bytes,ib);
  if(onlySwvp)add(c.original_swvp_bound_up_draws);
  if(copiesVB)add(c.original_vb_present_up_draws);
  if(copiesIB)add(c.original_ib_present_up_draws);
  updateMax(c.original_max_one_draw_up_request_bytes,total);
}
inline Snapshot snapshot() noexcept {
  Snapshot x{};
  const auto& c=counters();
  x.original_bound_up_draws=
    c.original_bound_up_draws.load(std::memory_order_relaxed);
  x.original_bound_up_requested_bytes=
    c.original_bound_up_requested_bytes.load(std::memory_order_relaxed);
  x.original_bound_vb_requested_bytes=
    c.original_bound_vb_requested_bytes.load(std::memory_order_relaxed);
  x.original_bound_ib_requested_bytes=
    c.original_bound_ib_requested_bytes.load(std::memory_order_relaxed);
  x.original_swvp_bound_up_draws=
    c.original_swvp_bound_up_draws.load(std::memory_order_relaxed);
  x.original_vb_present_up_draws=
    c.original_vb_present_up_draws.load(std::memory_order_relaxed);
  x.original_ib_present_up_draws=
    c.original_ib_present_up_draws.load(std::memory_order_relaxed);
  x.original_max_one_draw_up_request_bytes=
    c.original_max_one_draw_up_request_bytes.load(std::memory_order_relaxed);
  return x;
}
} // namespace ldb_s3_up261

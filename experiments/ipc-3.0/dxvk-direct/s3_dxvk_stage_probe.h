// SPDX-License-Identifier: MIT
// S3/plan-2.0: opt-in bounded per-v5-submit DXVK stage accounting.
// This file is independent of Host/Client runtime, the v5 ABI and x86 IPC.
// All durations are wall-clock QPC ticks except thread_cpu_100ns; GPU and
// Vulkan queue completion are NOT measured. Do not add nested QPC values.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <atomic>
#include <cstdint>
namespace ldb_s3_stage {
struct Snapshot {
  uint32_t size=sizeof(Snapshot),version=3;
  uint64_t qpc_frequency=0,accepted=0,rejected=0,updates=0,bytes=0;
  uint64_t receiver_qpc=0,thread_cpu_100ns=0,marker_qpc=0,preflight_qpc=0;
  // All submitted descriptor attempts and all v5 ingress are inclusive.
  // Split successful calls from rejected preflights before comparing to
  // external caller timing, which can intentionally time valid submits only.
  uint64_t successful_receiver_qpc=0,rejected_receiver_qpc=0;
  uint64_t successful_preflight_qpc=0,rejected_preflight_qpc=0;
  uint64_t successful_updates=0,rejected_update_attempts=0;
  uint64_t apply_qpc=0,device_wait_qpc=0,device_held_qpc=0;
  uint64_t lock_buffer_qpc=0,memcpy_qpc=0,unlock_buffer_qpc=0;
  uint64_t lock_calls=0,copy_bytes=0,unlocks=0;
  // V3: original DXVK mapped buffer mode / actual FlushBuffer staging path.
  // Count actual DXVK second-copy+CS writes, not merely possible work.
  uint64_t buffer_mode_unlocks=0,nonbuffer_mode_unlocks=0;
  uint64_t flush_buffer_calls=0,staging_alloc_calls=0,staging_alloc_bytes=0;
  uint64_t staging_copy_calls=0,staging_copy_bytes=0,staging_emit_cs_calls=0;
};
inline bool enabled() noexcept {
  static const bool on=[] {
    char v[4]{};
    return GetEnvironmentVariableA("LDB_S3_DXVK_STAGE_PROBE",v,sizeof(v))
      ==1 && v[0]=='1';
  }();
  return on;
}
inline uint64_t now() noexcept {
  LARGE_INTEGER x{};
  return QueryPerformanceCounter(&x)?uint64_t(x.QuadPart):0;
}
inline uint64_t cpu100ns() noexcept {
  FILETIME created{},exited{},kernel{},user{};
  if(!GetThreadTimes(GetCurrentThread(),&created,&exited,&kernel,&user))
    return 0;
  ULARGE_INTEGER k{},u{};
  k.LowPart=kernel.dwLowDateTime;k.HighPart=kernel.dwHighDateTime;
  u.LowPart=user.dwLowDateTime;u.HighPart=user.dwHighDateTime;
  return k.QuadPart+u.QuadPart;
}
struct Local {
  uint64_t start=0,cpu_start=0,marker=0,preflight=0,apply=0;
  uint64_t wait=0,held=0,lock=0,copy=0,unlock=0;
  uint64_t lock_calls=0,copy_bytes=0,unlocks=0,bytes=0;
  uint64_t buffer_mode_unlocks=0,nonbuffer_mode_unlocks=0;
  uint64_t flush_buffer_calls=0,staging_alloc_calls=0,staging_alloc_bytes=0;
  uint64_t staging_copy_calls=0,staging_copy_bytes=0,staging_emit_cs_calls=0;
  uint32_t updates=0;
  bool accepted=false;
};
inline Local*& current() noexcept {
  static thread_local Local* active=nullptr;
  return active;
}
struct Atomic {
  std::atomic<uint64_t> accepted{0},rejected{0},updates{0},bytes{0};
  std::atomic<uint64_t> receiver{0},cpu{0},marker{0},preflight{0},apply{0};
  std::atomic<uint64_t> successful_receiver{0},rejected_receiver{0};
  std::atomic<uint64_t> successful_preflight{0},rejected_preflight{0};
  std::atomic<uint64_t> successful_updates{0},rejected_update_attempts{0};
  std::atomic<uint64_t> wait{0},held{0},lock{0},copy{0},unlock{0};
  std::atomic<uint64_t> lock_calls{0},copy_bytes{0},unlocks{0};
  std::atomic<uint64_t> buffer_mode_unlocks{0},nonbuffer_mode_unlocks{0};
  std::atomic<uint64_t> flush_buffer_calls{0},staging_alloc_calls{0},staging_alloc_bytes{0};
  std::atomic<uint64_t> staging_copy_calls{0},staging_copy_bytes{0},staging_emit_cs_calls{0};
};
inline Atomic& totals() noexcept {static Atomic data;return data;}
inline void add(std::atomic<uint64_t>& dest,uint64_t n) noexcept {
  dest.fetch_add(n,std::memory_order_relaxed);
}
// Scope starts at receiver ingress; the original synchronous DXVK call
// executes on the same thread. Nested or reentrant submissions restore the
// previous pointer, never share active measurements across threads.
class Scope {
  Local local_{};
  Local* previous_=nullptr;
  bool active_=false;
public:
  explicit Scope(uint32_t updates) noexcept {
    active_=enabled();
    if(active_) {
      previous_=current();
      local_.updates=updates;
      local_.start=now();
      local_.cpu_start=cpu100ns();
      current()=&local_;
    }
  }
  Scope(const Scope&)=delete;
  Scope& operator=(const Scope&)=delete;
  Local* get() noexcept {return active_?&local_:nullptr;}
  ~Scope() noexcept {
    if(!active_)return;
    const auto end=now(),cpu_end=cpu100ns();
    current()=previous_;
    auto& t=totals();
    add(local_.accepted?t.accepted:t.rejected,1);
    add(t.updates,local_.updates);add(t.bytes,local_.bytes);
    const auto wall=end>=local_.start?end-local_.start:0;
    add(t.receiver,wall);
    add(local_.accepted?t.successful_receiver:t.rejected_receiver,wall);
    add(local_.accepted?t.successful_preflight:t.rejected_preflight,
        local_.preflight);
    add(local_.accepted?t.successful_updates:t.rejected_update_attempts,
        local_.updates);
    add(t.cpu,cpu_end>=local_.cpu_start?cpu_end-local_.cpu_start:0);
    add(t.marker,local_.marker);add(t.preflight,local_.preflight);
    add(t.apply,local_.apply);add(t.wait,local_.wait);add(t.held,local_.held);
    add(t.lock,local_.lock);add(t.copy,local_.copy);add(t.unlock,local_.unlock);
    add(t.lock_calls,local_.lock_calls);add(t.copy_bytes,local_.copy_bytes);
    add(t.unlocks,local_.unlocks);
    add(t.buffer_mode_unlocks,local_.buffer_mode_unlocks);
    add(t.nonbuffer_mode_unlocks,local_.nonbuffer_mode_unlocks);
    add(t.flush_buffer_calls,local_.flush_buffer_calls);
    add(t.staging_alloc_calls,local_.staging_alloc_calls);
    add(t.staging_alloc_bytes,local_.staging_alloc_bytes);
    add(t.staging_copy_calls,local_.staging_copy_calls);
    add(t.staging_copy_bytes,local_.staging_copy_bytes);
    add(t.staging_emit_cs_calls,local_.staging_emit_cs_calls);
  }
};
inline Snapshot snapshot() noexcept {
  Snapshot out{};
  LARGE_INTEGER frequency{};
  if(QueryPerformanceFrequency(&frequency))out.qpc_frequency=uint64_t(frequency.QuadPart);
  const auto& s=totals();
  out.accepted=s.accepted.load(std::memory_order_relaxed);
  out.rejected=s.rejected.load(std::memory_order_relaxed);
  out.updates=s.updates.load(std::memory_order_relaxed);
  out.bytes=s.bytes.load(std::memory_order_relaxed);
  out.receiver_qpc=s.receiver.load(std::memory_order_relaxed);
  out.successful_receiver_qpc=s.successful_receiver.load(std::memory_order_relaxed);
  out.rejected_receiver_qpc=s.rejected_receiver.load(std::memory_order_relaxed);
  out.successful_preflight_qpc=s.successful_preflight.load(std::memory_order_relaxed);
  out.rejected_preflight_qpc=s.rejected_preflight.load(std::memory_order_relaxed);
  out.successful_updates=s.successful_updates.load(std::memory_order_relaxed);
  out.rejected_update_attempts=s.rejected_update_attempts.load(std::memory_order_relaxed);
  out.thread_cpu_100ns=s.cpu.load(std::memory_order_relaxed);
  out.marker_qpc=s.marker.load(std::memory_order_relaxed);
  out.preflight_qpc=s.preflight.load(std::memory_order_relaxed);
  out.apply_qpc=s.apply.load(std::memory_order_relaxed);
  out.device_wait_qpc=s.wait.load(std::memory_order_relaxed);
  out.device_held_qpc=s.held.load(std::memory_order_relaxed);
  out.lock_buffer_qpc=s.lock.load(std::memory_order_relaxed);
  out.memcpy_qpc=s.copy.load(std::memory_order_relaxed);
  out.unlock_buffer_qpc=s.unlock.load(std::memory_order_relaxed);
  out.lock_calls=s.lock_calls.load(std::memory_order_relaxed);
  out.copy_bytes=s.copy_bytes.load(std::memory_order_relaxed);
  out.unlocks=s.unlocks.load(std::memory_order_relaxed);
  out.buffer_mode_unlocks=s.buffer_mode_unlocks.load(std::memory_order_relaxed);
  out.nonbuffer_mode_unlocks=s.nonbuffer_mode_unlocks.load(std::memory_order_relaxed);
  out.flush_buffer_calls=s.flush_buffer_calls.load(std::memory_order_relaxed);
  out.staging_alloc_calls=s.staging_alloc_calls.load(std::memory_order_relaxed);
  out.staging_alloc_bytes=s.staging_alloc_bytes.load(std::memory_order_relaxed);
  out.staging_copy_calls=s.staging_copy_calls.load(std::memory_order_relaxed);
  out.staging_copy_bytes=s.staging_copy_bytes.load(std::memory_order_relaxed);
  out.staging_emit_cs_calls=s.staging_emit_cs_calls.load(std::memory_order_relaxed);
  return out;
}
} // namespace ldb_s3_stage

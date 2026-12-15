// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <cstdint>
#include <array>

namespace ldb_m105_s2 {
// One bucket per completed indexed-route decision. No I/O, allocation, IPC
// or extra synchronization in the Draw path. Not a GPU completion witness.
enum class Outcome : unsigned {
  LegacyIneligible, LegacyMode0, LegacyOneShotUsed, Published,
  FallbackBeforePublish, StopBeforeAttempt, StopAfterAttempt, Count
};
struct Snapshot {
  uint64_t legacyIneligible=0, legacyMode0=0, legacyOneShotUsed=0;
  uint64_t published=0, fallback=0, stopBeforeAttempt=0, stopAfterAttempt=0;
  uint64_t legacyRoutes() const noexcept {
    return legacyIneligible+legacyMode0+legacyOneShotUsed+fallback;
  }
  uint64_t attempted() const noexcept { return published+fallback+stopAfterAttempt; }
  uint64_t eligible() const noexcept { return attempted()+legacyOneShotUsed; }
  uint64_t stopped() const noexcept { return stopBeforeAttempt+stopAfterAttempt; }
  uint64_t total() const noexcept { return legacyRoutes()+published+stopped(); }
  // S4 v1 only describes fully dispatched Draws. Never hide terminal stops.
  bool cleanPartition() const noexcept { return stopped()==0; }
};
class RouteCounters {
  static_assert(std::atomic<uint64_t>::is_always_lock_free,
                "route diagnostics must not introduce a mutex");
  std::array<std::atomic<uint64_t>,static_cast<unsigned>(Outcome::Count)> bins_{};
public:
  void note(Outcome o) noexcept {
    bins_[static_cast<unsigned>(o)].fetch_add(1,std::memory_order_relaxed);
  }
  // Requires caller-owned quiescence of ALL indexed route callers, including
  // ineligible legacy ones. The original writer fence alone is not proof.
  // Do not use independent relaxed loads as a coherent live snapshot.
  Snapshot snapshotAtQuiescence() const noexcept {
    return {bins_[0].load(std::memory_order_relaxed),bins_[1].load(std::memory_order_relaxed),
            bins_[2].load(std::memory_order_relaxed),bins_[3].load(std::memory_order_relaxed),
            bins_[4].load(std::memory_order_relaxed),bins_[5].load(std::memory_order_relaxed),
            bins_[6].load(std::memory_order_relaxed)};
  }
  // Only after snapshot is archived, caller admission closed and all callers
  // returned. M owns actual epoch identity and quiescent cut.
  void clearAtQuiescence() noexcept {
    for(auto& bin:bins_) bin.store(0,std::memory_order_relaxed);
  }
};
} // namespace ldb_m105_s2

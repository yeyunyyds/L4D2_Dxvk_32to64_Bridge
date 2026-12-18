// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <cstdint>
#include <thread>

// One permanent producer for the synchronized device specialization.
// Foreign lock holders have already taken s_globalLock. The producer does
// not enter the fused path recursively or run user code while active.
struct LdbFront122 {
  inline static std::atomic<uint64_t> producer{0};
  inline static std::atomic<bool> active{false},blocked{false};
  inline static thread_local unsigned depth=0;
  inline static thread_local bool local=false;
  static bool select(uint64_t id) noexcept {
    if(depth)return false;
    if(!local){
      uint64_t none=0;
      if(!producer.compare_exchange_strong(none,id) && none!=id)return false;
      local=true;
    }
    return true;
  }
  static void drain() noexcept {
    while(active.load())std::this_thread::yield();
  }
  static void acquired() noexcept {
    if(!depth++ && !local){
      blocked.store(true);
      drain();
    }
  }
  static void leaving() noexcept {
    if(!--depth && !local)blocked.store(false);
  }
};

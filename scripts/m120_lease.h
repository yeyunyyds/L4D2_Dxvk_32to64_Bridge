// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <cstdint>
#include <thread>

// A single designated producer, chosen under the ordinary channel mutex.
// Never change primary: a delayed entrant must not clear another producer's
// active flag. A replacement render thread safely uses the regular path.
class LdbLease120 {
  std::atomic<uint64_t> primary{0};
  std::atomic<bool> granted{false},active{false};
  static uint64_t token() noexcept {
    static std::atomic<uint64_t> next{1};
    static thread_local const uint64_t id=next.fetch_add(1,std::memory_order_relaxed);
    return id;
  }
public:
  uint32_t hits=0,slow=0,grants=0;
  // Under normal only, at the end of a successful open-block submission.
  void arm(bool indexed) noexcept {
    if(!primary.load(std::memory_order_relaxed) && indexed)
      primary.store(token(),std::memory_order_release);
    if(primary.load(std::memory_order_relaxed)==token()){
      ++grants;
      granted.store(true);
    }
  }
  // Under normal, before touching the stream or any lifecycle state.
  void revoke() noexcept {
    if(!granted.load(std::memory_order_relaxed))return;
    granted.store(false);
    while(active.load())std::this_thread::yield();
  }
  // Only the designated thread writes active. The sequentially consistent
  // store/load pairs ensure either revoke observes active or we see closure.
  // The scope never publishes, waits for IPC, calls a logger or takes normal.
  struct Scope {
    LdbLease120& gate;
    bool held=false;
    explicit Scope(LdbLease120& g) noexcept:gate(g){
      if(!g.granted.load(std::memory_order_relaxed) ||
         g.primary.load(std::memory_order_acquire)!=token() ||
         g.active.load(std::memory_order_relaxed))return;
      g.active.store(true);
      held=g.granted.load();
      if(!held)g.active.store(false);
    }
    ~Scope(){if(held)gate.active.store(false);}
    Scope(const Scope&)=delete;
    Scope& operator=(const Scope&)=delete;
  };
};

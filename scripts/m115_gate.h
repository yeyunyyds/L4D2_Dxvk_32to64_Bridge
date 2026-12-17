// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <mutex>
#include <thread>

// One exclusion domain for the normal FIFO, Reset and short appends.
// A ticket is valid only for one non-publishing append. Never carry it out
// of a call, wait for IPC under it, or use it to allocate a new block.
class LdbWriter115 {
  std::mutex normal;
  bool enabled=false; // guarded by normal
  std::atomic<bool> busy{true},draining{false};
public:
  void lock(){
    normal.lock();
    if(enabled){
      draining.store(true,std::memory_order_release);
      while(busy.exchange(true,std::memory_order_acquire))
        std::this_thread::yield();
    }
  }
  // First activation is under normal. Initially busy=true so fast writers
  // cannot enter until the first normal unlock publishes the open block.
  void enableLocked() noexcept { enabled=true; }
  void unlock(){
    if(enabled){
      busy.store(false,std::memory_order_release);
      draining.store(false,std::memory_order_release);
    }
    normal.unlock();
  }
  struct Ticket {
    LdbWriter115& gate;
    bool held;
    explicit Ticket(LdbWriter115& g) noexcept : gate(g),
      held(!g.draining.load(std::memory_order_acquire) &&
           !g.busy.exchange(true,std::memory_order_acquire)) {}
    Ticket(const Ticket&)=delete;
    Ticket& operator=(const Ticket&)=delete;
    ~Ticket(){if(held)gate.busy.store(false,std::memory_order_release);}
  };
};

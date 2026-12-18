// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <thread>
#include <cstdint>
#if defined(_WIN32) && defined(_M_IX86)
#include <windows.h>
#endif

// One open DeviceBridge block. Only the original M120 primary can arm it.
// OS asymmetric barrier: unlike an ordinary C++ fence on the revoker, the
// Windows call also orders the producer. Other platforms use the SC protocol.
class LdbOwner124 {
  static uint64_t threadTag124() noexcept {
    static std::atomic<uint64_t> next{1};
    static thread_local const uint64_t tag=next.fetch_add(1,std::memory_order_relaxed);
    return tag;
  }
  std::atomic<uint64_t> designated{0};
  std::atomic<bool> open{false},inside{false};
  bool installed=false; // under normal
public:
  bool retired=false; // under normal
  uint32_t hits=0;
  void arm() noexcept {
    if(retired)return;
    installed=true;
    designated.store(threadTag124(),std::memory_order_release);
    open.store(true,std::memory_order_release);
  }
  // Called on EVERY ordinary Writer acquisition, including controls.
  void close() noexcept {
    if(!installed || retired)return;
    if(designated.load(std::memory_order_relaxed)==threadTag124()){
      open.store(false,std::memory_order_release);
      return;
    }
    retired=true;
    open.store(false);
#if defined(_WIN32) && defined(_M_IX86)
    ::FlushProcessWriteBuffers();
#endif
    while(inside.load())std::this_thread::yield();
  }
  struct Use {
    LdbOwner124& o;
    bool held=false;
    explicit Use(LdbOwner124& owner) noexcept:o(owner){
      if(!o.open.load(std::memory_order_relaxed) || o.designated.load(std::memory_order_acquire)!=threadTag124() || o.inside.load(std::memory_order_relaxed))return;
#if defined(_WIN32) && defined(_M_IX86)
      // Plain x86 stores/loads, no locked exchange on each D3D call.
      o.inside.store(true,std::memory_order_release);
      std::atomic_signal_fence(std::memory_order_seq_cst);
      held=o.open.load(std::memory_order_acquire);
#else
      o.inside.store(true);
      held=o.open.load();
#endif
      if(!held)o.inside.store(false,std::memory_order_release);
    }
    ~Use(){if(held)o.inside.store(false,std::memory_order_release);}
    Use(const Use&)=delete;
    Use& operator=(const Use&)=delete;
  };
};

// SPDX-License-Identifier: MIT
#pragma once
#include <cstdlib>
#include <cstdint>
#include <thread>
#include <mutex>

// This build assumes a single Writer between ordinary mutex acquisitions.
// Fail closed BEFORE a foreign control call can mutate a live span. Never
// wait with the mutex held for the original producer to make another call.
class LdbLease120 {
  std::thread::id primary{};
  bool armed=false; // guarded by normal
public:
  bool lockedReady=false; // only accessed under the ordinary FIFO mutex
  template<bool Raw> void grant(bool indexed) noexcept {
    if constexpr(Raw)arm(indexed);
    else lockedReady=true;
  }
  inline static thread_local LdbLease120* span125=nullptr;
  void arm(bool indexed) noexcept {
    const auto me=std::this_thread::get_id();
    if(indexed && primary==std::thread::id{})primary=me;
    if(me!=primary)return;
    armed=true;
    span125=this;
  }
  void revoke() noexcept {
    if(!armed){lockedReady=false;return;}
    if(span125!=this)std::abort();
    span125=nullptr;
    armed=false;
  }
};

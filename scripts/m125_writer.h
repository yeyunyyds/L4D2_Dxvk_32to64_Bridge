// SPDX-License-Identifier: MIT
#pragma once
#include "log/log.h"
#include <cstdint>
#include <thread>
#include <mutex>

// NoAbort A deliberately leaves the original writer's TLS stale on foreign revoke.
// Diagnostic experiment only. The ordinary FIFO mutex serializes revocations.
class LdbLease120 {
  std::thread::id primary{};
  bool reportedForeignRevoke=false;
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
    if(span125!=this && !reportedForeignRevoke){
      reportedForeignRevoke=true;
      bridge_util::Logger::warn("M125_NOABORT_FOREIGN_REVOKE");
    }
    span125=nullptr;
    armed=false;
  }
};

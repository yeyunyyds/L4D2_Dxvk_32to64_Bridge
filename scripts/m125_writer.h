// SPDX-License-Identifier: MIT
#pragma once
#include <cstdlib>
#include <mutex>
#include <optional>
#include <thread>
#include "m122_front.h"
#include "m124_owner.h"

// Only the original, explicitly selected mode 2 ever sets the TLS pointer.
// Ordinary Writer operations hold normal across revoke and authorization.
class LdbLease120 {
  std::thread::id primary{};
  bool armed=false;
  bool lockedReady=false;
  bool adaptiveOpen=false;
  LdbOwner124 owner;
  inline static std::atomic<bool> downgraded{false};
  void (*notice)()=nullptr;
public:
  inline static thread_local LdbLease120* span125=nullptr;
  static int normalize(int mode) noexcept {
    return mode>=0 && mode<=2 ? mode : 1;
  }
  void arm(bool indexed) noexcept {
    const auto me=std::this_thread::get_id();
    if(indexed && primary==std::thread::id{})primary=me;
    if(me!=primary)return;
    armed=true;
    span125=this;
  }
  void authorize(int mode,bool indexed,void (*notify)()) noexcept {
    if(mode==2){arm(indexed);return;}
    if(mode==0 || downgraded.load(std::memory_order_acquire)){
      lockedReady=true;
      return;
    }
    const auto me=std::this_thread::get_id();
    if(indexed && primary==std::thread::id{})primary=me;
    if(me!=primary)return;
    notice=notify;
    owner.arm();
    adaptiveOpen=true;
  }
  void revoke() noexcept {
    if(armed){
      if(span125!=this)std::abort();
      span125=nullptr;
      armed=false;
      return;
    }
    lockedReady=false;
    if(!adaptiveOpen)return;
    adaptiveOpen=false;
    owner.close();
    if(owner.retired && !downgraded.exchange(true) && notice)notice();
  }
  // The ordinary channel mutex serializes mode 0 with reset, publication,
  // retire and other writers. Do not call lock() here: it clears eligibility.
  struct Guard {
    std::optional<LdbOwner124::Use> use;
    std::unique_lock<std::mutex> lock;
    bool enter(LdbLease120& lease,int mode,std::mutex& normal){
      if(mode==2)return false;
      if(mode==1 && !downgraded.load(std::memory_order_acquire)){
        use.emplace(lease.owner);
        return use->held;
      }
      lock=std::unique_lock<std::mutex>(normal);
      return lease.lockedReady;
    }
  };
};

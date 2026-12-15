// SPDX-License-Identifier: MIT
// S1/M105 P0 — source-neutral implicit SwapChain and Backbuffer RESET evidence.
// Research-only metadata, no COM getters/Release/AddRef, no original IPC,
// no new locks, no game instrumentation or authorization of Reset.
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>

namespace s1_m105_implicit_reset {

enum class Kind : uint8_t { ImplicitChain=1, Backbuffer=2, AutoDepth=3 };
enum class State : uint8_t {
  NoVerifiedImplicitLink=0, LiveOldImplicitReferences=1,
  AllObservedOldReferencesRetired=2, PoisonedOrOverflow=3
};
struct Snapshot {
  State state=State::NoVerifiedImplicitLink;
  uint32_t epoch=0;
  uint32_t liveChain=0;
  uint32_t liveBackbuffer=0;
  uint32_t liveDepth=0;
  uint32_t allObservedReferences=0;
  bool sawOriginalLink=false;
  // A clean metadata ledger is NOT proof that the real Host COM map
  // released its references; callers must separately verify those releases.
  bool metadataOnly=true;
};

template <size_t Capacity=256>
class OriginalImplicitLifetime {
  static_assert(Capacity>0 && Capacity<=4096, "bounded reference metadata");
  struct Slot {
    uint32_t device=0, handle=0, epoch=0;
    Kind kind=Kind::ImplicitChain;
    bool live=false;
  };
  std::array<Slot,Capacity> slots_{};
  uint32_t device_=0, epoch_=1;
  bool bound_=false, sawChain_=false, poisoned_=false;
  bool activeChain() const noexcept {
    for(const auto& s:slots_)
      if(s.live && s.epoch==epoch_ && s.kind==Kind::ImplicitChain)
        return true;
    return false;
  }
  bool record(uint32_t device,uint32_t handle,Kind kind) noexcept {
    if(poisoned_)return false;
    if(!device || !handle) {poisoned_=true;return false;}
    if(!bound_){device_=device;bound_=true;}
    if(device!=device_) {poisoned_=true;return false;}
    if(kind==Kind::ImplicitChain) {
      if(sawChain_ || activeChain()) {poisoned_=true;return false;}
      sawChain_=true;
    } else if(!sawChain_ || !activeChain()) {
      // LinkBackBuffer/LinkAutoDepthStencil cannot be attributed to a
      // lifetime without the authentic implicit LinkSwapchain.
      poisoned_=true;return false;
    }
    for(const auto& s:slots_)
      if(s.live && s.handle==handle) {
        // Real 32-bit client handles may be reused only AFTER a proven
        // destroy/unlink, never while an old record remains.
        poisoned_=true;return false;
      }
    for(auto& s:slots_)if(!s.live) {
      s={device,handle,epoch_,kind,true};return true;
    }
    poisoned_=true;return false;
  }
public:
  // The original FIFO reader observes exact production LinkSwapchain.
  bool linkOriginalImplicit(uint32_t device,uint32_t handle) noexcept {
    return record(device,handle,Kind::ImplicitChain);
  }
  bool linkOriginalBackbuffer(uint32_t device,uint32_t handle) noexcept {
    return record(device,handle,Kind::Backbuffer);
  }
  bool linkOriginalAutoDepth(uint32_t device,uint32_t handle) noexcept {
    return record(device,handle,Kind::AutoDepth);
  }
  // Must be called only AFTER the real Host has released the corresponding
  // gSwapchainReferences owned COM reference AND erased the original map.
  // This method itself never invokes Release and cannot certify COM.
  bool observeActualOwnedReferenceReleased(
      uint32_t device,uint32_t handle,Kind kind) noexcept {
    if(poisoned_ || !bound_ || device!=device_ || !handle)return false;
    for(auto& s:slots_)if(s.live && s.device==device &&
        s.handle==handle && s.kind==kind && s.epoch==epoch_) {
      s.live=false;return true;
    }
    return false;
  }
  Snapshot inspect(uint32_t device) const noexcept {
    Snapshot a{};
    a.epoch=epoch_;
    a.sawOriginalLink=bound_ && device==device_ && sawChain_;
    if(poisoned_ || (bound_ && device!=device_)) {
      a.state=State::PoisonedOrOverflow;return a;
    }
    if(!a.sawOriginalLink)return a;
    for(const auto& s:slots_)if(s.live && s.epoch==epoch_) {
      if(s.kind==Kind::ImplicitChain)++a.liveChain;
      else if(s.kind==Kind::Backbuffer)++a.liveBackbuffer;
      else if(s.kind==Kind::AutoDepth)++a.liveDepth;
      ++a.allObservedReferences;
    }
    a.state=a.allObservedReferences?
        State::LiveOldImplicitReferences:
        State::AllObservedOldReferencesRetired;
    return a;
  }
  // Not a Reset ACK. Only invoked AFTER the real Host COM inventory,
  // S3/Pool/STOP preflights, real backend Reset and original x86 ACK have
  // been independently authenticated by M. Otherwise return false.
  bool advanceAfterVerifiedBackendReset(
      uint32_t device,bool actualBackendSOk,
      bool actualHostComReferencesCleared,
      bool authenticatedSameEpochAck) noexcept {
    const auto a=inspect(device);
    if(a.state!=State::AllObservedOldReferencesRetired ||
       !actualBackendSOk || !actualHostComReferencesCleared ||
       !authenticatedSameEpochAck || epoch_==std::numeric_limits<uint32_t>::max())
      return false;
    ++epoch_;
    sawChain_=false;
    for(auto& s:slots_)s.live=false;
    return true;
  }
};
}

// SPDX-License-Identifier: MIT
// S3 M105 P0 reset: non-reborrowable Host ORIGINAL FIFO loan completion gate.
// This gate is ONLY for the same original DeviceBridge m105ReadOriginalDirect
// path. It does not own/mint UploadPool slots, credit, UID, queue or ABI.
// M must arm it at authenticated Host Session install, acquire a Ticket before
// reading the active Endpoint, and mark the Ticket completed ONLY AFTER
// m105ReadOriginalDirect reports successful original m105FinishOriginal.
// A failed/uncertain read permanently poisons the epoch, never auto-replays.
// M's S2 original writer fence and ALL other original FIFO loans remain
// separate required proofs. Do not auto-enable in the game.
#pragma once
#include "m105_integration_seam.h"
#include <atomic>
#include <cstdint>
#include <utility>
#include <type_traits>
namespace ldb_m102_original_loan {
using ldb_m105::DeviceKey;
inline bool exactKey(const DeviceKey& a,const DeviceKey& b) noexcept {
  return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
         a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
}
class HostLoanFence {
  // Closed stops future M105 loan tickets at a SINGLE atomic CAS frontier.
  // A past borrower that won CAS before Closed MUST return its original credit
  // (or poison the epoch) before the Host can declare this fence drained.
  static constexpr uint64_t Closed=uint64_t(1)<<63;
  static constexpr uint64_t Poisoned=uint64_t(1)<<62;
  static constexpr uint64_t CountMask=Poisoned-1;
  const DeviceKey key_{};
  std::atomic<uint64_t> state_{0};
  std::atomic<uint64_t> acquired_{0}, returned_{0}, refused_{0};
  std::atomic<bool> committing_{false},committed_{false};
  void finish(bool originalCreditReturned) noexcept {
    if(!originalCreditReturned)state_.fetch_or(Poisoned,std::memory_order_acq_rel);
    else returned_.fetch_add(1,std::memory_order_relaxed);
    state_.fetch_sub(1,std::memory_order_acq_rel);
  }
public:
  class Ticket {
    friend class HostLoanFence;
    HostLoanFence* owner_=nullptr;
    explicit Ticket(HostLoanFence* owner) noexcept:owner_(owner){}
  public:
    Ticket() noexcept=default;
    Ticket(const Ticket&)=delete;
    Ticket& operator=(const Ticket&)=delete;
    Ticket(Ticket&& rhs) noexcept:owner_(std::exchange(rhs.owner_,nullptr)) {}
    Ticket& operator=(Ticket&& rhs) noexcept {
      if(this!=&rhs) {
        finish(false);
        owner_=std::exchange(rhs.owner_,nullptr);
      }
      return *this;
    }
    ~Ticket() noexcept {finish(false);}
    explicit operator bool() const noexcept{return owner_!=nullptr;}
    // MUST be called after the actual original MessageQueue::m105FinishOriginal
    // has returned, not after a V2 receiver merely reported Accepted.
    void finish(bool originalCreditReturned) noexcept {
      auto* owned=std::exchange(owner_,nullptr);
      if(owned)owned->finish(originalCreditReturned);
    }
  };
  explicit HostLoanFence(DeviceKey trusted) noexcept:key_(trusted) {}
  const DeviceKey& trustedKey() const noexcept{return key_;}
  HostLoanFence(const HostLoanFence&)=delete;
  HostLoanFence& operator=(const HostLoanFence&)=delete;
  Ticket acquireBeforeEndpoint(const DeviceKey& requested) noexcept {
    if(!key_.sessionNonce || !key_.streamId || !key_.deviceEpoch ||
       !key_.hostDeviceId || !exactKey(key_,requested)) {
      refused_.fetch_add(1,std::memory_order_relaxed);
      return Ticket{};
    }
    auto old=state_.load(std::memory_order_acquire);
    for(;;) {
      if((old & (Closed|Poisoned)) ||
         (old & CountMask)==CountMask) {
        refused_.fetch_add(1,std::memory_order_relaxed);
        return Ticket{};
      }
      if(state_.compare_exchange_weak(old,old+1,
             std::memory_order_acq_rel,std::memory_order_acquire)) {
        acquired_.fetch_add(1,std::memory_order_relaxed);
        return Ticket(this);
      }
    }
  }
  // Must only be invoked AFTER the S2 original writer publication-stop
  // witness (under its actual writer mutex) has been authenticated by M.
  // This call itself does NOT establish that source-side fact.
  void closeToNewBorrows() noexcept {
    state_.fetch_or(Closed,std::memory_order_acq_rel);
  }
  bool drained() const noexcept {
    const auto v=state_.load(std::memory_order_acquire);
    return (v&Closed) && !(v&Poisoned) && !(v&CountMask);
  }
  bool poisoned() const noexcept {
    return bool(state_.load(std::memory_order_acquire)&Poisoned);
  }
  bool closed() const noexcept {
    return bool(state_.load(std::memory_order_acquire)&Closed);
  }
  // Finalizer effects must be classified by the real original Host owner.
  // The old bool API cannot distinguish a harmless pre-mutation COM Busy
  // from a failed detach AFTER S3's epoch was irreversibly advanced.
  enum class FinalDrainOutcome : uint8_t {
    Completed=0,
    BusyBeforeMutation=1,
    UnknownOrPartiallyCommitted=2
  };
  // EXACTLY one successful old-epoch Host + S3 strict retirement.
  // Call this ONLY after M has independently authenticated original x86
  // publication stop, all original FIFO UploadPool loans and exact endpoint,
  // and after the ticket admission CAS Close frontier.
  // BusyBeforeMutation is retryable ONLY when the caller can establish that
  // neither S3 epoch, Host ingress, native COM ownership nor old UID changed.
  // UnknownOrPartiallyCommitted is terminal: no second detach/Reset/old replay.
  template<class Finalizer>
  bool tryOneFinalDrainClassified(Finalizer&& ownerReset) {
    static_assert(std::is_same<
      typename std::decay<decltype(ownerReset())>::type,
      FinalDrainOutcome>::value,
      "Host finalizer must explicitly classify the no-side-effect Busy path");
    if(!drained() || committed_.load(std::memory_order_acquire))
      return false;
    bool expected=false;
    if(!committing_.compare_exchange_strong(expected,true,
          std::memory_order_acq_rel,std::memory_order_acquire))
      return false;
    // Closed is monotonic, and no old ticket can be admitted after Close.
    // Never run a potentially mutating callback if prior credit is uncertain.
    FinalDrainOutcome outcome=FinalDrainOutcome::UnknownOrPartiallyCommitted;
    try {
      outcome=drained()?ownerReset():
        FinalDrainOutcome::BusyBeforeMutation;
    }catch(...) {
      // A throwing native callback may already have mutated the old epoch.
      outcome=FinalDrainOutcome::UnknownOrPartiallyCommitted;
    }
    if(outcome==FinalDrainOutcome::Completed)
      committed_.store(true,std::memory_order_release);
    else if(outcome!=FinalDrainOutcome::BusyBeforeMutation)
      state_.fetch_or(Poisoned,std::memory_order_acq_rel);
    committing_.store(false,std::memory_order_release);
    return outcome==FinalDrainOutcome::Completed;
  }
  // Compatibility ONLY for already source-pinned M callsites and old tests.
  // bool false is presumed to mean "BUSY before any irreversible effects".
  // M must use the CLASSIFIED API before enabling the original game Reset
  // because its multi-step detach may have partially advanced S3 epoch.
  template<class Finalizer>
  bool tryOneFinalDrain(Finalizer&& ownerReset) {
    return tryOneFinalDrainClassified([&]() -> FinalDrainOutcome {
      return ownerReset()?FinalDrainOutcome::Completed:
                          FinalDrainOutcome::BusyBeforeMutation;
    });
  }
  struct Snapshot {
    uint64_t outstanding=0,acquired=0,originalCreditsReturned=0,refused=0;
    bool closed=false,poisoned=false,committed=false;
  };
  Snapshot snapshot() const noexcept {
    const auto s=state_.load(std::memory_order_acquire);
    return {s&CountMask,
      acquired_.load(std::memory_order_relaxed),
      returned_.load(std::memory_order_relaxed),
      refused_.load(std::memory_order_relaxed),
      bool(s&Closed),bool(s&Poisoned),
      committed_.load(std::memory_order_acquire)};
  }
};
// Integrate into M's EXISTING ORIGINAL DeviceBridge reader, not another
// UploadPool loan / reply / queue. The original m105ReadOriginalDirect returns
// Result::Success only AFTER m105FinishOriginal -> existing finishRead()
// returns the actual original Host UploadPool credit. A V2 "Accepted" alone
// is NOT a valid completion receipt. Caller MUST resolve active Endpoint
// INSIDE onBorrowed after this function has acquired its ticket.
namespace detail {
template<class Bridge,class=void>
struct HasOriginalHeadProbe:std::false_type {};
template<class Bridge>
struct HasOriginalHeadProbe<Bridge,
  std::void_t<decltype(Bridge::m105OriginalHeadReady())>>:std::true_type {};
}
template<class OriginalDeviceBridge,class BorrowedConsumer>
bool consumeActualOriginalHostHead(HostLoanFence& fence,
                                    BorrowedConsumer&& onBorrowed) {
  // A production Host with m105_original_host_head_probe.inl must verify
  // its actual head. The ORIGINAL extracted source transport fixture has
  // only m105ReadOriginalDirect; its caller has already successfully
  // waitForCommand()'d the matching original queue head. Never invent a
  // second reader peek or require a non-existent later production hook.
  if constexpr(detail::HasOriginalHeadProbe<OriginalDeviceBridge>::value) {
    if(!OriginalDeviceBridge::m105OriginalHeadReady())return false;
  }
  auto ticket=fence.acquireBeforeEndpoint(fence.trustedKey());
  if(!ticket)return false;
  try {
    const auto& d=fence.trustedKey();
    const auto result=OriginalDeviceBridge::m105ReadOriginalDirect(
        d.sessionNonce,d.streamId,d.deviceEpoch,
        std::forward<BorrowedConsumer>(onBorrowed));
    const bool originalCreditReturned=(result==decltype(result)::Success);
    ticket.finish(originalCreditReturned);
    return originalCreditReturned;
  }catch(...){
    // Ticket destructor poisons old epoch rather than guessing whether
    // original pool credit was reclaimed after a partial read.
    return false;
  }
}
} // namespace ldb_m102_original_loan

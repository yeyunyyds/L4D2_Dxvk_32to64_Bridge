// SPDX-License-Identifier: MIT
// S3 M102 opt-in verified device registry. Host-local only; M100 wire unchanged.
// Static COM identity/type checks run at registration/replacement, not Draw.
// Reset must wait for BOTH live Pins and in-flight registered Host operations.
#pragma once
#include "m102_registry.h"
#include <cstdint>
#include <mutex>
namespace ldb_m102 {
struct HostDeviceIdentity {
  uint64_t sessionNonce=0;
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  uint64_t hostDeviceId=0;
};
inline bool sameHostDevice(const HostDeviceIdentity& a,
                           const HostDeviceIdentity& b) noexcept {
  return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
         a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
}
// Host supplies the authoritative COM QueryInterface/GetDevice/type check.
// The callbacks must be noexcept and must not retain the passed raw pointer.
// No driver or user callback runs while the VerifiedDeviceRegistry lock is held.
using VerifyStaticIdentity = bool (*)(void* ctx, const Token& token,
              void* localX64Com, const HostDeviceIdentity& expected) noexcept;
using VerifyDynamicDevice = bool (*)(void* ctx,
              const HostDeviceIdentity& expected) noexcept;
struct VerifiedCounters {
  uint64_t registrationChecks=0, registrationFailures=0;
  uint64_t dynamicChecks=0, dynamicFailures=0;
  uint64_t deviceKeyFailures=0;
};
class VerifiedDeviceRegistry {
  // Guards an uncompleted verified Host operation, including the callback
  // and any native COM AddRef/Release done by the underlying Registry.
  // This is separate from the lifetime of a returned CPU Pin.
  struct Operation {
    VerifiedDeviceRegistry* self=nullptr;
    explicit Operation(VerifiedDeviceRegistry* p=nullptr) noexcept:self(p){}
    Operation(const Operation&)=delete;
    Operation& operator=(const Operation&)=delete;
    ~Operation() noexcept {
      if(self) {
        std::lock_guard<std::mutex> lock(self->mutex_);
        --self->activeOperations_;
      }
    }
  };
public:
  VerifiedDeviceRegistry(const HostDeviceIdentity& identity,Refs refs,
                         uint32_t maxSlots=65536)
    : key_(identity), registry_(identity.deviceEpoch,refs,maxSlots) {}
  VerifiedDeviceRegistry(const VerifiedDeviceRegistry&)=delete;
  VerifiedDeviceRegistry& operator=(const VerifiedDeviceRegistry&)=delete;
  Status registerVerified(const HostDeviceIdentity& presented,const Token& t,
                          void* nativeObject,VerifyStaticIdentity verifier,
                          void* context=nullptr) noexcept {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if(closed_)return Status::Closed;
      if(resetting_)return Status::Busy;
      if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
        ++counts_.deviceKeyFailures;return Status::Refusal;
      }
      if(!verifier || !nativeObject){
        ++counts_.registrationFailures;return Status::Refusal;
      }
      ++activeOperations_;
      ++counts_.registrationChecks;
    }
    Operation guard(this);
    // Static QI/GetDevice and native COM operations execute outside mutex_.
    const bool passed=verifier(context,t,nativeObject,presented);
    if(!passed){
      std::lock_guard<std::mutex> lock(mutex_);
      ++counts_.registrationFailures;
      return Status::WrongKind;
    }
    return registry_.registerExact(t,nativeObject);
  }
  Status retire(const HostDeviceIdentity& presented,const Token& t) noexcept {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if(closed_)return Status::Closed;
      if(resetting_)return Status::Busy;
      if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
        ++counts_.deviceKeyFailures;return Status::Refusal;
      }
      ++activeOperations_;
    }
    Operation guard(this);
    return registry_.unregisterExact(t);
  }
  Status acquire(const HostDeviceIdentity& presented,const Token& t,Pin& out,
                 VerifyDynamicDevice dynamic=nullptr,void* context=nullptr) noexcept {
    // Releasing an old out Pin may run final COM Release. Do it BEFORE
    // touching the wrapper lock, also on all fail-closed paths.
    out.release();
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if(closed_)return Status::Closed;
      if(resetting_)return Status::Busy;
      if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
        ++counts_.deviceKeyFailures;return Status::Refusal;
      }
      if(dynamic)++counts_.dynamicChecks;
      ++activeOperations_;
    }
    Operation guard(this);
    if(dynamic && !dynamic(context,presented)){
      std::lock_guard<std::mutex> lock(mutex_);
      ++counts_.dynamicFailures;
      return Status::DeviceLost;
    }
    return registry_.acquire(t,out);
  }
  // Reset is a general renderer Reset primitive. It may retire still-live
  // resources once all CPU Pins and pending COM callbacks have drained.
  // The M105 ORIGINAL Host session must instead call resetAfterRetirement:
  // it is forbidden to detach an old session while any resource is still
  // registered in the Host S3 table, even when all Pins are released.
  Status reset(const HostDeviceIdentity& expectedOld,
               const HostDeviceIdentity& next) noexcept {
    return resetImpl(expectedOld,next,false);
  }
  // Strict one-way old-session proof, for M105 Host teardown only.
  // Atomic with wrapper operation exclusion; a separate preflight liveSlots
  // check at the callsite would suffer a TOCTOU race against Create/Retire.
  Status resetAfterRetirement(const HostDeviceIdentity& expectedOld,
                              const HostDeviceIdentity& next) noexcept {
    return resetImpl(expectedOld,next,true);
  }
  // M105 original Host RESET preflight only. Unlike public registryCounters,
  // this observes the private pendingDrops native COM callback frontier,
  // plus in-flight Verified wrapper operations, without retiring any token.
  // After this returns Ok the single Host original reader and authenticated
  // Source STOP must still prevent new operations; Reset rechecks everything.
  Status preflightOriginalHostRevocation(
      const HostDeviceIdentity& expectedOld) const noexcept {
    // One read-only observation spans BOTH operation counts and native COM
    // Release/pin counters. No driver callback executes within either lock.
    // Registry methods finish before the outer Operation guard reacquires
    // the wrapper mutex, so this lock order introduces no inversion.
    std::lock_guard<std::mutex> lock(mutex_);
    if(closed_)return Status::Closed;
    if(resetting_||activeOperations_)return Status::Busy;
    if(!sameHostDevice(key_,expectedOld))return Status::Refusal;
    return registry_.preflightHostEpochRevocation(expectedOld.deviceEpoch);
  }
  // Only THIS verified Host S3 instance can attest that deviceLost()
  // disposed ALL of its old COM slots, returned all Pins and completed
  // every native Release callback. No wire/request/Source bool is proof.
  // M also needs the original Reader's actual STOP+Pool final frontier
  // before using this for stale Host Ledger entry reconciliation.
  Status preflightOriginalHostLostOwnershipDrained(
      const HostDeviceIdentity& expectedOld) const noexcept {
    // Atomic wrapper+Registry read-only preflight. An in-flight Host
    // verifier must not enter between checking activeOperations_ and
    // pendingDrops. This is NOT a durable certificate or Reset authority;
    // M must independently seal ingress and recheck finalizer fences.
    std::lock_guard<std::mutex> lock(mutex_);
    if(closed_)return Status::Closed;
    if(resetting_ || activeOperations_)return Status::Busy;
    if(!sameHostDevice(key_,expectedOld))return Status::Refusal;
    return registry_.preflightLostHostEpochOwnershipDrained(
        expectedOld.deviceEpoch);
  }
  void deviceLost() noexcept {
    // Device-loss must be able to race an ongoing Reset and win as a NEW loss.
    // Never hold mutex_ while the Registry destroys native COM owners.
    registry_.deviceLost();
  }
  void shutdown() noexcept {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      closed_=true;
    }
    registry_.shutdown();
  }
  VerifiedCounters counters() const noexcept {
    std::lock_guard<std::mutex> lock(mutex_);return counts_;
  }
  Counters registryCounters() const noexcept {
    // Registry has its own lock; no driver callback under mutex_.
    return registry_.counters();
  }
private:
  Status resetImpl(const HostDeviceIdentity& expectedOld,
                   const HostDeviceIdentity& next,
                   bool requireRetired) noexcept {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if(closed_)return Status::Closed;
      if(resetting_||activeOperations_)return Status::Busy;
      if(!sameHostDevice(key_,expectedOld) ||
         next.sessionNonce!=key_.sessionNonce ||
         next.streamId!=key_.streamId ||
         next.hostDeviceId!=key_.hostDeviceId ||
         next.deviceEpoch<=key_.deviceEpoch){
        ++counts_.deviceKeyFailures;return Status::Refusal;
      }
      resetting_=true;
    }
    // All registration/retirement operations are fenced for this epoch.
    // Recheck live resource slots NOW, inside the exclusive Reset window,
    // not via the caller's unlocked liveSlots/outstandingPins snapshots.
    Status rc=Status::Busy;
    if(!requireRetired || registry_.counters().liveSlots==0)
      rc=registry_.reset(next.deviceEpoch);
    // The lower Registry independently waits for last CPU Pin/native COM
    // Release (including pendingDrops) and tracks new DeviceLost events.
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if(rc==Status::Ok && !closed_)key_=next;
      resetting_=false;
      if(closed_)return Status::Closed;
    }
    return rc;
  }
  mutable std::mutex mutex_;
  HostDeviceIdentity key_{};
  Registry registry_;
  VerifiedCounters counts_{};
  uint64_t activeOperations_=0;
  bool resetting_=false,closed_=false;
};
} // namespace ldb_m102

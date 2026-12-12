// SPDX-License-Identifier: MIT
// S3 M102 opt-in verified device registry. Host-local only; M100 wire unchanged.
// Static COM identity/type checks are done at registration/replacement, not
// repeated at each successful receiver resolve. No new resource snapshot.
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
// Host adapter MUST supply the real type and canonical COM device check.
// Do not accept a Client-provided expected identity as independent proof.
// These callbacks cannot re-enter the wrapper or throw.
using VerifyStaticIdentity = bool (*)(void* ctx, const Token& token,
              void* localX64Com, const HostDeviceIdentity& expected) noexcept;
// Dynamic validity (e.g. original device removed/lost) is still checked at
// acquire. Optional callback supplements Registry's epoch/lost/closed checks.
using VerifyDynamicDevice = bool (*)(void* ctx,
              const HostDeviceIdentity& expected) noexcept;
struct VerifiedCounters {
  uint64_t registrationChecks=0, registrationFailures=0;
  uint64_t dynamicChecks=0, dynamicFailures=0;
  uint64_t deviceKeyFailures=0;
};
class VerifiedDeviceRegistry {
public:
  VerifiedDeviceRegistry(const HostDeviceIdentity& identity,Refs refs,
                         uint32_t maxSlots=65536)
    : key_(identity), registry_(identity.deviceEpoch,refs,maxSlots) {}
  VerifiedDeviceRegistry(const VerifiedDeviceRegistry&)=delete;
  VerifiedDeviceRegistry& operator=(const VerifiedDeviceRegistry&)=delete;
  // The only registration path. Refuse null callback to prevent accidentally
  // treating unchecked x64 COM pointers as statically proven valid.
  Status registerVerified(const HostDeviceIdentity& presented,const Token& t,
                          void* nativeObject,VerifyStaticIdentity verifier,
                          void* context=nullptr) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
      ++counts_.deviceKeyFailures;return Status::Refusal;
    }
    if(!verifier || !nativeObject){
      ++counts_.registrationFailures;return Status::Refusal;
    }
    ++counts_.registrationChecks;
    if(!verifier(context,t,nativeObject,key_)){
      ++counts_.registrationFailures;return Status::WrongKind;
    }
    // Only the Host ordered create/replace event may call this method.
    return registry_.registerExact(t,nativeObject);
  }
  Status retire(const HostDeviceIdentity& presented,const Token& t) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
      ++counts_.deviceKeyFailures;return Status::Refusal;
    }
    return registry_.unregisterExact(t);
  }
  Status acquire(const HostDeviceIdentity& presented,const Token& t,Pin& out,
                 VerifyDynamicDevice dynamic=nullptr,void* context=nullptr) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    if(!sameHostDevice(key_,presented)||t.deviceEpoch!=key_.deviceEpoch){
      out.release();++counts_.deviceKeyFailures;return Status::Refusal;
    }
    if(dynamic){
      ++counts_.dynamicChecks;
      if(!dynamic(context,key_)){
        out.release();++counts_.dynamicFailures;return Status::DeviceLost;
      }
    }
    // No repeat QueryInterface/GetDevice here: static verifier was executed
    // when the Host registered/replaced this exact token.
    return registry_.acquire(t,out);
  }
  Status reset(const HostDeviceIdentity& expectedOld,
               const HostDeviceIdentity& next) noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    if(!sameHostDevice(key_,expectedOld) ||
       next.sessionNonce!=key_.sessionNonce ||
       next.streamId!=key_.streamId ||
       next.hostDeviceId!=key_.hostDeviceId ||
       next.deviceEpoch<=key_.deviceEpoch){
      ++counts_.deviceKeyFailures;return Status::Refusal;
    }
    auto rc=registry_.reset(next.deviceEpoch);
    if(rc==Status::Ok)key_=next;
    return rc; // Reset Busy until every in-flight Pin is released
  }
  void deviceLost() noexcept {
    std::lock_guard<std::mutex> lock(mutex_);registry_.deviceLost();
  }
  void shutdown() noexcept {
    std::lock_guard<std::mutex> lock(mutex_);registry_.shutdown();
  }
  VerifiedCounters counters() const noexcept {
    std::lock_guard<std::mutex> lock(mutex_);return counts_;
  }
  Counters registryCounters() const noexcept {
    std::lock_guard<std::mutex> lock(mutex_);return registry_.counters();
  }
private:
  mutable std::mutex mutex_;
  HostDeviceIdentity key_{};
  Registry registry_;
  VerifiedCounters counts_{};
};
} // namespace ldb_m102

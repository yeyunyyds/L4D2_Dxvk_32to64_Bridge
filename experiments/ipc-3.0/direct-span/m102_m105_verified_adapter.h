// SPDX-License-Identifier: MIT
// S3 M102: opt-in adapter to M-owned M105 ResourceApi and DeviceKey.
// Does not change M100 shared wire or M-owned m105_integration_seam.h.
// Header is compiled with the exact M105 Host-local interface, x64 only.
#pragma once
#include "m105_integration_seam.h"
#include "m102_verified_device.h"
#include <cstdint>
#include <limits>
#include <memory>
#include <mutex>
#include <new>
#include <unordered_map>
namespace ldb_m102 {
inline HostDeviceIdentity fromM105(const ldb_m105::DeviceKey& d) noexcept {
  return {d.sessionNonce,d.streamId,d.deviceEpoch,d.hostDeviceId};
}

// One binding belongs to exactly one x64 Host device and one original stream.
// Host MUST keep Registry, attestation context and the original UID oracle
// alive until every M100 borrowed lease has synchronously completed.
struct M105VerifiedBinding {
  ldb_m105::DeviceKey identity{};
  VerifiedDeviceRegistry* verified=nullptr;
  VerifyStaticIdentity staticVerifier=nullptr; // e.g. verifyD3D9StaticIdentity
  void* staticContext=nullptr;
  VerifyDynamicDevice dynamicVerifier=nullptr;
  void* dynamicContext=nullptr;
  ldb_m105::VerifyOriginalUidFn originalUid=nullptr;
  void* uidContext=nullptr;

  M105VerifiedBinding()=default;
  M105VerifiedBinding(const M105VerifiedBinding&)=delete;
  M105VerifiedBinding& operator=(const M105VerifiedBinding&)=delete;
  // A cookie is opaque locally, NOT serialized over IPC. Unique within the
  // binding lifetime; unlike raw Pin* cookies, double release cannot delete
  // a reused unrelated allocation or cause a use-after-free.
  mutable std::mutex pinMutex;
  std::unordered_map<uint64_t,std::unique_ptr<Pin>> inFlight;
  uint64_t nextCookie=1;
  uint64_t releaseRefusals=0;
  uint64_t allocationFailures=0;
  // A cookie disappears from inFlight BEFORE its native COM Release returns.
  // Detached-but-releasing Pins must still block Host session teardown.
  uint64_t releasingPins=0;
  bool quiescent() const noexcept {
    std::lock_guard<std::mutex> lock(pinMutex);
    return inFlight.empty() && releasingPins==0;
  }
};
inline bool m105KeyMatches(const M105VerifiedBinding* b,
                           const ldb_m105::DeviceKey& d) noexcept {
  return b && b->identity.sessionNonce==d.sessionNonce &&
    b->identity.streamId==d.streamId &&
    b->identity.deviceEpoch==d.deviceEpoch &&
    b->identity.hostDeviceId==d.hostDeviceId;
}
inline bool m105VerifiedRegister(void* p,const ldb_m105::DeviceKey& d,
                        const ldb_m100::ResourceToken& t,void* object) {
  auto* b=static_cast<M105VerifiedBinding*>(p);
  return m105KeyMatches(b,d) && b->verified && b->staticVerifier &&
    b->verified->registerVerified(fromM105(d),t,object,
               b->staticVerifier,b->staticContext)==Status::Ok;
}
inline bool m105VerifiedRetire(void* p,const ldb_m105::DeviceKey& d,
                        const ldb_m100::ResourceToken& t) {
  auto* b=static_cast<M105VerifiedBinding*>(p);
  return m105KeyMatches(b,d) && b->verified &&
    b->verified->retire(fromM105(d),t)==Status::Ok;
}
inline bool m105VerifiedResolvePin(void* p,const ldb_m105::DeviceKey& d,
             const ldb_m100::ResourceToken& t,ldb_m105::PinnedResource* out) {
  auto* b=static_cast<M105VerifiedBinding*>(p);
  if(!out||!m105KeyMatches(b,d)||!b->verified ||
     out->referenceCookie||out->hostLocalObject||out->hostDeviceId)
    return false;
  auto pin=std::unique_ptr<Pin>(new(std::nothrow) Pin());
  if(!pin)return false;
  if(b->verified->acquire(fromM105(d),t,*pin,
                       b->dynamicVerifier,b->dynamicContext)!=Status::Ok ||
     !pin->get())return false;
  try {
    std::lock_guard<std::mutex> lock(b->pinMutex);
    if(b->nextCookie==0 || b->nextCookie==UINT64_MAX)return false;
    const uint64_t cookie=b->nextCookie;
    auto inserted=b->inFlight.emplace(cookie,std::move(pin));
    if(!inserted.second)return false;
    ++b->nextCookie; // never reuse any live or retired cookie
    out->hostLocalObject=inserted.first->second->get();
    out->referenceCookie=cookie;
    out->hostDeviceId=d.hostDeviceId;
    return true;
  }catch(const std::bad_alloc&) {
    // Failure counters are shared by concurrent receiver threads too.
    std::lock_guard<std::mutex> lock(b->pinMutex);
    ++b->allocationFailures;
    return false;
  }
}
inline void m105VerifiedReleasePin(void* p,const ldb_m105::DeviceKey& d,
                                    ldb_m105::PinnedResource* out) {
  auto* b=static_cast<M105VerifiedBinding*>(p);
  if(!b || !out || !m105KeyMatches(b,d))return;
  std::unique_ptr<Pin> owned;
  {
    std::lock_guard<std::mutex> lock(b->pinMutex);
    const auto it=b->inFlight.find(out->referenceCookie);
    if(out->hostDeviceId!=d.hostDeviceId ||
       it==b->inFlight.end() ||
       !out->hostLocalObject ||
       out->hostLocalObject!=it->second->get()){
      ++b->releaseRefusals;return;
    }
    owned=std::move(it->second);
    b->inFlight.erase(it);
    ++b->releasingPins;
    *out={};
  }
  // COM resource release and any Host callback execute outside pinMutex.
  // The Host must not consider this binding quiescent until Release returns.
  owned.reset();
  {
    std::lock_guard<std::mutex> lock(b->pinMutex);
    --b->releasingPins;
  }
}
inline bool m105VerifiedOriginalUid(void* p,const ldb_m105::DeviceKey& d,
                                      uint64_t ordinal,uint32_t uid) {
  auto* b=static_cast<M105VerifiedBinding*>(p);
  return m105KeyMatches(b,d)&&b->originalUid &&
     b->originalUid(b->uidContext,d,ordinal,uid);
}
inline ldb_m105::ResourceApi m105VerifiedResourceApi(M105VerifiedBinding* b) {
  ldb_m105::ResourceApi api{};
  api.context=b;
  api.onRegister=m105VerifiedRegister;api.onRetire=m105VerifiedRetire;
  api.resolveAndPin=m105VerifiedResolvePin;
  api.releasePin=m105VerifiedReleasePin;
  api.verifyOriginalUid=m105VerifiedOriginalUid;
  return api;
}
} // namespace ldb_m102

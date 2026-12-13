// SPDX-License-Identifier: MIT
// M105 true native x64 bridge to the ORIGINAL S3 M102 registry.
// Host-local adapter only; no new wire, no serialized pointer.
#pragma once
#include "m105_integration_seam.h"
#include "m102_registry.h"
#include <new>
#include <cstdint>
#include <cstddef>
namespace ldb_m105 {
struct M102DeviceBinding {
  DeviceKey identity{};
  ldb_m102::Registry* original=nullptr;
  void* uidContext=nullptr;
  VerifyOriginalUidFn originalUid=nullptr; // Host's EXISTING ordered UID source
};
inline bool identical(const DeviceKey& a,const DeviceKey& b) {
  return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
         a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
}
inline bool m102Register(void* p,const DeviceKey& dev,
                         const ResourceToken& token,void* nativeObject) {
  auto* b=static_cast<M102DeviceBinding*>(p);
  return b && b->original && identical(b->identity,dev) &&
      token.deviceEpoch==dev.deviceEpoch &&
      b->original->registerExact(token,nativeObject)==ldb_m102::Status::Ok;
}
inline bool m102Retire(void* p,const DeviceKey& dev,const ResourceToken& token) {
  auto* b=static_cast<M102DeviceBinding*>(p);
  return b && b->original && identical(b->identity,dev) &&
      token.deviceEpoch==dev.deviceEpoch &&
      b->original->unregisterExact(token)==ldb_m102::Status::Ok;
}
inline bool m102ResolvePin(void* p,const DeviceKey& dev,
                           const ResourceToken& token,PinnedResource* out) {
  auto* b=static_cast<M102DeviceBinding*>(p);
  if(!b || !out || !b->original || !identical(b->identity,dev) ||
     token.deviceEpoch!=dev.deviceEpoch)return false;
  // Pin is heap-backed only to fit M105's existing opaque callback ABI.
  // On failure, no pointer escapes. The returned object is owned by M102 Pin
  // through receiver synchronous consumption, not by the shared slot.
  auto* pin=new(std::nothrow) ldb_m102::Pin();
  if(!pin)return false;
  if(b->original->acquire(token,*pin)!=ldb_m102::Status::Ok || !pin->get()){
    delete pin;return false;
  }
  out->hostLocalObject=pin->get();
  out->referenceCookie=static_cast<uint64_t>(reinterpret_cast<uintptr_t>(pin));
  out->hostDeviceId=dev.hostDeviceId;
  return true;
}
inline void m102ReleasePin(void* p,const DeviceKey& dev,PinnedResource* out) {
  auto* b=static_cast<M102DeviceBinding*>(p);
  if(!b||!out||!identical(b->identity,dev) ||
     out->hostDeviceId!=dev.hostDeviceId || !out->referenceCookie)return;
  auto* pin=reinterpret_cast<ldb_m102::Pin*>(static_cast<uintptr_t>(out->referenceCookie));
  delete pin;
  *out={};
}
inline bool m102SourceUid(void* p,const DeviceKey& dev,
                          uint64_t ordinal,uint32_t uid) {
  auto* b=static_cast<M102DeviceBinding*>(p);
  return b && identical(b->identity,dev) && b->originalUid &&
         b->originalUid(b->uidContext,dev,ordinal,uid);
}
inline ResourceApi m102ResourceApi(M102DeviceBinding* b) {
  ResourceApi api{};
  api.context=b;
  api.onRegister=m102Register; api.onRetire=m102Retire;
  api.resolveAndPin=m102ResolvePin;
  api.releasePin=m102ReleasePin;
  api.verifyOriginalUid=m102SourceUid;
  return api;
}
} // namespace ldb_m105

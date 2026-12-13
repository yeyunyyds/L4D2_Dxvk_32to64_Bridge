// SPDX-License-Identifier: MIT
// S1 P0: original M105 FIFO-reader-owned Host Present provenance sample.
// DEFAULT UNATTACHED. The original Host must invoke only at a sparse,
// already-sampled real Device9/SwapChain9::Present callback. No extra Present,
// GPU readback, Flush, Query, wait, IPC, worker, or global raw active pointer.
#pragma once
#if !defined(_WIN64)
#error "M105 original Host Presenter provenance is x64 only"
#endif
#include "m105_original_create_device_host.h"
#include "m105_p0_present_surface_probe.h"

namespace ldb_m105_p0_owner_present {
// Lifetime: one Host64 process. The HWND comparison token must remain
// stable through genuine old-epoch Reset/re-CreatedDevice (unlike SessionTag).
// The random salt itself is never logged, sent over wire or used for auth.
// A failed entropy source returns zero: metadata correlation stays UNKNOWN.
inline uint64_t processComparisonSalt() noexcept {
  static const uint64_t salt=[]() noexcept -> uint64_t {
    uint64_t random=0;
    return ldb_m105_create_device::originalHostSecureNonce(random)?
           random:uint64_t(0);
  }();
  return salt;
}
inline void annotateSession(
    ldb_m105_p0_surface::Snapshot& result,
    const ldb_m105::DeviceKey& key) noexcept {
  if(!result.presentBelongsToAuthenticatedSession)return;
  result.sessionTag=ldb_m105_p0_surface::opaqueComparisonTag(
      key.hostDeviceId,key.sessionNonce);
  result.streamId=key.streamId;
  result.deviceEpoch=key.deviceEpoch;
}

template<class OriginalBridge>
ldb_m105_p0_surface::Snapshot deviceOnOriginalReader(
    IDirect3DDevice9* actualDevice,HWND destination=nullptr) noexcept {
  using ldb_m105_p0_surface::Snapshot;
  if(!actualDevice)return Snapshot{};
  auto& owner=ldb_m105_create_device::originalGameOwner<OriginalBridge>();
  // Real S3 Owner will be accessed only after the same old FIFO reader check.
  if(!owner.originalPresenterOnQueueReaderThread())return Snapshot{};
  ldb_m105::DeviceKey verifiedKey{};
  if(!owner.sampledOriginalPresentKeyOnReader(actualDevice,verifiedKey))
    return Snapshot{}; // unknown: NEVER a negative displayed-frame finding
  Snapshot result=ldb_m105_p0_surface::inspect(
      actualDevice,nullptr,destination,actualDevice,processComparisonSalt());
  annotateSession(result,verifiedKey);
  return result;
}

template<class OriginalBridge>
ldb_m105_p0_surface::Snapshot swapchainOnOriginalReader(
    IDirect3DSwapChain9* actualChain,HWND destination=nullptr) noexcept {
  using ldb_m105_p0_surface::Snapshot;
  if(!actualChain)return Snapshot{};
  auto& owner=ldb_m105_create_device::originalGameOwner<OriginalBridge>();
  // The exact original reader must be proven BEFORE any extra COM getter.
  // A foreign worker must not race the original Host Reset/detach lifecycle.
  if(!owner.originalPresenterOnQueueReaderThread())return Snapshot{};
  IDirect3DDevice9* device=nullptr;
  const HRESULT hr=actualChain->GetDevice(&device);
  if(FAILED(hr) || !device) {
    if(device)device->Release();
    return Snapshot{};
  }
  ldb_m105::DeviceKey verifiedKey{};
  Snapshot result{};
  if(owner.sampledOriginalPresentKeyOnReader(device,verifiedKey)) {
    result=ldb_m105_p0_surface::inspect(
        device,actualChain,destination,device,processComparisonSalt());
    annotateSession(result,verifiedKey);
  }
  device->Release(); // GetDevice's original COM reference always returned
  return result;
}
} // namespace ldb_m105_p0_owner_present

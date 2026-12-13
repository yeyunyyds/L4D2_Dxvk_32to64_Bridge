// SPDX-License-Identifier: MIT
// S1 P0 original M105 Host Presenter provenance, DEFAULT UNATTACHED.
// Original FIFO reader authenticates the S3-owned COM Device9 and DeviceKey;
// the existing synchronous l4d2_api_wait::backend callback performs ALL
// additional D3D9 COM getters on the SAME backend execution site as Present.
// No extra Present, backend dispatch, GPU readback, Flush, Query, wait,
// worker, IPC or raw active() Endpoint lookup.
#pragma once
#if !defined(_WIN64)
#error "M105 original Host Presenter provenance is x64 only"
#endif
#include "m105_original_create_device_host.h"
#include "m105_p0_present_surface_probe.h"

namespace ldb_m105_p0_owner_present {
// Stable only for one running Host64 process. No raw HWND or COM pointer
// printed; tags are comparison-only (not cryptographic identification).
inline uint64_t processComparisonSalt() noexcept {
  static const uint64_t salt=[]() noexcept -> uint64_t {
    uint64_t random=0;
    return ldb_m105_create_device::originalHostSecureNonce(random)?
           random:uint64_t(0);
  }();
  return salt;
}
struct BorrowedOriginalPresentClaim {
  IDirect3DDevice9* expected=nullptr; // S3 COM owner retains this pointer
  ldb_m105::DeviceKey key{};
  explicit operator bool() const noexcept {
    return expected && key.sessionNonce && key.hostDeviceId &&
           key.streamId && key.deviceEpoch;
  }
};
template<class OriginalBridge>
BorrowedOriginalPresentClaim captureOnOriginalReader() noexcept {
  BorrowedOriginalPresentClaim claim{};
  auto& owner=ldb_m105_create_device::originalGameOwner<OriginalBridge>();
  // This touches the non-atomic Owner/S3 ONLY on its actual original FIFO
  // reader and only while the existing queue head remains owned. Backend
  // callback is synchronous; the FIFO cannot issue Reset/detach during it.
  owner.sampledOriginalPresenterClaimOnReader(claim.expected,claim.key);
  return claim;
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
// CALL ONLY inside the *existing* Host backend Present lambda, before that
// same lambda invokes exactly ONE original actual Device9::Present.
inline ldb_m105_p0_surface::Snapshot deviceOnBackend(
    const BorrowedOriginalPresentClaim& claim,
    IDirect3DDevice9* actualDevice,HWND destination=nullptr) noexcept {
  using ldb_m105_p0_surface::Snapshot;
  if(!claim || !actualDevice || claim.expected!=actualDevice)
    return Snapshot{}; // no COM getter on unknown/wrong original device
  Snapshot result=ldb_m105_p0_surface::inspect(
      actualDevice,nullptr,destination,claim.expected,
      processComparisonSalt());
  annotateSession(result,claim.key);
  return result;
}
// Same backend thread as real SwapChain9::Present, and only when the
// source Reader supplied an S3/DeviceKey-protected expected Host Device9.
// GetDevice/Release is balanced even for an unexpected receiver.
inline ldb_m105_p0_surface::Snapshot swapchainOnBackend(
    const BorrowedOriginalPresentClaim& claim,
    IDirect3DSwapChain9* actualChain,HWND destination=nullptr) noexcept {
  using ldb_m105_p0_surface::Snapshot;
  if(!claim || !actualChain)return Snapshot{};
  IDirect3DDevice9* device=nullptr;
  const HRESULT hr=actualChain->GetDevice(&device);
  if(FAILED(hr) || !device || device!=claim.expected) {
    if(device)device->Release();
    return Snapshot{};
  }
  Snapshot result=ldb_m105_p0_surface::inspect(
      device,actualChain,destination,claim.expected,
      processComparisonSalt());
  annotateSession(result,claim.key);
  device->Release();
  return result;
}
} // namespace ldb_m105_p0_owner_present

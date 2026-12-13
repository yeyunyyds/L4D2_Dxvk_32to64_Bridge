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

template<class OriginalBridge>
ldb_m105_p0_surface::Snapshot deviceOnOriginalReader(
    IDirect3DDevice9* actualDevice,HWND destination=nullptr) noexcept {
  using ldb_m105_p0_surface::Snapshot;
  if(!actualDevice)return Snapshot{};
  auto& owner=ldb_m105_create_device::originalGameOwner<OriginalBridge>();
  // Real S3 Owner will be accessed only after the same old FIFO reader check.
  if(!owner.originalPresenterOnQueueReaderThread())return Snapshot{};
  IDirect3DDevice9* proven=
     owner.sampledOriginalPresentDeviceOnReader(actualDevice);
  if(!proven)return Snapshot{}; // unknown, not a negative visual pixel finding
  return ldb_m105_p0_surface::inspect(actualDevice,nullptr,
                                      destination,proven);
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
  const auto* proven=owner.sampledOriginalPresentDeviceOnReader(device);
  Snapshot result{};
  if(proven)
    result=ldb_m105_p0_surface::inspect(device,actualChain,
                                        destination,device);
  device->Release(); // GetDevice's original COM reference always returned
  return result;
}
} // namespace ldb_m105_p0_owner_present

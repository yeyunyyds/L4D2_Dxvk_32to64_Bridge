// SPDX-License-Identifier: MIT
// M105 P0: actual original Host gpD3DSwapChains Link -> Present provenance.
// Read-only, opt-in, original SINGLE FIFO reader only. Never AddRef/Deref COM.
// Does NOT prove physical DWM frames or repaired L4D2 gameplay.
#pragma once
#include <array>
#include <cstdint>

namespace ldb_m105_p0_swap_link {
// The actual original Host can issue LinkSwapchain BEFORE the 0xfffd
// HostOwner handshake is installed (Client's implicit swapchain ctor runs
// during CreateDevice). A pre-owner Link is a candidate, not invalid.
struct LinkRecord {
  uint32_t x86Handle=0;
  uint32_t originalLinkUid=0;
  const void* originalHostDevice=nullptr;
  const void* originalHostSwapchain=nullptr;
  bool hostOwnerInstalledAtLink=false;
  bool valid=false;
};
struct PresentRoute {
  uint32_t originalLinkUid=0;
  bool linkObserved=false;
  bool preOwnerLink=false;
  bool activeMappingMatchesOriginalLink=false;
  bool originalChainMatchesLinkedChain=false;
  bool linkParentIsAuthenticatedOwner=false;
  bool authenticatedLinkAndPresent=false;
};
class OriginalReaderLinkRegistry {
  // Fixed upper bound, no allocation, lock or COM lifetime extension.
  // 128 concurrent links is generous for one device; overflow FAILS CLOSED.
  std::array<LinkRecord,128> records_{};
  bool overflow_=false;
public:
  void record(uint32_t x86Handle,uint32_t originalUid,
              const void* originalDevice,const void* originalChain,
              bool ownerInstalledAtLink) noexcept {
    if(!x86Handle || !originalDevice || !originalChain)return;
    for(auto& row:records_) {
      if(row.valid && row.x86Handle==x86Handle) {
        row={x86Handle,originalUid,originalDevice,originalChain,
             ownerInstalledAtLink,true};
        return;
      }
    }
    for(auto& row:records_) {
      if(!row.valid) {
        row={x86Handle,originalUid,originalDevice,originalChain,
             ownerInstalledAtLink,true};
        return;
      }
    }
    overflow_=true; // never evict a live link and claim guessed ownership
  }
  void forgetHandle(uint32_t x86Handle) noexcept {
    for(auto& row:records_)
      if(row.valid && row.x86Handle==x86Handle)row={};
  }
  void forgetDevice(const void* originalDevice) noexcept {
    if(!originalDevice)return;
    for(auto& row:records_)
      if(row.valid && row.originalHostDevice==originalDevice)row={};
  }
  void forgetAll() noexcept {
    records_={};overflow_=false;
  }
  bool overflowed()const noexcept{return overflow_;}
  template<class ActualHostSwapMap>
  PresentRoute inspect(uint32_t originalX86Handle,
                       const void* actualOriginalChain,
                       const void* authenticatedHostDevice,
                       const ActualHostSwapMap& gpD3DSwapChains) const noexcept {
    PresentRoute result{};
    if(!originalX86Handle || !actualOriginalChain || !authenticatedHostDevice ||
       overflow_)return result;
    const auto it=gpD3DSwapChains.find(originalX86Handle);
    if(it==gpD3DSwapChains.end())return result;
    const auto mapped=static_cast<const void*>(it->second);
    for(const auto& row:records_) {
      if(!row.valid || row.x86Handle!=originalX86Handle)continue;
      result.linkObserved=true;
      result.originalLinkUid=row.originalLinkUid;
      result.preOwnerLink=!row.hostOwnerInstalledAtLink;
      result.activeMappingMatchesOriginalLink=mapped==row.originalHostSwapchain;
      result.originalChainMatchesLinkedChain=
          actualOriginalChain==row.originalHostSwapchain;
      result.linkParentIsAuthenticatedOwner=
          row.originalHostDevice==authenticatedHostDevice;
      // All independent identities must agree. Never infer ownership
      // solely from a successful Present or a matching sampled count.
      result.authenticatedLinkAndPresent=
          result.activeMappingMatchesOriginalLink &&
          result.originalChainMatchesLinkedChain &&
          result.linkParentIsAuthenticatedOwner;
      return result;
    }
    return result;
  }
};
// Caller contract: link/present/destroy/reset happen on SAME original Host
// DeviceBridge reader, never in the asynchronous backend Present callback.
inline OriginalReaderLinkRegistry& originalReaderLinks() noexcept {
  static OriginalReaderLinkRegistry links{};
  return links;
}
} // namespace ldb_m105_p0_swap_link

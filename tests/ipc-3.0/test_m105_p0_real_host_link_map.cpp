// SPDX-License-Identifier: MIT
// Pure native logic of original Host's read-only link registry. This does
// not perform GPU work, mimic a production D3D9 switch, or claim pixels.
#include "../../experiments/ipc-3.0/direct-span/m105_p0_actual_host_swap_link_audit.h"
#include <cassert>
#include <cstdint>
#include <unordered_map>
using ldb_m105_p0_swap_link::OriginalReaderLinkRegistry;
int main() {
  OriginalReaderLinkRegistry tracker{};
  int firstDevice=1, secondDevice=2, linkedChain=3, otherChain=4;
  const void* device=&firstDevice;
  const void* foreign=&secondDevice;
  const void* chain=&linkedChain;
  const void* changed=&otherChain;
  std::unordered_map<uint32_t,const void*> actualHostMap;
  actualHostMap.emplace(345u,chain);
  // The real Client creates its implicit SwapChain before 0xfffd HostOwner.
  tracker.record(345u,0u,device,chain,false);
  auto before=tracker.inspect(345u,chain,nullptr,actualHostMap);
  assert(!before.linkObserved && !before.authenticatedLinkAndPresent);
  auto valid=tracker.inspect(345u,chain,device,actualHostMap);
  assert(valid.linkObserved && valid.preOwnerLink &&
         valid.originalLinkUid==0u &&
         valid.activeMappingMatchesOriginalLink &&
         valid.originalChainMatchesLinkedChain &&
         valid.linkParentIsAuthenticatedOwner &&
         valid.authenticatedLinkAndPresent);
  // A wrong S3-verified COM Device must not authenticate the link.
  auto wrongOwner=tracker.inspect(345u,chain,foreign,actualHostMap);
  assert(wrongOwner.linkObserved && !wrongOwner.linkParentIsAuthenticatedOwner &&
         !wrongOwner.authenticatedLinkAndPresent);
  // Original gpD3DSwapChains mapping changed independently.
  actualHostMap[345u]=changed;
  auto wrongMap=tracker.inspect(345u,chain,device,actualHostMap);
  assert(wrongMap.linkObserved && !wrongMap.activeMappingMatchesOriginalLink &&
         !wrongMap.authenticatedLinkAndPresent);
  actualHostMap[345u]=chain;
  auto wrongChain=tracker.inspect(345u,changed,device,actualHostMap);
  assert(wrongChain.linkObserved && !wrongChain.originalChainMatchesLinkedChain &&
         !wrongChain.authenticatedLinkAndPresent);
  // Handle reuse from a different original Link replaces the slot.
  tracker.record(345u,17u,device,changed,true);
  auto rebind=tracker.inspect(345u,changed,device,actualHostMap);
  assert(rebind.linkObserved && !rebind.preOwnerLink &&
         rebind.originalLinkUid==17u && !rebind.authenticatedLinkAndPresent);
  actualHostMap[345u]=changed;
  assert(tracker.inspect(345u,changed,device,actualHostMap)
           .authenticatedLinkAndPresent);
  tracker.forgetHandle(345u);
  assert(!tracker.inspect(345u,changed,device,actualHostMap)
             .authenticatedLinkAndPresent);
  tracker.record(345u,18u,device,chain,true);
  tracker.forgetDevice(foreign);
  assert(tracker.inspect(345u,chain,device,actualHostMap).linkObserved);
  tracker.forgetDevice(device);
  assert(!tracker.inspect(345u,chain,device,actualHostMap).linkObserved);
  // Bounded registry exhaustion must NEVER evict an old slot to invent
  // identity for a newly submitted 129th live Client swapchain.
  tracker.forgetAll();
  for(uint32_t k=0;k<128u;++k)
    tracker.record(k+1u,k,device,chain,false);
  assert(!tracker.overflowed());
  tracker.record(200u,200u,device,chain,true);
  assert(tracker.overflowed());
  actualHostMap[1u]=chain;
  assert(!tracker.inspect(1u,chain,device,actualHostMap)
             .authenticatedLinkAndPresent);
  tracker.forgetAll();
  assert(!tracker.overflowed());
  assert(!tracker.inspect(1u,chain,device,actualHostMap).linkObserved);
  tracker.record(1u,201u,device,chain,true);
  assert(tracker.inspect(1u,chain,device,actualHostMap)
             .authenticatedLinkAndPresent);
  return 0;
}

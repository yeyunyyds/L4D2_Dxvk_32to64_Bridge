// SPDX-License-Identifier: MIT
// Optional rejection-only diagnostic. NEVER changes the exact-three gate.
// Single original FIFO owner, no COM calls or retained COM pointers.
#pragma once
#include "s1_m105_current_implicit_owned_map_proof.h"
namespace s1_m105_root_detail {
using s1_m105_current_implicit::Kind;
using s1_m105_current_implicit::Link;
struct Detail {
  uint32_t rootMatches=0,rootMapMissing=0,rootMapChanged=0,rootOwnedWrong=0;
  uint32_t currentChainChildMatches=0,currentChainChildWrong=0;
  uint32_t extraUnscoped=0,extraOtherOwner=0;
  bool shapeValid=false,inventoryComplete=false;
  uint32_t matchingChildHandle=0;
  uintptr_t matchingChildIdentity=0;
};
// visit() is a read-only enumeration of the actual adopted entries:
// handle, IUnknown* object, uint32_t swapchainParent. The parent is NOT
// an x86 device handle. Even a matching child is NOT promotion authority.
template<class Chains,class Surfaces,class Owned>
Detail classify(const std::array<Link,3>& roots,const Chains& chains,
                const Surfaces& surfaces,const Owned& owned) {
  Detail d{};
  uint32_t chainHandle=0,mask=0;
  for(size_t i=0;i<roots.size();++i){
    const auto& l=roots[i];const auto k=static_cast<unsigned>(l.kind);
    if(k>2 || !l.handle || !l.borrowedInterface || (mask&(1u<<k)))return d;
    mask|=1u<<k;
    for(size_t j=0;j<i;++j)
      if(roots[j].handle==l.handle ||
         roots[j].borrowedInterface==l.borrowedInterface)return d;
    if(l.kind==Kind::Chain)chainHandle=l.handle;
  }
  d.shapeValid=true;
  // Unlike verify(), inspect the three required roots even if global
  // inventory size is not three. This is diagnostic ONLY.
  for(const auto& l:roots) {
    if(l.kind==Kind::Chain){
      const auto i=chains.find(l.handle);
      if(i==chains.end() || !i->second){++d.rootMapMissing;continue;}
      if(reinterpret_cast<uintptr_t>(i->second)!=l.borrowedInterface){++d.rootMapChanged;continue;}
      if(!owned.m105OwnsExactRootReference(l.handle,i->second)){++d.rootOwnedWrong;continue;}
    }else{
      const auto i=surfaces.find(l.handle);
      if(i==surfaces.end() || !i->second){++d.rootMapMissing;continue;}
      if(reinterpret_cast<uintptr_t>(i->second)!=l.borrowedInterface){++d.rootMapChanged;continue;}
      if(!owned.m105OwnsExactRootReference(l.handle,i->second)){++d.rootOwnedWrong;continue;}
    }
    ++d.rootMatches;
  }
  d.inventoryComplete=owned.m105VisitOwnedForRejection([&](uint32_t handle,auto* object,uint32_t parent){
    for(const auto& l:roots)if(l.handle==handle)return;
    if(!parent){++d.extraUnscoped;return;}
    if(parent!=chainHandle){++d.extraOtherOwner;return;}
    const auto i=surfaces.find(handle);
    // Ordinary typed conversion for pointer comparison; no QueryInterface.
    if(object && i!=surfaces.end() && i->second && i->second==object &&
       chains.find(handle)==chains.end()) {
      ++d.currentChainChildMatches;
      d.matchingChildHandle=handle;
      d.matchingChildIdentity=reinterpret_cast<uintptr_t>(i->second);
    }else ++d.currentChainChildWrong;
  });
  return d;
}
// Field UID 30365: only the observed one current-chain child is admitted.
// Caller MUST already have authenticated old drain with empty global map,
// successful backend Reset and genuine ordered three Link identities.
// The original map retains ownership; no extra ledger row or Release.
struct ChildWitness {
  uint32_t handle=0;
  uintptr_t identity=0;
};
inline bool sameChild(const ChildWitness& a,const ChildWitness& b) noexcept {
  return a.handle==b.handle && a.identity==b.identity;
}
inline bool singleCurrentChainChild(const Detail& d,size_t count,
                                   ChildWitness& out) noexcept {
  if(count!=4 || !d.shapeValid || !d.inventoryComplete || d.rootMatches!=3 ||
     d.rootMapMissing || d.rootMapChanged || d.rootOwnedWrong ||
     d.currentChainChildMatches!=1 || d.currentChainChildWrong ||
     d.extraUnscoped || d.extraOtherOwner || !d.matchingChildHandle ||
     !d.matchingChildIdentity)return false;
  out={d.matchingChildHandle,d.matchingChildIdentity};
  return true;
}
template<class Chains,class Surfaces,class Owned>
bool verifyFieldScope(const std::array<Link,3>& roots,const Chains& chains,
                      const Surfaces& surfaces,const Owned& owned,ChildWitness& out) {
  out={};
  const auto strict=s1_m105_current_implicit::verify(roots,chains,surfaces,owned);
  if(strict==s1_m105_current_implicit::Result::Matched)return true;
  if(strict!=s1_m105_current_implicit::Result::UnexpectedOwnedCount ||
     owned.m105P0OwnedReferences()!=4)return false;
  return singleCurrentChainChild(classify(roots,chains,surfaces,owned),
                                owned.m105P0OwnedReferences(),out);
}
} // namespace s1_m105_root_detail

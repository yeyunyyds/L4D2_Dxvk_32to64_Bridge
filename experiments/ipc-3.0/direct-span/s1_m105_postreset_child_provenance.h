// SPDX-License-Identifier: MIT
// S1 M105: candidate-only lineage proof for additional post-Reset
// GetBackBuffer adopted COM references. NEVER an admission override.
// No COM calls, allocations, locks or IPC; original Host FIFO only.
#pragma once
#include "s1_m105_current_implicit_owned_map_proof.h"
#include <array>
#include <cstddef>
#include <cstdint>
namespace s1_m105_child_provenance {
using s1_m105_current_implicit::Kind;
using s1_m105_current_implicit::Link;
enum class Result : uint8_t {
  CandidateOnly, OldDrainNotCertified, BackendNotCertified, BadRootShape,
  RootMapOrOwnedMismatch, MissingOriginalWitness, WrongChild,
  UnexpectedOwnedEntry, MissingObservedChild, Capacity, Poisoned
};
class Tracker {
  // Deliberately fixed and small; legitimate larger inventories are not
  // silently accepted as current-epoch provenance.
  static constexpr size_t MaxChildren=64u;
  struct Child {
    uint32_t handle=0,chain=0,uid=UINT32_MAX;
    uintptr_t interfaceAddress=0; // exact returned typed surface, borrowed
  };
  std::array<Child,MaxChildren> children_{};
  uint32_t source_=0,oldDrainUid_=UINT32_MAX;
  size_t count_=0;
  bool armed_=false,backend_=false,poison_=false;
  Result fail(Result r) noexcept {poison_=true;return r;}
public:
  // Call only after actual original old 0xfffc 72B ACK construction,
  // one-way S3 detach and verified ZERO *global* adopted Host refs.
  // A caller-supplied bool cannot independently attest these facts.
  bool armAfterRealOldDrain(uint32_t source,uint32_t originalDrainUid,
                           bool authenticatedOldDrainAndEmptyGlobalMap) noexcept {
    if(poison_ || armed_ || !source || originalDrainUid==UINT32_MAX ||
       !authenticatedOldDrainAndEmptyGlobalMap){
      poison_=true;return false;
    }
    source_=source;oldDrainUid_=originalDrainUid;armed_=true;return true;
  }
  // Call only after the actual backend Reset/ResetEx D3D_OK (no ACK claim).
  bool onActualBackendSuccess(uint32_t source) noexcept {
    if(poison_ || !armed_ || backend_ || source!=source_){
      poison_=true;return false;
    }
    backend_=true;return true;
  }
  // Future optional original GetBackBuffer site AFTER actual adopt and
  // gpD3DResources assignment, with genuine Host Reader currentUID.
  // Never infer original UID from frame-local get_counter.
  bool onOriginalGetBackBufferAdopt(uint32_t source,uint32_t handle,
      uint32_t parentChain,uintptr_t typedSurface,uint32_t uid) noexcept {
    if(poison_ || !armed_ || !backend_ || source!=source_ ||
       !handle || !parentChain || handle==parentChain || !typedSurface ||
       uid==UINT32_MAX || uid<=oldDrainUid_ || count_==MaxChildren ||
       (count_ && uid<=children_[count_-1].uid)){
      poison_=true;return false;
    }
    for(size_t i=0;i<count_;++i)
      if(children_[i].handle==handle){poison_=true;return false;}
    children_[count_++]={handle,parentChain,uid,typedSurface};
    return true;
  }
  // Actual original map erase/Release of a tracked extra ref would make a
  // later re-adoption/handle reuse ambiguous until separately attested.
  void onOriginalOwnedRelease(uint32_t handle) noexcept {
    for(size_t i=0;i<count_;++i)
      if(children_[i].handle==handle)poison_=true;
  }
  bool poisoned() const noexcept{return poison_;}
  size_t observedChildren() const noexcept{return count_;}
  // Read-only candidate classified AFTER original root verifier returned
  // UnexpectedOwnedCount. It does NOT authorize S1 shadow promotion, S3
  // attach or a Host 80B ACK. The original strict 3-root gate is unchanged.
  template<class Chains,class Surfaces,class Owned>
  Result inspectCandidate(uint32_t source,uint32_t actualOfferUid,
      const std::array<Link,3>& roots,const Chains& chains,
      const Surfaces& surfaces,const Owned& owned) const {
    if(poison_)return Result::Poisoned;
    if(!armed_ || source!=source_ || oldDrainUid_>=actualOfferUid)
      return Result::OldDrainNotCertified;
    if(!backend_)return Result::BackendNotCertified;
    if(!count_)return Result::MissingOriginalWitness;
    uint32_t kinds=0,chainHandle=0;
    for(size_t i=0;i<roots.size();++i){
      const auto& root=roots[i];
      const uint32_t kind=static_cast<uint32_t>(root.kind);
      if(kind>2 || !root.handle || !root.borrowedInterface ||
         (kinds&(1u<<kind)))return Result::BadRootShape;
      kinds|=1u<<kind;
      for(size_t j=0;j<i;++j)
        if(root.handle==roots[j].handle ||
           root.borrowedInterface==roots[j].borrowedInterface)
          return Result::BadRootShape;
      if(root.kind==Kind::Chain)chainHandle=root.handle;
    }
    for(const auto& root:roots){
      if(root.kind==Kind::Chain){
        const auto i=chains.find(root.handle);
        if(i==chains.end() || !i->second ||
           reinterpret_cast<uintptr_t>(i->second)!=root.borrowedInterface ||
           !owned.m105OwnsExactRootReference(root.handle,i->second))
          return Result::RootMapOrOwnedMismatch;
      }else{
        const auto i=surfaces.find(root.handle);
        if(i==surfaces.end() || !i->second ||
           reinterpret_cast<uintptr_t>(i->second)!=root.borrowedInterface ||
           !owned.m105OwnsExactRootReference(root.handle,i->second))
          return Result::RootMapOrOwnedMismatch;
      }
    }
    for(size_t n=0;n<count_;++n){
      const auto& c=children_[n];
      if(c.chain!=chainHandle || c.uid<=oldDrainUid_ ||
         c.uid>=actualOfferUid)
        return Result::WrongChild;
      for(const auto& root:roots)
        if(root.handle==c.handle)return Result::WrongChild;
      const auto i=surfaces.find(c.handle);
      if(i==surfaces.end() || !i->second ||
         reinterpret_cast<uintptr_t>(i->second)!=c.interfaceAddress)
        return Result::WrongChild;
    }
    // All actual entries must be explained by the 3 verified roots or
    // one of the genuine post-drain GetBackBuffer witnesses. Crucially,
    // a same-chain parent number ALONE is not enough.
    if(owned.m105P0OwnedReferences()!=roots.size()+count_)
      return Result::UnexpectedOwnedEntry;
    std::array<bool,MaxChildren> found{};
    size_t visited=0,rootVisited=0;
    bool extra=false;
    const bool complete=owned.m105VisitOwnedForRejection(
      [&](uint32_t handle,auto* object,uint32_t parent){
        ++visited;
        for(const auto& root:roots)
          if(root.handle==handle){
            if(parent!=0 || !object)extra=true;
            ++rootVisited;return;
          }
        bool matched=false;
        for(size_t n=0;n<count_;++n){
          const auto& c=children_[n];
          if(c.handle!=handle)continue;
          const auto live=surfaces.find(handle);
          if(found[n] || parent!=chainHandle || !object ||
             live==surfaces.end() || !live->second ||
             reinterpret_cast<uintptr_t>(live->second)!=c.interfaceAddress ||
             static_cast<decltype(object)>(live->second)!=object)
            extra=true;
          else found[n]=true;
          matched=true;break;
        }
        if(!matched)extra=true;
      });
    if(!complete)return Result::Capacity;
    if(extra || visited!=roots.size()+count_ ||
       rootVisited!=roots.size())return Result::UnexpectedOwnedEntry;
    for(size_t n=0;n<count_;++n)
      if(!found[n])return Result::MissingObservedChild;
    return Result::CandidateOnly;
  }
};
} // namespace s1_m105_child_provenance

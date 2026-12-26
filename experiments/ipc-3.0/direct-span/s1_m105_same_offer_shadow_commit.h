// SPDX-License-Identifier: MIT
// S1 M105: bind old drain and final shadow promotion to one original Offer.
// Single original Host FIFO owner. No COM calls, ACK generation, IPC or locks.
#pragma once
#include "s1_m105_real_host_implicit_reset_trace.h"
#include "s1_m105_current_implicit_owned_map_proof.h"
#include "s1_m105_owned_root_rejection_detail.h"
#include "m105_m_original_host_next_offer_preflight.h"
namespace s1_m105_same_offer {
using namespace ldb_m105_postreset;
using ldb_m105_create_device::OriginalOffer;
using s1_m105_actual_implicit::ActualHostReaderTrace;
using s1_m105_actual_implicit::ShadowLinkIdentity;
using s1_m105_actual_implicit::ShadowTransferResult;
enum class Result : uint8_t {
  Ready, Promoted, MissingDrain, WrongOldKey, WrongOffer, WrongLinks,
  RootsChanged, AttachNotVerified, TransferRejected, Poisoned
};
class Commit {
  Key old_{};
  uint32_t drainUid_=UINT32_MAX;
  bool pending_=false, prepared_=false, poisoned_=false;
  OriginalOffer offer_{};
  std::array<ShadowLinkIdentity,3> links_{};
  s1_m105_root_detail::ChildWitness child_{};
  static bool sameOffer(const OriginalOffer& a,const OriginalOffer& b) noexcept {
    return a.magic==b.magic && a.version==b.version && a.bytes==b.bytes &&
      a.originalX86DeviceHandle==b.originalX86DeviceHandle &&
      a.originalCommandUid==b.originalCommandUid &&
      a.originalCommandOrdinal==b.originalCommandOrdinal &&
      a.sourceChallenge==b.sourceChallenge &&
      a.canonicalM100Fingerprint==b.canonicalM100Fingerprint &&
      a.clientCapabilities==b.clientCapabilities &&
      a.proposedStreamId==b.proposedStreamId &&
      a.expectedDeviceEpoch==b.expectedDeviceEpoch && a.reserved==b.reserved;
  }
  static bool sameLinks(const std::array<ShadowLinkIdentity,3>& a,
                        const std::array<ShadowLinkIdentity,3>& b) noexcept {
    for(size_t i=0;i<a.size();++i)
      if(a[i].handle!=b[i].handle || a[i].kind!=b[i].kind ||
         a[i].originalComIdentity!=b[i].originalComIdentity ||
         a[i].originalFifoUid!=b[i].originalFifoUid)return false;
    return true;
  }
  template<bool allowCurrentChainChild,class ChainMap,class SurfaceMap,class Owned>
  static bool roots(const std::array<ShadowLinkIdentity,3>& a,
                    const ChainMap& chains,const SurfaceMap& surfaces,
                    const Owned& owned,s1_m105_root_detail::ChildWitness& child) {
    using OwnedRootKind=s1_m105_current_implicit::Kind;
    std::array<s1_m105_current_implicit::Link,3> root{};
    for(size_t i=0;i<a.size();++i){
      OwnedRootKind k=OwnedRootKind::Chain;
      switch(a[i].kind) {
        case s1_m105_actual_implicit::Kind::ImplicitChain:k=OwnedRootKind::Chain;break;
        case s1_m105_actual_implicit::Kind::Backbuffer:k=OwnedRootKind::Backbuffer;break;
        case s1_m105_actual_implicit::Kind::AutoDepth:k=OwnedRootKind::Depth;break;
        default:return false;
      }
      root[i]={a[i].handle,k,a[i].originalComIdentity};
    }
    child={};
    if constexpr(allowCurrentChainChild)
      return s1_m105_root_detail::verifyFieldScope(root,chains,surfaces,owned,child);
    else
      return s1_m105_current_implicit::verify(root,chains,surfaces,owned)==
             s1_m105_current_implicit::Result::Matched;
  }
  Result fail(Result r) noexcept {poisoned_=true;return r;}
public:
  // Caller: exact original receiveOriginalResetDrain success after verified
  // detach and constructed UID-correlated old 72B response. NOT x86 consume.
  bool recordCompletedDrain(Key old,uint32_t uid) noexcept {
    if(poisoned_ || pending_ || !valid(old) || uid==UINT32_MAX){
      poisoned_=true;return false;
    }
    old_=old;drainUid_=uid;pending_=true;return true;
  }
  // Called after M's real read-only new Offer inspect, BEFORE new S3 attach.
  // On this owner all candidate Link UIDs must be between the original
  // old Drain UID and the exact new Offer UID; frame-local ordinal is not used.
  template<bool allowCurrentChainChild=false,class ChainMap,class SurfaceMap,class Owned>
  Result prepare(const HostRearmGate& gate,const ActualHostReaderTrace& trace,
      const OriginalOffer& offer,uint32_t currentUid,uint32_t source,
      const ldb_m105_next_host_offer::Observation& observed,
      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {
    if(poisoned_)return Result::Poisoned;
    if(!pending_)return Result::MissingDrain;
    if(prepared_)return fail(Result::WrongOffer);
    if(!same(old_,gate.previousVerifiedKeyForNextOffer()))return fail(Result::WrongOldKey);
    if(!observed.onlyReadOnlyCandidate ||
       observed.result!=ldb_m105_next_host_offer::Result::CandidateOnlyNeedsS1ComPromotionAndNewS3 ||
       observed.freshAckProduced || observed.newS3Installed || observed.newComPromoted ||
       observed.originalUid!=currentUid || observed.oldHostSource!=source ||
       observed.nextEpoch!=offer.expectedDeviceEpoch ||
       !ldb_m105_create_device::validOffer(offer,currentUid,source) ||
       !gate.nextOfferMayEnter(source,offer.proposedStreamId,offer.expectedDeviceEpoch) ||
       drainUid_>=currentUid)
      return fail(Result::WrongOffer);
    std::array<ShadowLinkIdentity,3> snapshot{};
    if(!trace.copyUnverifiedAttestedLinksForSameOriginalOffer(snapshot))
      return fail(Result::WrongLinks);
    uint32_t last=drainUid_;
    for(const auto& l:snapshot){
      if(l.originalFifoUid<=last || l.originalFifoUid>=currentUid)
        return fail(Result::WrongLinks);
      last=l.originalFifoUid;
    }
    if(!roots<allowCurrentChainChild>(snapshot,chains,surfaces,owned,child_))
      return fail(Result::RootsChanged);
    offer_=offer;links_=snapshot;prepared_=true;return Result::Ready;
  }
  // Only after actual new S3/DXVK verified installation, BEFORE ACK and
  // BEFORE HostRearmGate becomes Live. Same exact FIFO head still owned.
  // If any check fails after attachment, M MUST fail closed; no legacy replay.
  template<bool allowCurrentChainChild=false,class ChainMap,class SurfaceMap,class Owned>
  Result promote(const HostRearmGate& gate,ActualHostReaderTrace& trace,
      const OriginalOffer& offer,uint32_t currentUid,uint32_t source,
      Key installedNewKey,bool actualNewS3AndDxvkVerified,
      const ChainMap& chains,const SurfaceMap& surfaces,const Owned& owned) {
    if(poisoned_)return Result::Poisoned;
    if(!pending_ || !prepared_)return fail(Result::MissingDrain);
    if(!same(old_,gate.previousVerifiedKeyForNextOffer()))return fail(Result::WrongOldKey);
    if(!sameOffer(offer_,offer) ||
       !ldb_m105_create_device::validOffer(offer,currentUid,source) ||
       !gate.nextOfferMayEnter(source,offer.proposedStreamId,offer.expectedDeviceEpoch))
      return fail(Result::WrongOffer);
    if(!actualNewS3AndDxvkVerified || !valid(installedNewKey) ||
       installedNewKey.source!=source || installedNewKey.stream!=offer.proposedStreamId ||
       installedNewKey.epoch!=offer.expectedDeviceEpoch ||
       installedNewKey.sessionNonce==old_.sessionNonce ||
       installedNewKey.hostDeviceId==old_.hostDeviceId)
      return fail(Result::AttachNotVerified);
    std::array<ShadowLinkIdentity,3> now{};
    if(!trace.copyUnverifiedAttestedLinksForSameOriginalOffer(now) ||
       !sameLinks(links_,now))return fail(Result::WrongLinks);
    s1_m105_root_detail::ChildWitness currentChild{};
    if(!roots<allowCurrentChainChild>(now,chains,surfaces,owned,currentChild) ||
       !s1_m105_root_detail::sameChild(child_,currentChild))
      return fail(Result::RootsChanged);
    s1_m105_actual_implicit::ShadowTransferProof<Key> p{};
    p.oldKey=old_;p.nextKey=installedNewKey;
    p.oldDrainUid=drainUid_;p.offerUid=currentUid;
    p.offerChallenge=offer.sourceChallenge;
    p.authenticatedOldDrain=true;p.authenticatedOriginalNewOffer=true;
    p.oldComAndLoansRetired=true;p.realBackendSOk=true;
    p.newS3AndDxvkAttached=true;p.currentOwnedMaps=now;
    if(trace.promoteAttestedShadow(p,gate)!=ShadowTransferResult::Promoted)
      return fail(Result::TransferRejected);
    pending_=false;prepared_=false;old_={};offer_={};links_={};child_={};drainUid_=UINT32_MAX;
    return Result::Promoted;
  }
  bool poisoned() const noexcept{return poisoned_;}
};
} // namespace s1_m105_same_offer

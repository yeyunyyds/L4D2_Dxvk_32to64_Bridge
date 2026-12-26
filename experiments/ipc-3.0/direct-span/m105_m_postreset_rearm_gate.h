// SPDX-License-Identifier: MIT
// M105 NEXT-EPOCH ADMISSION CONTRACT ONLY. Not a game-path hook.
// Records source-side and Host-side independent evidence required before a
// new 0xfffd Offer can be accepted. No UID generation, COM, IPC or activation.
#pragma once
#include <cstdint>
#include <limits>
namespace ldb_m105_postreset {
struct Key {
  uint32_t source=0,stream=0,epoch=0;
  uint64_t sessionNonce=0,hostDeviceId=0;
};
inline bool valid(const Key& k) noexcept {
  return k.source!=0 && k.stream!=0 && k.epoch!=0 &&
    k.epoch!=UINT32_MAX && k.sessionNonce!=0 && k.hostDeviceId!=0;
}
inline bool same(const Key& a,const Key& b) noexcept {
  return a.source==b.source && a.stream==b.stream &&
    a.epoch==b.epoch && a.sessionNonce==b.sessionNonce &&
    a.hostDeviceId==b.hostDeviceId;
}
// A reset cannot advance into UINT32_MAX, since the wire DeviceKey
// explicitly reserves UINT32_MAX as invalid. Reject BEFORE old COM teardown.
inline bool validNextEpoch(uint32_t oldEpoch,uint32_t candidate) noexcept {
  return oldEpoch!=0 && oldEpoch<UINT32_MAX-1u &&
    candidate==oldEpoch+1u;
}
enum class Phase : uint8_t {
  Empty=0, Live=1, OldAck=2, BackendOk=3, ImplicitReady=4,
  NewOfferPending=5, Poisoned=6
};
// This is *not* the authoritative x86 UID/ACK verifier, S3 or COM registry.
// A caller may enter OldAck only AFTER the genuine original FIFO 72B
// Reset-drain reply has passed verifyAccept at the original owned UID.
// The original writer/Host admission gates must remain in force.
class ClientRearmGate {
  Phase phase_=Phase::Empty;
  Key current_{};
  uint32_t nextEpoch_=0;
  uint32_t offerUid_=0;
  uint64_t offerChallenge_=0;
  bool fail() noexcept {phase_=Phase::Poisoned;return false;}
public:
  Phase phase()const noexcept{return phase_;}
  uint32_t expectedNextEpoch()const noexcept{return nextEpoch_;}
  // The original Source Reset callback cleared public Runtime identity. Only
  // this admission gate retains the prior authenticated stream/device scope.
  // Returning it does NOT permit any command until original Writer permits it.
  Key previousVerifiedKeyForReoffer() const noexcept {
    return phase_==Phase::ImplicitReady ? current_ : Key{};
  }
  bool initialArmed(Key exactOriginalAckKey) noexcept {
    if(phase_!=Phase::Empty || !valid(exactOriginalAckKey) ||
       exactOriginalAckKey.epoch!=1)return fail();
    current_=exactOriginalAckKey;phase_=Phase::Live;return true;
  }
  // The passed proof is an independently verified original 0xfffc ACK.
  // No fake nextEpoch or reuse of an old UID is accepted.
  bool onAuthenticatedOldDrain(Key old,uint32_t verifiedNextEpoch,
       bool originalUidChallengeReplyVerified) noexcept {
    if(phase_!=Phase::Live || !same(current_,old) ||
       !originalUidChallengeReplyVerified ||
       !validNextEpoch(current_.epoch,verifiedNextEpoch))return fail();
    nextEpoch_=verifiedNextEpoch;
    phase_=Phase::OldAck;return true;
  }
  bool onOriginalBackendResult(bool exactOriginalBackendSOk,
       bool originalWriterReopened,bool oldResourceReceiptsRevoked) noexcept {
    if(phase_!=Phase::OldAck || !exactOriginalBackendSOk ||
       !originalWriterReopened || !oldResourceReceiptsRevoked)
      return fail();
    phase_=Phase::BackendOk;return true;
  }
  bool onRealClientImplicitRebuild(bool localSwapAndRTAndDepthValid,
       bool originalBridgeHealthy,bool originalLinkCommandsEmitted) noexcept {
    if(phase_!=Phase::BackendOk || !localSwapAndRTAndDepthValid ||
       !originalBridgeHealthy || !originalLinkCommandsEmitted)
      return fail();
    phase_=Phase::ImplicitReady;return true;
  }
  // New challenge and original Command UID are supplied by the genuine
  // ordered writer constructor; this gate DOES NOT mint either value.
  bool onActualOriginalOffer(uint32_t source,uint32_t stream,
       uint32_t epoch,uint32_t originalUid,uint64_t freshChallenge) noexcept {
    if(phase_!=Phase::ImplicitReady || source!=current_.source ||
       stream!=current_.stream || epoch!=nextEpoch_ ||
       originalUid==UINT32_MAX || !freshChallenge)return fail();
    offerUid_=originalUid;offerChallenge_=freshChallenge;
    phase_=Phase::NewOfferPending;return true;
  }
  bool onAuthenticatedNewHostAccept(Key next,
       uint32_t originalReplyUid,uint64_t echoedChallenge,
       bool fullOriginalAcceptVerified) noexcept {
    if(phase_!=Phase::NewOfferPending || !fullOriginalAcceptVerified ||
       !valid(next) || next.source!=current_.source ||
       next.stream!=current_.stream || next.epoch!=nextEpoch_ ||
       originalReplyUid!=offerUid_ ||
       echoedChallenge!=offerChallenge_ ||
       next.sessionNonce==current_.sessionNonce ||
       next.hostDeviceId==current_.hostDeviceId)return fail();
    current_=next;nextEpoch_=0;offerUid_=0;offerChallenge_=0;
    phase_=Phase::Live;return true;
  }
  bool originalV2Authorized(Key key) const noexcept {
    return phase_==Phase::Live && same(key,current_);
  }
};
// The Host separately sees the original 0xfffc command head, its own COM
// retirement, the backend Reset return and newly mapped implicit resources.
// It is forbidden to accept a second initial CreateDevice epoch=1 as a
// substitute for a source authenticated new offer.
class HostRearmGate {
  Phase phase_=Phase::Empty;
  Key current_{};
  uint32_t nextEpoch_=0;
  uint32_t authenticatedOldDrainUid_=UINT32_MAX;
  bool fail()noexcept{phase_=Phase::Poisoned;return false;}
public:
  Phase phase()const noexcept{return phase_;}
  uint32_t expectedNextEpoch()const noexcept{return nextEpoch_;}
  // This is the *genuine* original Host 0xfffc successful 72B ACK UID,
  // never original frame-local Command::get_counter and never wire-provided.
  // Available only after the same Host has truly retired its old S3 and
  // recorded that its actual uid-correlated response could be built.
  uint32_t authenticatedOldDrainUidForNextOffer()const noexcept {
    return phase_==Phase::ImplicitReady ? authenticatedOldDrainUid_ :
      UINT32_MAX;
  }
  bool onGenuineOldHostResetAckBuilt(uint32_t originalReaderOwnedUid,
       bool validOldResetAckBytesProduced) noexcept {
    if(phase_!=Phase::OldAck || !validOldResetAckBytesProduced ||
       !valid(current_) || !nextEpoch_ ||
       originalReaderOwnedUid==UINT32_MAX ||
       authenticatedOldDrainUid_!=UINT32_MAX)return fail();
    authenticatedOldDrainUid_=originalReaderOwnedUid;
    return true;
  }
  // Read-only prior original FIFO/S3 identity. Not a new trusted HostKey;
  // the old installed Endpoint was already detached by genuine 0xfffc.
  Key previousVerifiedKeyForNextOffer()const noexcept {
    return phase_==Phase::ImplicitReady ? current_ : Key{};
  }
  bool initialInstalled(Key actualHostKey)noexcept {
    if(phase_!=Phase::Empty || !valid(actualHostKey) ||
       actualHostKey.epoch!=1)return fail();
    current_=actualHostKey;phase_=Phase::Live;return true;
  }
  bool onRealHostOldEpochDetached(Key old,uint32_t nextEpoch,
       bool originalHeadAndStopVerified,bool loansPinsComEmpty)noexcept {
    if(phase_!=Phase::Live || !same(current_,old) ||
       !originalHeadAndStopVerified || !loansPinsComEmpty ||
       !validNextEpoch(old.epoch,nextEpoch))return fail();
    authenticatedOldDrainUid_=UINT32_MAX;
    nextEpoch_=nextEpoch;phase_=Phase::OldAck;return true;
  }
  bool onBackendResetReturned(uint32_t exactSource,
       bool realBackendSuccess)noexcept {
    if(phase_!=Phase::OldAck || exactSource!=current_.source ||
       !realBackendSuccess)return fail();
    phase_=Phase::BackendOk;return true;
  }
  bool onRealNewImplicitLinks(uint32_t exactSource,
       bool realMappedChain,bool realMappedBackbuffer,
       bool oldShadowNotPoisoned)noexcept {
    if(phase_!=Phase::BackendOk || exactSource!=current_.source ||
       !realMappedChain || !realMappedBackbuffer ||
       !oldShadowNotPoisoned)return fail();
    phase_=Phase::ImplicitReady;return true;
  }
  bool nextOfferMayEnter(uint32_t source,uint32_t stream,
       uint32_t epoch) const noexcept {
    return phase_==Phase::ImplicitReady && source==current_.source &&
      stream==current_.stream && epoch==nextEpoch_;
  }
  bool onActualNewS3AndDxvkInstalled(Key next,
       bool realNewS3Owner,bool dxvk261EndpointVerified,
       bool originalOfferAckBuilt)noexcept {
    if(!nextOfferMayEnter(next.source,next.stream,next.epoch) ||
       !valid(next) || next.sessionNonce==current_.sessionNonce ||
       next.hostDeviceId==current_.hostDeviceId || !realNewS3Owner ||
       !dxvk261EndpointVerified || !originalOfferAckBuilt)return fail();
    current_=next;nextEpoch_=0;authenticatedOldDrainUid_=UINT32_MAX;
    phase_=Phase::Live;return true;
  }
  bool currentHostOwner(Key key)const noexcept {
    return phase_==Phase::Live && same(current_,key);
  }
};
} // namespace ldb_m105_postreset

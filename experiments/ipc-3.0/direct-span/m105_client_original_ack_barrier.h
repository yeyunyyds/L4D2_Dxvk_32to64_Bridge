// SPDX-License-Identifier: MIT
// S2 source-only M105 handshake/receipt barrier. No game CreateDevice hook.
// One original DeviceBridge source at a time. M owns the real queue, mutex,
// original Host session and DXVK261 dispatch; S2 never arms it implicitly.
#pragma once
#include "m105_original_create_device_protocol.h"
#include "m101_d3d9_typed_mapper.h"
#include <cstdint>
namespace ldb_m105_client_barrier {
using ldb_m105_create_device::OriginalOffer;
using ldb_m105_create_device::OriginalAccept;
using ldb_m105::DeviceKey;
using ldb_m101_callsite::TrustedIdentity;
enum class Phase:uint8_t {
  Unarmed=0,WaitingOriginalReply=1,HostDeclined=2,
  ReplyVerified=3,ReadyToArm=4,Poisoned=5
};
class OriginalAckGate {
  Phase phase_=Phase::Unarmed;
  OriginalOffer offer_{};
  DeviceKey host_{};
  uint32_t epochHighWater_=0;
public:
  Phase phase()const noexcept{return phase_;}
  uint32_t epochHighWater()const noexcept{return epochHighWater_;}
  // OriginalOffer must be captured from the REAL Source Command while
  // holding the old original Writer lock (not inferred from an ordinal
  // or a synthesized Host-owned UID).
  bool begin(const OriginalOffer& offer,bool originalWriterLockHeld,
             bool previousOriginalCommandsCompleted)noexcept {
    if(phase_!=Phase::Unarmed || !originalWriterLockHeld ||
       !previousOriginalCommandsCompleted ||
       offer.expectedDeviceEpoch<=epochHighWater_ ||
       !ldb_m105_create_device::validOffer(
          offer,offer.originalCommandUid,offer.originalX86DeviceHandle))
      return false;
    offer_=offer;host_={};epochHighWater_=offer.expectedDeviceEpoch;
    phase_=Phase::WaitingOriginalReply;
    return true;
  }
  // No reply is NOT acceptance. The source cannot resolve resources or
  // issue a MUP1 Draw while phase is WaitingOriginalReply.
  bool onOriginalReply(uint32_t dequeuedOriginalUid,
                       bool actualUidCorrelatedOldReply,
                       int32_t hresult,
                       const OriginalAccept* accept=nullptr)noexcept {
    if(phase_!=Phase::WaitingOriginalReply)return false;
    if(!actualUidCorrelatedOldReply ||
       dequeuedOriginalUid!=offer_.originalCommandUid){
      phase_=Phase::Poisoned;return false;
    }
    // S_FALSE is a verified Host *pre-activation* decline and only then
    // may the caller continue unextended legacy.  Other HRESULT values
    // and untrusted blobs never activate a source.
    if(hresult==1){
      // Old original Host S_FALSE must contain HRESULT ONLY; an attached
      // positive V2 Accept blob would make the result ambiguous.
      if(accept){phase_=Phase::Poisoned;return false;}
      phase_=Phase::HostDeclined;return true;
    }
    if(hresult!=0 || !accept ||
       !ldb_m105_create_device::verifyAccept(
           offer_,*accept,dequeuedOriginalUid,true,host_)){
      host_={};phase_=Phase::Poisoned;return false;
    }
    phase_=Phase::ReplyVerified;return true;
  }
  void onReplyTimeoutOrLostHost()noexcept {
    if(phase_==Phase::WaitingOriginalReply ||
       phase_==Phase::ReplyVerified)
      phase_=Phase::Poisoned;
  }
  bool legacyAllowed()const noexcept {
    return phase_==Phase::Unarmed || phase_==Phase::HostDeclined;
  }
  bool sourceMaySubmitM100()const noexcept {
    return phase_==Phase::ReadyToArm;
  }
  // M must independently authenticate the Host-next and Source-next
  // (UID, ordinal) frontiers under the ORIGINAL mutex/ordered queue.
  // UID can have gaps from native Commands; ordinal is frame-local and
  // may reset to zero at Present. Never demand ordinal==UID.
  bool commitOriginalSourceFrontier(
      uint32_t sourceNextUid,uint64_t sourceNextOrdinal,
      uint32_t authenticatedHostNextUid,
      uint64_t authenticatedHostNextOrdinal,
      bool originalWriterLockHeld,bool originalHostControlDrained,
      TrustedIdentity* source)noexcept {
    if(source)*source={};
    if(phase_!=Phase::ReplyVerified || !source ||
       !originalWriterLockHeld || !originalHostControlDrained)return false;
    if(!sourceNextUid || sourceNextUid==UINT32_MAX ||
       sourceNextUid<=offer_.originalCommandUid ||
       sourceNextUid!=authenticatedHostNextUid ||
       sourceNextOrdinal!=authenticatedHostNextOrdinal ||
       sourceNextOrdinal==UINT64_MAX ||
       !host_.sessionNonce || !host_.hostDeviceId ||
       host_.deviceEpoch!=offer_.expectedDeviceEpoch ||
       host_.streamId!=offer_.proposedStreamId){
      phase_=Phase::Poisoned;host_={};return false;
    }
    *source={host_.sessionNonce,
             uint64_t(offer_.originalX86DeviceHandle),
             host_.streamId,host_.deviceEpoch,true};
    phase_=Phase::ReadyToArm;
    return true;
  }
  // Does not pretend to drain. M must prove ALL old native/typed queue
  // loans returned, S3 pending COM drops complete and Host epoch advanced.
  // Until then no new epoch or delayed reply may revive this source.
  bool clearOnlyAfterOriginalDrain(uint32_t nextDeviceEpoch,
      bool oldSourceStopped,bool allOriginalLoansReturned,
      bool verifiedHostEpochAdvanced)noexcept {
    if(phase_==Phase::Unarmed ||
       nextDeviceEpoch<=epochHighWater_ ||
       !oldSourceStopped || !allOriginalLoansReturned ||
       !verifiedHostEpochAdvanced)return false;
    offer_={};host_={};phase_=Phase::Unarmed;
    // A stale offer from earlier epoch must fail after reset.
    epochHighWater_=nextDeviceEpoch-1;
    return true;
  }
};
} // namespace ldb_m105_client_barrier

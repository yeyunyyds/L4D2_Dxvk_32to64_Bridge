// SPDX-License-Identifier: MIT
// M105 M ORIGINAL Host64 post-Reset 0xfffd candidate ONLY.
// This is a pure read-only preflight. It does NOT install Host S3, promote
// implicit COM shadow, issue any Accept, take an UploadPool loan or permit V2.
// The original Host FIFO owns the exact UID passed into inspect().
#pragma once
#include "m105_original_create_device_protocol.h"
#include "m105_m_postreset_rearm_gate.h"
#include <cstdint>
namespace ldb_m105_next_host_offer {
enum class Result : uint8_t {
  OldEpochStillLive=0,
  WrongOriginalQueueHead=1,
  BadWireOrUid=2,
  WrongSourceStreamOrEpoch=3,
  OriginalHostNotDetached=4,
  MissingRealBackendOrMappedImplicit=5,
  CandidateOnlyNeedsS1ComPromotionAndNewS3=6
};
struct Observation {
  Result result=Result::OldEpochStillLive;
  uint32_t nextEpoch=0;
  uint32_t originalUid=0;
  uint32_t oldHostSource=0;
  bool onlyReadOnlyCandidate=false;
  // A preflight is NEVER an original Host S_OK or new session ACK.
  bool freshAckProduced=false;
  bool newS3Installed=false;
  bool newComPromoted=false;
};
inline Observation inspect(
    const ldb_m105_postreset::HostRearmGate& gate,
    const ldb_m105_create_device::OriginalOffer& offer,
    uint32_t originalReaderOwnedUid,
    uint32_t originalReaderOwnedX86Device,
    bool exactOriginalFifoHeadOwned,
    bool previousHostS3AndLoanFenceDetached,
    bool realResetBackendSucceeded,
    bool actualMappedImplicitChainAndBackbuffer,
    bool s1ShadowComNotPoisoned) noexcept {
  Observation out{};
  if(gate.phase()!=ldb_m105_postreset::Phase::ImplicitReady)
    return out;
  const auto old=gate.previousVerifiedKeyForNextOffer();
  out.nextEpoch=gate.expectedNextEpoch();
  out.oldHostSource=old.source;
  if(!exactOriginalFifoHeadOwned) {
    out.result=Result::WrongOriginalQueueHead;return out;
  }
  if(!ldb_m105_postreset::valid(old) ||
     !ldb_m105_create_device::validOffer(
          offer,originalReaderOwnedUid,originalReaderOwnedX86Device)) {
    out.result=Result::BadWireOrUid;return out;
  }
  out.originalUid=originalReaderOwnedUid;
  if(originalReaderOwnedX86Device!=old.source ||
     offer.proposedStreamId!=old.stream ||
     !ldb_m105_postreset::validNextEpoch(old.epoch,offer.expectedDeviceEpoch) ||
     !gate.nextOfferMayEnter(offer.originalX86DeviceHandle,
                            offer.proposedStreamId,
                            offer.expectedDeviceEpoch) ||
     offer.expectedDeviceEpoch!=out.nextEpoch) {
    out.result=Result::WrongSourceStreamOrEpoch;return out;
  }
  if(!previousHostS3AndLoanFenceDetached) {
    out.result=Result::OriginalHostNotDetached;return out;
  }
  if(!realResetBackendSucceeded ||
     !actualMappedImplicitChainAndBackbuffer ||
     !s1ShadowComNotPoisoned) {
    out.result=Result::MissingRealBackendOrMappedImplicit;return out;
  }
  // Does not claim independent COM ptr identity attestation. Actual map
  // pointers, new S3 verified COM and official DXVK261 module still MUST be
  // validated together before any future Host Accept (not implemented).
  out.result=Result::CandidateOnlyNeedsS1ComPromotionAndNewS3;
  out.onlyReadOnlyCandidate=true;
  return out;
}
} // namespace ldb_m105_next_host_offer

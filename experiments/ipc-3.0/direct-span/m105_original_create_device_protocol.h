// SPDX-License-Identifier: MIT
// M105 original CreateDevice activation contract (NOT an automatic handshake).
// This is a strictly checked 2-way offer/accept that M can serialize only on
// the EXISTING DeviceBridge command + UID-correlated Bridge_Response queue.
// No M100 ABI changes, extra IPC channels, raw pointers or opt-in defaults.
#pragma once
#include "m105_integration_seam.h"
#include <cstdint>
#include <type_traits>
namespace ldb_m105_create_device {
constexpr uint32_t OfferMagic=0x35304f44u;  // DO05
constexpr uint32_t AcceptMagic=0x35304144u; // DA05
constexpr uint16_t Version=1;
struct alignas(8) OriginalOffer {
  uint32_t magic=OfferMagic;
  uint16_t version=Version,bytes=sizeof(OriginalOffer);
  uint32_t originalX86DeviceHandle=0;
  uint32_t originalCommandUid=0;
  uint64_t originalCommandOrdinal=0;
  uint64_t sourceChallenge=0;
  uint64_t canonicalM100Fingerprint=0;
  uint32_t clientCapabilities=0;
  uint32_t proposedStreamId=0;
  uint32_t expectedDeviceEpoch=0;
  uint32_t reserved=0;
};
static_assert(sizeof(OriginalOffer)==56 &&
              std::is_trivially_copyable<OriginalOffer>::value,
              "original CreateDevice offer ABI 56");
struct alignas(8) OriginalAccept {
  uint32_t magic=AcceptMagic;
  uint16_t version=Version,bytes=sizeof(OriginalAccept);
  uint32_t originalX86DeviceHandle=0;
  uint32_t originalCommandUid=0;
  uint64_t originalCommandOrdinal=0;
  uint64_t echoedChallenge=0;
  uint64_t canonicalM100Fingerprint=0;
  uint64_t hostSessionNonce=0;
  uint64_t hostDeviceId=0; // opaque ID, NOT x64 COM pointer
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  uint32_t verifiedCapabilities=0;
  uint32_t flags=0;
  uint64_t reserved64=0;
};
static_assert(sizeof(OriginalAccept)==80 &&
              std::is_trivially_copyable<OriginalAccept>::value,
              "original CreateDevice accept ABI 80");
// Host must have decoded the very SAME original DeviceBridge command head,
// not just a matching client-supplied UID, and must independently validate
// the actual x64 COM and the loaded module providing the V2 receiver.
inline bool validOffer(const OriginalOffer& o,uint32_t ownedOriginalUid,
                       uint32_t ownedX86DeviceHandle) noexcept {
  return o.magic==OfferMagic && o.version==Version &&
    o.bytes==sizeof(OriginalOffer) && !o.reserved &&
    o.originalX86DeviceHandle && o.originalX86DeviceHandle==ownedX86DeviceHandle &&
    o.originalCommandUid==ownedOriginalUid &&
    o.originalCommandUid!=UINT32_MAX &&
    o.originalCommandOrdinal!=UINT64_MAX &&
    o.sourceChallenge && o.proposedStreamId &&
    o.expectedDeviceEpoch &&
    o.clientCapabilities==ldb_m105::FullV1Capabilities &&
    o.canonicalM100Fingerprint==ldb_m105::CanonicalM100V1Fingerprint;
}
inline bool makeOffer(uint32_t exactX86DeviceHandle,uint32_t ownedOriginalUid,
                      uint64_t originalOrdinal,uint64_t freshChallenge,
                      uint32_t requestedStream,uint32_t deviceEpoch,
                      bool originalWriterMutexOwned,
                      OriginalOffer& out) noexcept {
  out={};
  if(!originalWriterMutexOwned)return false;
  out.originalX86DeviceHandle=exactX86DeviceHandle;
  out.originalCommandUid=ownedOriginalUid;
  out.originalCommandOrdinal=originalOrdinal;
  out.sourceChallenge=freshChallenge;
  out.proposedStreamId=requestedStream;
  out.expectedDeviceEpoch=deviceEpoch;
  out.clientCapabilities=ldb_m105::FullV1Capabilities;
  out.canonicalM100Fingerprint=ldb_m105::CanonicalM100V1Fingerprint;
  if(!validOffer(out,ownedOriginalUid,exactX86DeviceHandle)){
    out={};return false;
  }
  return true;
}
// Host source UID and ordinal trust comes exclusively from its currently
// owned original command. These booleans represent independently checked
// Host COM/DXVK261 V2 binding and original ordered control quiescence.
// Never create an Accept merely from a byte-matching offer.
inline bool makeAccept(const OriginalOffer& offer,
                       uint32_t ownedOriginalUid,
                       uint32_t ownedX86DeviceHandle,
                       const ldb_m105::DeviceKey& realHostKey,
                       const ldb_m105::Negotiated& negotiated,
                       bool actualHostComAndDxvkV2Verified,
                       bool priorOriginalCommandsDrained,
                       OriginalAccept& out) noexcept {
  out={};
  if(!validOffer(offer,ownedOriginalUid,ownedX86DeviceHandle) ||
     !actualHostComAndDxvkV2Verified || !priorOriginalCommandsDrained ||
     !ldb_m105::v1Ready(negotiated,
                        ldb_m105::CanonicalM100V1Fingerprint) ||
     !realHostKey.sessionNonce || !realHostKey.hostDeviceId ||
     realHostKey.streamId!=offer.proposedStreamId ||
     realHostKey.deviceEpoch!=offer.expectedDeviceEpoch)return false;
  out.originalX86DeviceHandle=offer.originalX86DeviceHandle;
  out.originalCommandUid=offer.originalCommandUid;
  out.originalCommandOrdinal=offer.originalCommandOrdinal;
  out.echoedChallenge=offer.sourceChallenge;
  out.canonicalM100Fingerprint=offer.canonicalM100Fingerprint;
  out.hostSessionNonce=realHostKey.sessionNonce;
  out.hostDeviceId=realHostKey.hostDeviceId;
  out.streamId=realHostKey.streamId;
  out.deviceEpoch=realHostKey.deviceEpoch;
  out.verifiedCapabilities=ldb_m105::FullV1Capabilities;
  return true;
}
// The Source must have received this through its authentic original
// Bridge_Response for the EXACT Offer UID; do not accept a cached, ordinary
// MUP1, or an out-of-order response as activation.
inline bool verifyAccept(const OriginalOffer& offer,
                         const OriginalAccept& response,
                         uint32_t originalResponseUid,
                         bool originalReplyDequeuedAndConfirmed,
                         ldb_m105::DeviceKey& outKey) noexcept {
  outKey={};
  if(!originalReplyDequeuedAndConfirmed ||
     !validOffer(offer,offer.originalCommandUid,
                 offer.originalX86DeviceHandle) ||
     response.magic!=AcceptMagic || response.version!=Version ||
     response.bytes!=sizeof(OriginalAccept) || response.flags ||
     response.reserved64 ||
     response.originalX86DeviceHandle!=offer.originalX86DeviceHandle ||
     response.originalCommandUid!=originalResponseUid ||
     response.originalCommandUid!=offer.originalCommandUid ||
     response.originalCommandOrdinal!=offer.originalCommandOrdinal ||
     response.echoedChallenge!=offer.sourceChallenge ||
     response.canonicalM100Fingerprint!=offer.canonicalM100Fingerprint ||
     response.verifiedCapabilities!=ldb_m105::FullV1Capabilities ||
     response.streamId!=offer.proposedStreamId ||
     response.deviceEpoch!=offer.expectedDeviceEpoch ||
     !response.hostSessionNonce || !response.hostDeviceId)
    return false;
  outKey={response.hostSessionNonce,response.streamId,
          response.deviceEpoch,response.hostDeviceId};
  return true;
}
} // namespace ldb_m105_create_device

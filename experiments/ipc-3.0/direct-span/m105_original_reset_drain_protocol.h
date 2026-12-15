// SPDX-License-Identifier: MIT
// M105 original DEVICE Reset drain control wire; staged, NOT YET connected
// to the real game's Reset handler. No new IPC queue and no M100 ABI change.
// 0xfffc is reserved for the current original DeviceBridge ordered FIFO.
// Never interpret an offer itself as evidence that S3 resources were drained.
#pragma once
#include "m105_integration_seam.h"
#include <cstdint>
#include <limits>
#include <type_traits>
namespace ldb_m105_reset {
constexpr uint16_t OriginalDrainOpcode=0xfffc;
constexpr uint32_t OfferMagic=0x35524f44u; // DOR5 little-endian
constexpr uint32_t AcceptMagic=0x35524144u; // DAR5 little-endian
constexpr uint16_t Version=1;
struct alignas(8) OriginalDrainOffer {
  uint32_t magic=OfferMagic;
  uint16_t version=Version,bytes=sizeof(OriginalDrainOffer);
  uint32_t originalX86DeviceHandle=0;
  uint32_t originalCommandUid=0;
  uint64_t originalCommandOrdinal=0;
  uint64_t sourceChallenge=0;
  uint64_t canonicalFingerprint=ldb_m105::CanonicalM100V1Fingerprint;
  uint64_t oldSessionNonce=0;
  uint64_t oldHostDeviceId=0; // opaque Host identity, never dereference
  uint32_t streamId=0;
  uint32_t oldEpoch=0;
  uint32_t nextEpoch=0;
  uint32_t reserved=0;
};
static_assert(sizeof(OriginalDrainOffer)==72 &&
  std::is_trivially_copyable<OriginalDrainOffer>::value,
  "original Reset drain offer x86/x64 wire size 72");
struct alignas(8) OriginalDrainAccept {
  uint32_t magic=AcceptMagic;
  uint16_t version=Version,bytes=sizeof(OriginalDrainAccept);
  uint32_t originalX86DeviceHandle=0;
  uint32_t originalCommandUid=0;
  uint64_t originalCommandOrdinal=0;
  uint64_t echoedChallenge=0;
  uint64_t oldSessionNonce=0;
  uint64_t oldHostDeviceId=0;
  uint64_t canonicalFingerprint=ldb_m105::CanonicalM100V1Fingerprint;
  uint32_t streamId=0;
  uint32_t oldEpoch=0;
  uint32_t nextEpoch=0;
  uint32_t reserved=0;
};
static_assert(sizeof(OriginalDrainAccept)==72 &&
  std::is_trivially_copyable<OriginalDrainAccept>::value,
  "original Reset drain accept x86/x64 wire size 72");
inline bool validOffer(const OriginalDrainOffer& o,
                       uint32_t ownedOriginalUid,
                       uint32_t exactOriginalX86Device,
                       const ldb_m105::DeviceKey& installedHostKey) noexcept {
  return o.magic==OfferMagic && o.version==Version &&
    o.bytes==sizeof(OriginalDrainOffer) && !o.reserved &&
    o.canonicalFingerprint==ldb_m105::CanonicalM100V1Fingerprint &&
    o.originalX86DeviceHandle && o.originalX86DeviceHandle==exactOriginalX86Device &&
    o.originalCommandUid==ownedOriginalUid && ownedOriginalUid!=UINT32_MAX &&
    o.originalCommandOrdinal!=UINT64_MAX && o.sourceChallenge &&
    o.oldSessionNonce && o.oldSessionNonce==installedHostKey.sessionNonce &&
    o.oldHostDeviceId && o.oldHostDeviceId==installedHostKey.hostDeviceId &&
    o.streamId && o.streamId==installedHostKey.streamId &&
    o.oldEpoch && o.oldEpoch==installedHostKey.deviceEpoch &&
    o.oldEpoch<UINT32_MAX && o.nextEpoch==o.oldEpoch+1;
}
// Called under the original x86 DeviceBridge Writer mutex AFTER its
// source authority is either truly empty OR S2 live-receipt-frozen.
// These local conditions are necessary
// but not sufficient: Host must independently check ordered FIFO loans,
// S3 ledger and all COM release callbacks BEFORE acknowledging the drain.
inline bool makeOffer(const ldb_m105::DeviceKey& installedKey,
                      uint32_t originalX86Device,
                      uint32_t ownedOriginalUid,uint64_t originalOrdinal,
                      uint64_t freshChallenge,bool originalWriterFenced,
                      bool sourceReceiptsFenced,
                      OriginalDrainOffer& out) noexcept {
  out={};
  if(!originalWriterFenced || !sourceReceiptsFenced ||
     !installedKey.deviceEpoch || installedKey.deviceEpoch==UINT32_MAX)
    return false;
  out.originalX86DeviceHandle=originalX86Device;
  out.originalCommandUid=ownedOriginalUid;
  out.originalCommandOrdinal=originalOrdinal;
  out.sourceChallenge=freshChallenge;
  out.oldSessionNonce=installedKey.sessionNonce;
  out.oldHostDeviceId=installedKey.hostDeviceId;
  out.streamId=installedKey.streamId;
  out.oldEpoch=installedKey.deviceEpoch;
  out.nextEpoch=installedKey.deviceEpoch+1;
  if(!validOffer(out,ownedOriginalUid,originalX86Device,installedKey)){
    out={};return false;
  }
  return true;
}
// The Host must call this ONLY after successfully detaching its real
// OriginalHostCreateDeviceOwner with a drained ledger, source-stop proof,
// returned PSCS loans, no S3 COM Pins/Release callbacks, and a checked
// old->new registry transition. A byte-matching offer never authorizes ACK.
inline bool makeAcceptAfterVerifiedHostDetach(
    const OriginalDrainOffer& offer,uint32_t ownedOriginalUid,
    uint32_t ownedOriginalX86Device,
    const ldb_m105::DeviceKey& installedKey,
    bool originalOrderedHeadOwned,
    bool hostVerifiedS3AndEndpointFullyDetached,
    OriginalDrainAccept& out) noexcept {
  out={};
  if(!originalOrderedHeadOwned || !hostVerifiedS3AndEndpointFullyDetached ||
     !validOffer(offer,ownedOriginalUid,ownedOriginalX86Device,installedKey))
    return false;
  out.originalX86DeviceHandle=offer.originalX86DeviceHandle;
  out.originalCommandUid=offer.originalCommandUid;
  out.originalCommandOrdinal=offer.originalCommandOrdinal;
  out.echoedChallenge=offer.sourceChallenge;
  out.oldSessionNonce=offer.oldSessionNonce;
  out.oldHostDeviceId=offer.oldHostDeviceId;
  out.streamId=offer.streamId;
  out.oldEpoch=offer.oldEpoch;
  out.nextEpoch=offer.nextEpoch;
  return true;
}
// An actual original UID-correlated Bridge_Response/S_OK must have been
// consumed. Without it, the Client MUST fail DEVICELOST and MUST NOT issue
// the normal Reset or re-enter the old epoch's Native/typed Draw path.
inline bool verifyAccept(const OriginalDrainOffer& offer,
                         const OriginalDrainAccept& ack,
                         uint32_t originalResponseUid,
                         bool originalReplyAuthenticated,
                         const ldb_m105::DeviceKey& priorInstalledKey,
                         uint32_t* nextEpochOut) noexcept {
  if(nextEpochOut)*nextEpochOut=0;
  if(!nextEpochOut || !originalReplyAuthenticated ||
     !validOffer(offer,offer.originalCommandUid,
                 offer.originalX86DeviceHandle,priorInstalledKey) ||
     ack.magic!=AcceptMagic || ack.version!=Version ||
     ack.bytes!=sizeof(OriginalDrainAccept) || ack.reserved ||
     ack.canonicalFingerprint!=ldb_m105::CanonicalM100V1Fingerprint ||
     ack.originalCommandUid!=offer.originalCommandUid ||
     originalResponseUid!=offer.originalCommandUid ||
     ack.originalX86DeviceHandle!=offer.originalX86DeviceHandle ||
     ack.originalCommandOrdinal!=offer.originalCommandOrdinal ||
     ack.echoedChallenge!=offer.sourceChallenge ||
     ack.oldSessionNonce!=offer.oldSessionNonce ||
     ack.oldHostDeviceId!=offer.oldHostDeviceId ||
     ack.streamId!=offer.streamId ||
     ack.oldEpoch!=offer.oldEpoch ||
     ack.nextEpoch!=offer.nextEpoch)
    return false;
  *nextEpochOut=ack.nextEpoch;
  return true;
}
} // namespace ldb_m105_reset

// SPDX-License-Identifier: MIT
// M105 M genuine original Client32 *NEXT* 0xfffd offer sender.
// NOT CALLED by the game and NOT automatically enabled. Only an actual
// original Source Writer after UID72 old Reset ACK+backend S_OK+local
// implicit rebuild can use this; no synthetic queue or Host ACK.
// If an offer was published, ANY refusal/timeout poisons the device.
#pragma once
#if !defined(REMIX_BRIDGE_CLIENT)
#error "M105 postreset new original offer sender is x86 Client only"
#endif
#include "m105_original_create_device_client.h"
#include <cstdint>
#include <cstring>
namespace ldb_m105_create_device {
enum class OriginalNextEpochOpen : uint8_t {
  DeniedBeforePublish=0, ArmedAfterNewHostAck=1, StopDevice=2
};
template<class OriginalBridge>
OriginalNextEpochOpen requestNextEpochOnOriginalQueue(
    uint32_t exactOriginalX86Device) {
  auto& gate=originalClientPostResetRearmGate();
  const auto old=gate.previousVerifiedKeyForReoffer();
  const uint32_t requestedEpoch=gate.expectedNextEpoch();
  // The original Reset finalizer intentionally cleared Source Runtime and
  // receipts. The prior authenticated stream may be read ONLY from the
  // prior actual 0xfffc/HostKey gate, never from bridge.conf or the wire.
  // A not-ready caller has not published a packet; decline explicitly.
  if(gate.phase()!=ldb_m105_postreset::Phase::ImplicitReady ||
     !ldb_m105_postreset::valid(old) ||
     old.source!=exactOriginalX86Device ||
     requestedEpoch==UINT32_MAX ||
     requestedEpoch!=old.epoch+1 ||
     ldb_m105_client_lifecycle::runtime().enabled ||
     ldb_m105_client_lifecycle::runtime().faulted ||
     !OriginalBridge::healthy())
    return OriginalNextEpochOpen::DeniedBeforePublish;
  uint64_t challenge=0;
  if(!originalSecureNonce(challenge)) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  OriginalOffer offer{};
  bool publishedValidOffer=false;
  {
    // Genuinely allocated original UID/ordinal, same FIFO and Writer mutex
    // as initial original CreateDevice and all subsequent ordinary commands.
    typename OriginalBridge::Command command(
       static_cast<Commands::D3D9Command>(0xfffdu),exactOriginalX86Device);
    const uint32_t uid=uint32_t(command.get_uid());
    const uint64_t ordinal=uint64_t(command.get_counter());
    const bool validPacket=makeOffer(
       exactOriginalX86Device,uid,ordinal,challenge,
       old.stream,requestedEpoch,true,offer);
    if(!validPacket || !gate.onActualOriginalOffer(
          exactOriginalX86Device,old.stream,requestedEpoch,uid,challenge)) {
      // A real command UID has already been reserved, so finish its old
      // DataQueue framing with an empty record, then terminally stop Source.
      command.send_data(uint32_t(0),nullptr);
    } else {
      command.send_data(uint32_t(sizeof(offer)),&offer);
      publishedValidOffer=OriginalBridge::healthy();
    }
  }
  if(!publishedValidOffer) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  // A *new* original 0xfffd S_FALSE is no longer a safe legacy fallback:
  // old Host S3/epoch has been irrevocably retired on the true 0xfffc.
  if(OriginalBridge::waitForCommand(
        Commands::Bridge_Response,GlobalOptions::getAckTimeout(),
        nullptr,true,offer.originalCommandUid)!=bridge_util::Result::Success) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  const HRESULT status=HRESULT(OriginalBridge::get_data());
  if(status!=S_OK) {
    OriginalBridge::pop_front();
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  void* raw=nullptr;
  const uint32_t bytes=OriginalBridge::get_data(&raw);
  OriginalAccept response{};
  const bool complete=raw && bytes==sizeof(response);
  if(complete)std::memcpy(&response,raw,sizeof(response));
  OriginalBridge::pop_front();
  ldb_m105::DeviceKey trusted{};
  if(!complete || !verifyAccept(offer,response,offer.originalCommandUid,
                                true,trusted)) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  const ldb_m105_postreset::Key newKey{
     exactOriginalX86Device,trusted.streamId,trusted.deviceEpoch,
     trusted.sessionNonce,trusted.hostDeviceId};
  if(!ldb_m105_postreset::valid(newKey) ||
     newKey.stream!=old.stream || newKey.epoch!=requestedEpoch ||
     newKey.sessionNonce==old.sessionNonce ||
     newKey.hostDeviceId==old.hostDeviceId) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  // The Host has ALREADY replied S_OK for this exact new 0xfffd UID.
  // The original Client Writer mutex is reacquired at its exact NEXT UID
  // fence; no other original Command may have slipped through between
  // new Offer ACK and source receipts.start().
  const ldb_m101_callsite::TrustedIdentity id{
      trusted.sessionNonce,exactOriginalX86Device,trusted.streamId,
      trusted.deviceEpoch,true};
  uint32_t nextUid=UINT32_MAX;
  uint64_t nextOrdinal=UINT64_MAX;
  if(!OriginalBridge::m105CommitSourceArmAtOriginalWriterFence(
       offer.originalCommandUid,nextUid,nextOrdinal,
       [&](uint32_t actualUid,uint64_t actualOrdinal) {
          return actualUid!=UINT32_MAX && actualOrdinal!=UINT64_MAX &&
             ldb_m105_client_lifecycle::arm(id,true,trusted.hostDeviceId);
       })) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  // After exact original reply and Source resource receipts are installed
  // atomically at the real Writer gate, advance the supplemental local
  // epoch gate. A failure leaves Source FAULTED (never legacy).
  if(!gate.onAuthenticatedNewHostAccept(newKey,
       offer.originalCommandUid,challenge,true)) {
    ldb_m105_client_lifecycle::poison();
    return OriginalNextEpochOpen::StopDevice;
  }
  return OriginalNextEpochOpen::ArmedAfterNewHostAck;
}
} // namespace ldb_m105_create_device

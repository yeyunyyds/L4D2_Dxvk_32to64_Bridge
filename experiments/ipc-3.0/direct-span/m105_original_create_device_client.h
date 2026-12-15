// SPDX-License-Identifier: MIT
// Real x86 original DeviceBridge CreateDevice -> original UID reply lane.
// Experimental, NEVER called by default. A lost/ambiguous Host ACK means
// stop the entire source device; no unsafe legacy fallback after publish.
#pragma once
#if !defined(REMIX_BRIDGE_CLIENT)
#error "M105 original CreateDevice offer sender is Client-only"
#endif
#include "m105_original_create_device_protocol.h"
#include "m105_original_reset_drain_protocol.h"
#include "m105_original_client_resource_callsites.h"
#include <Windows.h>
#include <atomic>
#include <cstdint>
#include <cstring>
namespace ldb_m105_create_device {
enum class SourceOpen : uint8_t {
  Disabled=0,LegacyHostDeclined=1,Armed=2,StopUncertain=3
};
// Deliberately NO config/environment autostart. M must explicitly call this
// after integrating its authenticated opt-in policy into the original game.
// One atomic (epoch,stream), not two independently observable settings.
// Only M's existing opt-in config validation may call this API.
// 0 means no experiment; no default-on mode, no env-driven activation.
inline std::atomic<uint64_t>& externallyAuthorizedForOneCreate() {
  static std::atomic<uint64_t> requested{0};
  return requested;
}
// Prevent a second CreateDevice from stealing the single-stream opt-in
// while the first original Host handshake is still pending. Default false;
// only the explicit bridge.conf option may spend this one-shot permission.
inline std::atomic<bool>& originalGameCreateAttempted() {
  static std::atomic<bool> once{false};
  return once;
}
inline void authorizeOneOriginalCreate(uint32_t streamId,
                                      uint32_t epoch) noexcept {
  const uint64_t packed=(streamId && epoch)?
      (uint64_t(epoch)<<32)|uint64_t(streamId):0;
  externallyAuthorizedForOneCreate().store(packed,std::memory_order_release);
}
inline bool originalSecureNonce(uint64_t& out)noexcept {
  out=0;
  auto* lib=GetModuleHandleW(L"advapi32.dll");
  if(!lib)lib=LoadLibraryW(L"advapi32.dll");
  if(!lib)return false;
  using RtlGenRandom=BOOLEAN (WINAPI*)(void*,ULONG);
  auto* gen=reinterpret_cast<RtlGenRandom>(
         GetProcAddress(lib,"SystemFunction036"));
  return gen && gen(&out,ULONG(sizeof(out))) && out!=0;
}
template<class OriginalBridge>
SourceOpen requestOnOriginalQueue(uint32_t exactOriginalX86Device) {
  const uint64_t request=externallyAuthorizedForOneCreate().exchange(
       0,std::memory_order_acq_rel);
  if(!request)return SourceOpen::Disabled;
  const uint32_t proposedStreamId=uint32_t(request);
  const uint32_t proposedEpoch=uint32_t(request>>32);
  if(!exactOriginalX86Device || !proposedStreamId || !proposedEpoch ||
     ldb_m105_client_lifecycle::runtime().enabled)
    return SourceOpen::StopUncertain;
  uint64_t challenge=0;
  if(!originalSecureNonce(challenge))return SourceOpen::StopUncertain;
  OriginalOffer offer{};
  {
    typename OriginalBridge::Command command(
      static_cast<Commands::D3D9Command>(0xfffdu),
      exactOriginalX86Device);
    if(!makeOffer(exactOriginalX86Device,uint32_t(command.get_uid()),
                  uint64_t(command.get_counter()),challenge,
                  proposedStreamId,proposedEpoch,true,offer)) {
      // A Command object has already reserved an original UID. Fail closed:
      // it must NOT accidentally send an unverified empty Hello.
      // Consume this same original command's DataQueue framing even if
      // UID/counter exhaustion prevents a valid offer. The caller still
      // reports DEVICELOST, not a fallthrough to legacy.
      command.send_data(uint32_t(0),nullptr);
      ldb_m105_client_lifecycle::poison();
      return SourceOpen::StopUncertain;
    }
    command.send_data(uint32_t(sizeof(offer)),&offer);
  }
  const auto reply=OriginalBridge::waitForCommand(
     Commands::Bridge_Response,GlobalOptions::getAckTimeout(),
     nullptr,true,offer.originalCommandUid);
  if(reply!=bridge_util::Result::Success){
    ldb_m105_client_lifecycle::poison();
    return SourceOpen::StopUncertain;
  }
  const HRESULT status=HRESULT(OriginalBridge::get_data());
  if(status==S_FALSE){
    // Host declined BEFORE installation, and original UID response confirms
    // that the original queue processed the offer. Legacy is still safe.
    OriginalBridge::pop_front();
    return SourceOpen::LegacyHostDeclined;
  }
  if(status!=S_OK){
    OriginalBridge::pop_front();
    ldb_m105_client_lifecycle::poison();
    return SourceOpen::StopUncertain;
  }
  void* payload=nullptr;
  const uint32_t bytes=OriginalBridge::get_data(&payload);
  OriginalAccept accept{};
  const bool decoded=payload && bytes==sizeof(accept);
  if(decoded)std::memcpy(&accept,payload,sizeof(accept));
  OriginalBridge::pop_front();
  ldb_m105::DeviceKey trusted{};
  if(!decoded || !verifyAccept(offer,accept,offer.originalCommandUid,
                               true,trusted)) {
    ldb_m105_client_lifecycle::poison();
    return SourceOpen::StopUncertain;
  }
  const ldb_m101_callsite::TrustedIdentity source{
       trusted.sessionNonce,exactOriginalX86Device,trusted.streamId,
       trusted.deviceEpoch,true};
  // This requires the genuine original Writer's NEXT cursor and commits
  // M's existing Source arm BEFORE releasing the same Writer mutex.
  // No other original Command may interleave since this exact Offer;
  // if it did, the source device is poisoned rather than retrospectively
  // treating native legacy commands as typed resource receipts.
  uint32_t sourceNextUid=UINT32_MAX;
  uint64_t sourceNextOrdinal=UINT64_MAX;
  if(!OriginalBridge::m105CommitSourceArmAtOriginalWriterFence(
       offer.originalCommandUid,sourceNextUid,sourceNextOrdinal,
       [&](uint32_t actualUid,uint64_t actualOrdinal) {
         return actualUid!=UINT32_MAX && actualOrdinal!=UINT64_MAX &&
             ldb_m105_client_lifecycle::arm(
                 source,true,trusted.hostDeviceId);
       })) {
    ldb_m105_client_lifecycle::poison();
    return SourceOpen::StopUncertain;
  }
  return SourceOpen::Armed;
}
// The real Reset/ResetEx handler will call this only after an explicit
// authenticated original game session was armed. The function is prepared
// but NOT yet connected to the game Reset callsite; Host currently refuses
// any drain without independently verified PSCS loan/source-stop proof.
enum class OriginalResetOpen:uint8_t {
  LegacyOrUnrelated=0,OldEpochDrained=1,StopDevice=2
};
template<class OriginalBridge>
OriginalResetOpen requestResetDrainOnOriginalQueue(
    uint32_t exactOriginalX86Device) {
  auto& source=ldb_m105_client_lifecycle::runtime();
  if(!exactOriginalX86Device || !source.enabled ||
     source.identity.sourceDeviceIdentity!=exactOriginalX86Device)
    return OriginalResetOpen::LegacyOrUnrelated;
  if(source.faulted)return OriginalResetOpen::StopDevice;
  ldb_m105::DeviceKey oldHostKey{};
  if(!ldb_m105_client_lifecycle::installedHostDeviceKey(oldHostKey)) {
    ldb_m105_client_lifecycle::poison();return OriginalResetOpen::StopDevice;
  }
  uint64_t challenge=0;
  if(!originalSecureNonce(challenge)) {
    ldb_m105_client_lifecycle::poison();return OriginalResetOpen::StopDevice;
  }
  uint32_t reservedUid=UINT32_MAX;
  uint64_t priorOrdinal=UINT64_MAX;
  if(!OriginalBridge::m105SealOriginalWriterForReset(
      uint64_t(exactOriginalX86Device),reservedUid,priorOrdinal,
      [&](){
        // The genuine Writer mutex and all four publisher admissions
        // are fenced together. Pending Retire tombstones fail closed.
        if(source.receipts.quiescent())return true;
        return source.receipts.freezeForHostEpochRevocation(
            source.identity,true,true);
      })) {
    ldb_m105_client_lifecycle::poison();return OriginalResetOpen::StopDevice;
  }
  ldb_m105_reset::OriginalDrainOffer offer{};
  bool validOfferReady=false;
  {
    // Command owns the SAME original Writer mutex; the post-seal
    // constructor admits exactly this one 0xfffc command UID, then blocks
    // all later Native/typed publication until successful original ACK.
    typename OriginalBridge::Command command(
        static_cast<Commands::D3D9Command>(
            ldb_m105_reset::OriginalDrainOpcode),
        exactOriginalX86Device);
    validOfferReady=OriginalBridge::healthy() &&
        uint32_t(command.get_uid())==reservedUid &&
        // C53 increments s_cmdCounter in Command::~Command, after this
        // body finishes. Inside the command it MUST still equal the
        // original writer-fence snapshot (including frame-local zero).
        uint64_t(command.get_counter())==priorOrdinal &&
        ldb_m105_reset::makeOffer(oldHostKey,exactOriginalX86Device,
            reservedUid,uint64_t(command.get_counter()),challenge,
            true,source.receipts.quiescent() ||
                source.receipts.resetFrozen(),offer);
    if(validOfferReady) {
      command.send_data(uint32_t(sizeof(offer)),&offer);
      validOfferReady=OriginalBridge::healthy() &&
          OriginalBridge::m105StampOriginalStopInsideCommand(
              uint64_t(exactOriginalX86Device),reservedUid,
              priorOrdinal,challenge,oldHostKey.sessionNonce,
              oldHostKey.deviceEpoch);
    } else
      command.send_data(uint32_t(0),nullptr);
  }
  if(!validOfferReady) {
    ldb_m105_client_lifecycle::poison();
    return OriginalResetOpen::StopDevice;
  }
  if(OriginalBridge::waitForCommand(
       Commands::Bridge_Response,GlobalOptions::getAckTimeout(),
       nullptr,true,reservedUid)!=bridge_util::Result::Success) {
    ldb_m105_client_lifecycle::poison();
    return OriginalResetOpen::StopDevice;
  }
  const HRESULT status=HRESULT(OriginalBridge::get_data());
  if(status!=S_OK) {
    // S_FALSE means Host still lacks a real source-stop/UploadPool drain.
    // NEVER replay old Reset or reopen this original Writer on refusal.
    OriginalBridge::pop_front();
    ldb_m105_client_lifecycle::poison();
    return OriginalResetOpen::StopDevice;
  }
  void* raw=nullptr;
  const uint32_t bytes=OriginalBridge::get_data(&raw);
  ldb_m105_reset::OriginalDrainAccept ack{};
  const bool decoded=raw && bytes==sizeof(ack);
  if(decoded)std::memcpy(&ack,raw,sizeof(ack));
  OriginalBridge::pop_front();
  uint32_t nextEpoch=0;
  if(!decoded || !ldb_m105_reset::verifyAccept(
      offer,ack,reservedUid,true,oldHostKey,&nextEpoch) ||
      nextEpoch!=oldHostKey.deviceEpoch+1 ||
      !OriginalBridge::m105FinishOriginalResetAfterAck(
          uint64_t(exactOriginalX86Device),reservedUid,true,
          [&](){
            return ldb_m105_client_lifecycle::
                originalResetHostEpochRevokedAfterAck();
          })) {
    ldb_m105_client_lifecycle::poison();
    return OriginalResetOpen::StopDevice;
  }
  // All old V2 commands and Host S3 identity have been retired. When
  // source VB/IB/Tex were live they stay S2-Frozen/HostRevoked until the
  // actual original backend Reset S_OK. Writer is BackendResetOnly.
  return OriginalResetOpen::OldEpochDrained;
  return OriginalResetOpen::StopDevice;
}
} // namespace ldb_m105_create_device

// SPDX-License-Identifier: MIT
// Real x86 original DeviceBridge CreateDevice -> original UID reply lane.
// Experimental, NEVER called by default. A lost/ambiguous Host ACK means
// stop the entire source device; no unsafe legacy fallback after publish.
#pragma once
#if !defined(REMIX_BRIDGE_CLIENT)
#error "M105 original CreateDevice offer sender is Client-only"
#endif
#include "m105_original_create_device_protocol.h"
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
inline std::atomic<bool>& externallyAuthorizedForOneCreate() {
  static std::atomic<bool> requested{false};
  return requested;
}
inline void authorizeOneOriginalCreate(bool allow) noexcept {
  externallyAuthorizedForOneCreate().store(allow,std::memory_order_release);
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
SourceOpen requestOnOriginalQueue(uint32_t exactOriginalX86Device,
                                   uint32_t proposedStreamId,
                                   uint32_t proposedEpoch) {
  if(!externallyAuthorizedForOneCreate().exchange(
        false,std::memory_order_acq_rel))return SourceOpen::Disabled;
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
  if(!ldb_m105_client_lifecycle::arm(source,true)){
    ldb_m105_client_lifecycle::poison();
    return SourceOpen::StopUncertain;
  }
  return SourceOpen::Armed;
}
} // namespace ldb_m105_create_device

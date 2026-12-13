// SPDX-License-Identifier: MIT
// M105 opt-in production Host original ordered queue HEAD -> verified S3
// ResourceApi -> official DXVK261 V2. One borrowed original UploadPool span.
// This is a runtime attach point, NOT automatic resource/device negotiation.
// The current game does NOT install an Endpoint, so it cannot publish M100.
#pragma once
#if !defined(_WIN64)
#error "M105 ordered original Host V2 runtime is x64-only"
#endif
#include "m105_host_original_queue_dxvk_dispatch.h"
#include "m105_host_source_lifecycle_receipts.h"
#include <atomic>
namespace ldb_m105_host_runtime {
struct Endpoint {
  ldb_m105::DeviceKey trusted{};
  ldb_m105::Negotiated negotiated{};
  ldb_m105::HostDxvkV2* receiver=nullptr;
  ldb_m105::ResourceApi verifiedS3{};
  ldb_m105_host_lifecycle::Ledger<4096>* lifecycle=nullptr;
  uint64_t accepted=0;
  uint64_t rejected=0;
  bool ready()const noexcept {
    const auto& d=trusted;
    return receiver && receiver->exportedReceiver && receiver->actualDevice &&
      receiver->actualDxvkD3D9Module && verifiedS3.onRegister &&
      verifiedS3.onRetire && verifiedS3.verifyOriginalUid &&
      verifiedS3.resolveAndPin && verifiedS3.releasePin &&
      lifecycle && lifecycle->matches(d,verifiedS3) && d.sessionNonce && d.streamId && d.deviceEpoch &&
      d.hostDeviceId &&
      receiver->deviceIdentity.sessionNonce==d.sessionNonce &&
      receiver->deviceIdentity.streamId==d.streamId &&
      receiver->deviceIdentity.deviceEpoch==d.deviceEpoch &&
      receiver->deviceIdentity.hostDeviceId==d.hostDeviceId &&
      ldb_m105::v1Ready(negotiated,ldb_m105::CanonicalM100V1Fingerprint);
  }
};
// Exactly one authenticated original stream in the first experimental gate.
// Other streams MUST stay legacy BEFORE publishing any M100 marker.
// Caller must drain the original queue and stop Client publication before
// unregistering, resetting, or destroying the Endpoint/HostDxvkV2/Registry.
inline std::atomic<Endpoint*>& active() {
  static std::atomic<Endpoint*> attached{nullptr};
  return attached;
}
inline bool install(Endpoint* endpoint) noexcept {
  if(!endpoint || !endpoint->ready())return false;
  Endpoint* empty=nullptr;
  return active().compare_exchange_strong(empty,endpoint,
      std::memory_order_acq_rel,std::memory_order_acquire);
}
inline bool uninstall(Endpoint* endpoint) noexcept {
  if(!endpoint)return false;
  // Ownership/lifetime barrier MUST have happened before calling uninstall.
  return active().compare_exchange_strong(endpoint,nullptr,
      std::memory_order_acq_rel,std::memory_order_acquire);
}
// Called by M's ACTUAL ordered Host device-create/negotiation path only.
// No guessing an HMODULE from a name and no auto-enable from an environment
// variable: the caller supplies the verified module from the real device.
// ResourceApi must already be backed by the exact S3 Host registry/device.
// All arguments and their lifetimes are Host-local x64, never shared pointers.
inline bool attachVerifiedGameDevice(
    Endpoint& endpoint,ldb_m105::HostDxvkV2& hostReceiver,
    const ldb_m105::DeviceKey& identity,IDirect3DDevice9* actualDevice,
    HMODULE actualDxvkModule,const ldb_m105::ResourceApi& s3Api,
    ldb_m105_host_lifecycle::Ledger<4096>& originalLifecycle,
    const ldb_m105::Negotiated& agreed) {
  if(!actualDevice || !actualDxvkModule ||
     !s3Api.onRegister || !s3Api.onRetire || !s3Api.verifyOriginalUid ||
     !s3Api.resolveAndPin || !s3Api.releasePin ||
     !originalLifecycle.matches(identity,s3Api) ||
     !ldb_m105::v1Ready(agreed,ldb_m105::CanonicalM100V1Fingerprint) ||
     active().load(std::memory_order_acquire)!=nullptr)
    return false;
  // The exported V2 receiver must be queried from the SAME DXVK module
  // that owns the real game COM device. M owns this attestation.
  if(!hostReceiver.bind(identity,actualDevice,actualDxvkModule))
    return false;
  endpoint.trusted=identity;endpoint.negotiated=agreed;
  endpoint.receiver=&hostReceiver;endpoint.verifiedS3=s3Api;
  endpoint.lifecycle=&originalLifecycle;
  return endpoint.ready() && install(&endpoint);
}
inline bool detachVerifiedGameDevice(Endpoint& endpoint) noexcept {
  // The original queue and in-flight V2 consumers MUST be quiescent here;
  // a failed compare-exchange leaves registry/device lifetimes unchanged.
  if(!uninstall(&endpoint))return false;
  endpoint.receiver=nullptr;endpoint.verifiedS3={};
  endpoint.lifecycle=nullptr;
  endpoint.trusted={};endpoint.negotiated={};
  return true;
}
// Called ONLY if the original DeviceBridge reader already owns and recognized
// a 0xfffe M100 queue head. This never peeks ahead or scans the M100 body.
// Anything other than full DXVK V2 Accepted becomes a terminal original queue
// fault. A partially executed block is NEVER retried through Host scalar.
template<class DeviceBridge>
bool consumeOriginalHead() {
  if(!DeviceBridge::m105OriginalHeadReady())return false;
  auto* e=active().load(std::memory_order_acquire);
  if(!e || !e->ready()) {
    // Unknown/unnegotiated marker is not a legacy D3D9 opcode. Give the
    // original reader ownership path one reject to poison and wake waiters.
    (void)DeviceBridge::m105ReadOriginalDirect(0,0,0,
       [](const ldb_m105_provenance::Borrowed&) {return false;});
    return false;
  }
  const auto state=DeviceBridge::m105ReadOriginalDirect(
      e->trusted.sessionNonce,e->trusted.streamId,e->trusted.deviceEpoch,
      [&](const ldb_m105_provenance::Borrowed& borrowed) {
        const auto result=ldb_m105::submitOriginalBorrowedToRealDxvkV2(
          *e->receiver,e->trusted,borrowed,e->verifiedS3,e->negotiated);
        if(result!=ldb_m100::Delivery::Accepted) {
          ++e->rejected;
          return false;
        }
        ++e->accepted;
        return true;
      });
  return state==bridge_util::Result::Success;
}
} // namespace ldb_m105_host_runtime

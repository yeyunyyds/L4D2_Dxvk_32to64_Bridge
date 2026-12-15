// SPDX-License-Identifier: MIT
// Opt-in real Host server/main.cpp Create/Destroy callsite adapter. The
// actual Host resource handler invokes this after its COM Create succeeds.
// This adapter NEVER assumes currentUID is an original logical ordinal.
// The original queue's authenticated UID->ordinal oracle is mandatory.
// Until M installs a verified V2 Endpoint, the authentic reply channel AND
// the original ordinal oracle, every call returns LegacyUnarmed.
#pragma once
#include "m105_host_ordered_v2_runtime.h"
#include "m105_original_control_uid_witness.h"
#include <cstdint>
namespace ldb_m105_host_runtime {
enum class OriginalLifetimeResult:uint8_t {
  LegacyUnarmed=0,ExtendedReceiptSent=1,StopNoReplay=2
};
using OriginalOrdinalFn=bool(*)(void*,const ldb_m105::DeviceKey&,
                               uint32_t originalUid,uint64_t* ordinal);
struct OriginalLifecycleIngress {
  void* context=nullptr;
  OriginalOrdinalFn originalUidOrdinal=nullptr;
  ldb_m105_control::OriginalOrderedWitness* observedOriginalUid=nullptr;
  uint32_t originalX86DeviceHandle=0; // original GET_RES handle, not Host COM identity
  Endpoint* exactEndpoint=nullptr;
  bool sourceConsumesExtendedReply=false;
};
// Installation is an EXPLICIT Host registration, not inferred from env vars.
// M MUST verify the x86 Client already consumes authenticated 64B receipts on
// the original Bridge_Response lane and is currently negotiating M100 V1.
// The returned bool only establishes local readiness; it does not send a
// handshake or enable x86 publishing by itself.
inline OriginalLifecycleIngress& ingress() {
  static OriginalLifecycleIngress bound{};
  return bound;
}
inline bool installOriginalLifecycleIngress(
    Endpoint* e,uint32_t originalX86DeviceHandle,
    ldb_m105_control::OriginalOrderedWitness* observedOriginalUid,
    bool originalClientReceiptConsumerAuthenticated) {
  if(!e || !e->ready() || active().load(std::memory_order_acquire)!=e ||
     ingress().exactEndpoint || !originalX86DeviceHandle ||
     !observedOriginalUid ||
     !observedOriginalUid->matches(e->trusted) ||
     observedOriginalUid->sourceDeviceHandle()!=originalX86DeviceHandle ||
     !originalClientReceiptConsumerAuthenticated)return false;
  ingress()={observedOriginalUid,
      &ldb_m105_control::OriginalOrderedWitness::lookup,
      observedOriginalUid,originalX86DeviceHandle,e,true};return true;
}
inline bool uninstallOriginalLifecycleIngress(Endpoint* e) {
  // Caller MUST disable x86 publication and drain original FIFO before
  // calling; ingress/Endpoint/Registry lifetimes cannot race a handler.
  if(!e || ingress().exactEndpoint!=e)return false;
  ingress()={};return true;
}
inline bool admitted(const Endpoint* e) {
  return e && ingress().exactEndpoint==e &&
    ingress().sourceConsumesExtendedReply && ingress().originalUidOrdinal &&
    ingress().observedOriginalUid &&
    ingress().observedOriginalUid->matches(e->trusted) && e->ready() && e->lifecycle &&
    e->lifecycle->matches(e->trusted,e->verifiedS3);
}
// The source appended this 32-byte proof within the SAME original
// DeviceBridge::Command before its destructor published the old command.
// Host reads it only after the genuine ordered head and original UID were
// already consumed. It is deliberately not a second IPC channel.
// Resource command hint extension is per authenticated original x86
// device, NOT global to all devices sharing the same Host Bridge process.
// A legacy Create from another original device carries no trailing blob.
inline bool originalCreateHintRequired(uint32_t originalX86DeviceHandle) {
  auto* e=active().load(std::memory_order_acquire);
  return originalX86DeviceHandle &&
         ingress().originalX86DeviceHandle==originalX86DeviceHandle &&
         admitted(e);
}
// Original Destroy carries a resource handle, NOT the source device handle.
// Only sources with confirmed Host S3 lifecycle ownership may carry the
// extended Retire hint. A pre-arm legacy object retains its old Destroy.
inline bool originalRetireHintRequired(uint32_t originalResourceId) {
  auto* e=active().load(std::memory_order_acquire);
  if(!originalResourceId || !admitted(e))return false;
  ldb_m100::ResourceToken activeToken{};
  return e->lifecycle->current(e->trusted,originalResourceId,&activeToken);
}
inline bool observeOriginalControlHint(
    uint32_t currentOriginalUid,uint32_t originalSourceResourceId,
    ldb_m100::Kind kind,ldb_m105_control::Event event,
    const void* originalDataQueue,size_t originalBytes) {
  auto* e=active().load(std::memory_order_acquire);
  if(!admitted(e))return false;
  return ingress().observedOriginalUid->observe(
      e->trusted,currentOriginalUid,originalSourceResourceId,
      kind,event,originalDataQueue,originalBytes);
}
inline OriginalLifetimeResult onOriginalCreated(
    uint64_t originalHostDeviceHandle,uint32_t sourceId,
    ldb_m100::Kind kind,void* actualHostCom,uint32_t originalUid) {
  auto* e=active().load(std::memory_order_acquire);
  if(!e || !ingress().exactEndpoint ||
     originalHostDeviceHandle!=ingress().originalX86DeviceHandle)
    // Original Client wrapper ID is independent of trusted Host-local
    // COM device registration identity; never compare those namespaces.

    return OriginalLifetimeResult::LegacyUnarmed;
  if(!admitted(e) || !sourceId || !actualHostCom)
    return OriginalLifetimeResult::StopNoReplay;
  uint64_t ordinal=0;
  if(!ingress().originalUidOrdinal(
       ingress().context,e->trusted,originalUid,&ordinal) ||
     !e->verifiedS3.verifyOriginalUid ||
     !e->verifiedS3.verifyOriginalUid(e->verifiedS3.context,e->trusted,
                                      ordinal,originalUid))
    return OriginalLifetimeResult::StopNoReplay;
  // Successful created() means external original reply callback explicitly
  // reported authenticated source receipt completion. It MUST NOT merely
  // return true on writing a command to a queue.
  return e->lifecycle->created(e->trusted,sourceId,kind,actualHostCom,
                               ordinal,originalUid)
    ? OriginalLifetimeResult::ExtendedReceiptSent
    : OriginalLifetimeResult::StopNoReplay;
}
inline OriginalLifetimeResult onOriginalRetired(
    uint32_t sourceId,uint32_t originalUid) {
  auto* e=active().load(std::memory_order_acquire);
  if(!e || !ingress().exactEndpoint)
    return OriginalLifetimeResult::LegacyUnarmed;
  if(!admitted(e)||!sourceId)
    return OriginalLifetimeResult::StopNoReplay;
  ldb_m100::ResourceToken token{};
  if(!e->lifecycle->current(e->trusted,sourceId,&token))
    return OriginalLifetimeResult::LegacyUnarmed;
  uint64_t ordinal=0;
  if(!ingress().originalUidOrdinal(
      ingress().context,e->trusted,originalUid,&ordinal) ||
     !e->verifiedS3.verifyOriginalUid ||
     !e->verifiedS3.verifyOriginalUid(e->verifiedS3.context,e->trusted,
                                     ordinal,originalUid))
    return OriginalLifetimeResult::StopNoReplay;
  // This happens BEFORE the original safeDestroy(COM) loop, removing S3
  // ownership. A rejected retire must not proceed with an unsafe Release.
  return e->lifecycle->retired(e->trusted,sourceId,ordinal,originalUid)
    ? OriginalLifetimeResult::ExtendedReceiptSent
    : OriginalLifetimeResult::StopNoReplay;
}
inline bool originalResetMustStop(uint32_t originalX86DeviceHandle) {
  // One experimental device must not block Reset on unrelated legacy
  // devices. Exact authenticated source device ownership is mandatory.
  auto* e=active().load(std::memory_order_acquire);
  return originalX86DeviceHandle &&
    ingress().originalX86DeviceHandle==originalX86DeviceHandle &&
    e && ingress().exactEndpoint==e;
}
} // namespace ldb_m105_host_runtime

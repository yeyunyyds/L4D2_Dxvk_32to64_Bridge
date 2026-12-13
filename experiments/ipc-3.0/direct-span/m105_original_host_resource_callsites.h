// SPDX-License-Identifier: MIT
// Opt-in real Host server/main.cpp Create/Destroy callsite adapter. The
// actual Host resource handler invokes this after its COM Create succeeds.
// This adapter NEVER assumes currentUID is an original logical ordinal.
// The original queue's authenticated UID->ordinal oracle is mandatory.
// Until M installs a verified V2 Endpoint, the authentic reply channel AND
// the original ordinal oracle, every call returns LegacyUnarmed.
#pragma once
#include "m105_host_ordered_v2_runtime.h"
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
    void* context,OriginalOrdinalFn ordinal,
    bool originalClientReceiptConsumerAuthenticated) {
  if(!e || !e->ready() || active().load(std::memory_order_acquire)!=e ||
     ingress().exactEndpoint || !originalX86DeviceHandle || !ordinal ||
     !originalClientReceiptConsumerAuthenticated)return false;
  ingress()={context,ordinal,originalX86DeviceHandle,e,true};return true;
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
    e->ready() && e->lifecycle &&
    e->lifecycle->matches(e->trusted,e->verifiedS3);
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
inline bool originalResetMustStop() {
  // Actual epoch migration + original queue drain must be installed before
  // Reset is allowed on an enabled original M105 stream.
  auto* e=active().load(std::memory_order_acquire);
  return e && ingress().exactEndpoint==e;
}
} // namespace ldb_m105_host_runtime

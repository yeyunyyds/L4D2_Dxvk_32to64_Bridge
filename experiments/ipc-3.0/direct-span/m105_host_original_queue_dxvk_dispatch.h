// SPDX-License-Identifier: MIT
// M105 Host-local adapter for the REAL already-owned original PSCS UploadPool
// loan: no second CAS, queue, credit or opcode scan. Original Host DeviceBridge
// must call this only inside m105ReadOriginalDirect's synchronous callback,
// BEFORE m105FinishOriginal returns the original pool lease.
// Experimental x64-only, no game default installation.
#pragma once
#if !defined(_WIN64)
#error "M105 old original PSCS queue to DXVK receiver is x64 Host-only"
#endif
#include "m105_host_dxvk_v2_adapter.h"
#include "m105_pscs_original_uid_receipt.h"
#include <cstdint>
#include <cstring>
namespace ldb_m105 {
struct OriginalUidReceiverScope {
  const ldb_m105_provenance::Borrowed* source=nullptr;
  DeviceKey key{};
  ResourceApi backed{}; // S3 actual verified COM ResourceApi, no snapshot.

  static bool same(const DeviceKey& a,const DeviceKey& b) noexcept {
    return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
           a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
  }
  static bool onRegister(void* ctx,const DeviceKey& d,
                          const ldb_m100::ResourceToken& t,void* com) {
    auto* s=static_cast<OriginalUidReceiverScope*>(ctx);
    return s && same(s->key,d) && s->backed.onRegister &&
           s->backed.onRegister(s->backed.context,d,t,com);
  }
  static bool onRetire(void* ctx,const DeviceKey& d,
                       const ldb_m100::ResourceToken& t) {
    auto* s=static_cast<OriginalUidReceiverScope*>(ctx);
    return s && same(s->key,d) && s->backed.onRetire &&
           s->backed.onRetire(s->backed.context,d,t);
  }
  static bool onPin(void* ctx,const DeviceKey& d,
                    const ldb_m100::ResourceToken& t,PinnedResource* out) {
    auto* s=static_cast<OriginalUidReceiverScope*>(ctx);
    return s && same(s->key,d) && s->backed.resolveAndPin &&
           s->backed.resolveAndPin(s->backed.context,d,t,out);
  }
  static void release(void* ctx,const DeviceKey& d,PinnedResource* out) {
    auto* s=static_cast<OriginalUidReceiverScope*>(ctx);
    if(s && same(s->key,d) && s->backed.releasePin)
      s->backed.releasePin(s->backed.context,d,out);
  }
  // The only per-record UID test: inside DXVK V2, after its single
  // authoritative bounded decode and before ANY COM Pin/Set*/Draw.
  // Reads 4B per UID from original PSCS *same UploadPool lease* only;
  // absolutely no Host M100 body parsing or second untrusted UID stream.
  static bool authority(void* ctx,const DeviceKey& d,
                        uint64_t ordinal,uint32_t uid) {
    auto* s=static_cast<OriginalUidReceiverScope*>(ctx);
    return s && s->source && same(s->key,d) &&
      ldb_m105_provenance::originalUid(*s->source,ordinal,uid);
  }
  ResourceApi scoped() noexcept {
    ResourceApi r{};
    r.context=this;r.onRegister=&onRegister;r.onRetire=&onRetire;
    r.resolveAndPin=&onPin;r.releasePin=&release;
    r.verifyOriginalUid=&authority;
    return r;
  }
};
inline ldb_m100::Delivery submitOriginalBorrowedToRealDxvkV2(
    HostDxvkV2& actualHost,
    const DeviceKey& trustedDevice,
    const ldb_m105_provenance::Borrowed& originalBorrowed,
    const ResourceApi& verifiedHostResources,
    const Negotiated& originalNegotiation) {
  using ldb_m100::BlockHeader;
  using ldb_m100::Delivery;
  // An actual original MessageQueue::m105BorrowOriginal already checked
  // one original lease, ordered queue head, physical pages and generation.
  // This checks Host's local device, the unmodified M100 header and exact
  // capability handshake. It does not invent an independent slot/CAS.
  if(!v1Ready(originalNegotiation,CanonicalM100V1Fingerprint) ||
     !originalBorrowed.block || !originalBorrowed.originalUidBytes ||
     originalBorrowed.blockBytes<sizeof(BlockHeader) ||
     originalBorrowed.blockBytes>ldb_m100::MaxBlockBytes ||
     originalBorrowed.origin.uidCount==0 ||
     originalBorrowed.origin.uidCount>ldb_m100::MaxRecords ||
     originalBorrowed.origin.sessionNonce!=trustedDevice.sessionNonce ||
     originalBorrowed.origin.streamId!=trustedDevice.streamId ||
     originalBorrowed.origin.deviceEpoch!=trustedDevice.deviceEpoch ||
     !trustedDevice.hostDeviceId || !verifiedHostResources.resolveAndPin ||
     !verifiedHostResources.releasePin)
    return Delivery::PreflightRejectedNoEffects;
  BlockHeader h{};
  std::memcpy(&h,originalBorrowed.block,sizeof(h));
  if(h.magic!=ldb_m100::Magic || h.abi!=ldb_m100::Abi ||
     h.headerBytes!=sizeof(h) ||
     h.sessionNonce!=trustedDevice.sessionNonce ||
     h.streamId!=trustedDevice.streamId ||
     h.deviceEpoch!=trustedDevice.deviceEpoch ||
     h.recordCount!=originalBorrowed.origin.uidCount ||
     h.leaseId!=originalBorrowed.origin.leaseId ||
     h.firstSequence!=originalBorrowed.origin.firstSequence ||
     h.blockSequence!=originalBorrowed.origin.blockSequence ||
     h.reservedCapacity>originalBorrowed.grantedCapacity ||
     h.requiredCaps!=ldb_m100::SupportedCapabilities ||
     h.flags!=ldb_m100::FlagAsyncNoReply || h.replyCount!=0)
    return Delivery::PreflightRejectedNoEffects;
  OriginalUidReceiverScope scope{};
  scope.source=&originalBorrowed;scope.key=trustedDevice;
  scope.backed=verifiedHostResources;
  const auto api=scope.scoped();
  // DO NOT return the original PSCS loan until this synchronous submit ends.
  // CPU Pin return is NOT GPU completion; DXVK retains GPU references.
  return HostDxvkV2::consume(&actualHost,trustedDevice,
       originalBorrowed.block,originalBorrowed.blockBytes,h,api);
}
} // namespace ldb_m105

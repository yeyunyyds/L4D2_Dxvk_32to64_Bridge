// SPDX-License-Identifier: MIT
// S2 M101 original-source ingress, compiled against M's pinned M105 seam.
// This is a client-side adapter to the EXISTING PSCS allocator, not a new queue.
// Default OFF. Caller must hold the original ordered writer lock throughout.
#pragma once
#include "m101_win32_pscs_adapter.h"
#include "m105_integration_seam.h"
#include <cstdint>
#include <cstddef>
#include <limits>
namespace ldb_m101 {
struct OriginalSourceCallbacks {
  void* context=nullptr;
  // Original writer's lock proof, not another lock. Must remain true until publish.
  bool (*originalLockHeld)(void*)=nullptr;
  // Existing source's authoritative ordinal->UID mapping; must not create UIDs.
  bool (*verifyOriginalUid)(void*,const ldb_m105::DeviceKey&,
                            uint64_t ordinal,uint32_t uid)=nullptr;
  // Original allocator's cancel/credit refund; must run ONLY for Reserved slot.
  bool (*cancelOriginal)(void*,const ldb_m105::OriginalPscsGrant&,
                         ExistingPscsLease&)=nullptr;
  // Wake the original PSCS ordered consumer AFTER a successful release publish.
  void (*wakeOriginalReader)(void*,const ldb_m105::OriginalPscsGrant&)=nullptr;
};
inline bool sameDevice(const ldb_m105::DeviceKey& a,
                       const ldb_m105::DeviceKey& b) {
  return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
         a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
}
class ClientIngress {
public:
  // originalGrant is the original allocator's lifetime-stable metadata; it
  // must be visible to original Host reader before the release publication.
  bool begin(uint8_t* existingMapping,size_t mappedBytes,
             ldb_m100::SlotDescriptor& originalSlot,
             ldb_m105::OriginalPscsGrant& originalGrant,
             const ldb_m105::OriginalQueueHead& currentHead,
             const ldb_m105::Negotiated& negotiated,
             ldb_m105::LogicalCallClass callClass,
             const OriginalSourceCallbacks& cb) {
    if(active_ || published_ || !cb.originalLockHeld || !cb.verifyOriginalUid ||
       !cb.cancelOriginal || !cb.wakeOriginalReader ||
       !cb.originalLockHeld(cb.context) ||
       !ldb_m105::mayPublishV1(
            callClass,negotiated,ldb_m105::CanonicalM100V1Fingerprint,
            currentHead.previousControlCompleted) ||
       !currentHead.isHeadOfOrderedQueue || currentHead.resetPending ||
       !sameDevice(currentHead.device,originalGrant.device) ||
       !originalGrant.device.sessionNonce || !originalGrant.device.streamId ||
       !originalGrant.device.deviceEpoch || !originalGrant.device.hostDeviceId ||
       originalGrant.slotIndex==UINT32_MAX ||
       originalGrant.leaseGeneration==0 ||
       originalGrant.leaseGeneration==UINT32_MAX ||
       originalGrant.blockSequence==UINT64_MAX ||
       originalGrant.leaseId==0 ||
       originalGrant.firstSequence>UINT64_MAX-originalGrant.recordCount ||
       originalGrant.firstSequence!=currentHead.nextSequence ||
       originalGrant.blockSequence!=currentHead.nextBlockSequence ||
       !originalGrant.recordCount ||
       originalGrant.recordCount>ldb_m100::MaxRecords ||
       originalGrant.flags!=ldb_m100::FlagAsyncNoReply ||
       originalGrant.reserved!=0 || originalGrant.committedBytes!=0 ||
       originalGrant.capacity<sizeof(ldb_m100::BlockHeader)+
                               sizeof(ldb_m100::RecordHeader) ||
       originalGrant.capacity>ldb_m100::MaxBlockBytes ||
       !existingMapping || originalGrant.offset>mappedBytes ||
       originalGrant.capacity>mappedBytes-originalGrant.offset) return false;
    ExistingPscsLease lease{existingMapping,mappedBytes,&originalSlot,
       originalGrant.leaseGeneration,originalGrant.offset,
       originalGrant.capacity,originalGrant.blockSequence};
    if(!ownsReservedLease(lease) || originalSlot.committedBytes!=0)
      return false;
    Grant g{};
    g.mappedBytes=existingMapping+originalGrant.offset;
    g.capacity=originalGrant.capacity;
    g.sessionNonce=originalGrant.device.sessionNonce;
    g.streamId=originalGrant.device.streamId;
    g.deviceEpoch=originalGrant.device.deviceEpoch;
    g.firstSequence=originalGrant.firstSequence;
    g.blockSequence=originalGrant.blockSequence;
    g.leaseId=originalGrant.leaseId;
    g.capabilities=ldb_m105::FullV1Capabilities;
    if(!writer_.begin(g))return false;
    original_=&originalGrant;lease_=lease;cb_=cb;active_=true;
    return true;
  }
  bool appendAuthorized(ldb_m100::Opcode opcode,uint32_t uid,
                        const void* data,uint32_t bytes) {
    if(!active_ || !locked() || !original_ ||
       writer_.recordCount()>=original_->recordCount ||
       original_->firstSequence>UINT64_MAX-writer_.recordCount())
      return false;
    const uint64_t ordinal=original_->firstSequence+writer_.recordCount();
    if(!cb_.verifyOriginalUid(cb_.context,original_->device,ordinal,uid))
      return false; // no UID generation/filtering/reordering in fast path
    return writer_.append(opcode,uid,data,bytes);
  }
  // The prior original control/reply must already be completed. The
  // original consumer advances logical/block sequence and refunds credit.
  bool publish() {
    if(!active_ || !locked() || !original_ ||
       writer_.recordCount()!=original_->recordCount ||
       !ownsReservedLease(lease_) || lease_.descriptor->committedBytes!=0)
      return false;
    uint32_t n=0;
    if(!writer_.seal(&n))return false;
    original_->committedBytes=n; // publish original metadata BEFORE CAS
    publishAttempted_=true;
    const bool ok=writer_.publish([&](const Grant&,uint32_t committed) {
      return publishReserved(lease_,committed);
    },n);
    if(!ok) {
      // The slot may have changed owner; never refund, erase original grant
      // metadata, or scalar-replay after attempted publication.
      return false;
    }
    active_=false;published_=true;
    cb_.wakeOriginalReader(cb_.context,*original_);
    return true;
  }
  bool cancel() {
    if(!active_ || publishAttempted_ || !locked() || !original_ ||
       !ownsReservedLease(lease_))return false;
    // Existing allocator owns both state transition and credit return.
    const bool ok=writer_.cancel([&](const Grant&) {
      return cb_.cancelOriginal(cb_.context,*original_,lease_);
    });
    if(ok){active_=false;original_->committedBytes=0;}
    return ok;
  }
  bool published()const{return published_;}
  uint32_t recordCount()const{return writer_.recordCount();}
  const Counters& counters()const{return writer_.counters();}
private:
  bool locked()const{return cb_.originalLockHeld && cb_.originalLockHeld(cb_.context);}
  Writer writer_{};
  ldb_m105::OriginalPscsGrant* original_=nullptr;
  ExistingPscsLease lease_{};
  OriginalSourceCallbacks cb_{};
  bool active_=false,published_=false,publishAttempted_=false;
};
} // namespace ldb_m101

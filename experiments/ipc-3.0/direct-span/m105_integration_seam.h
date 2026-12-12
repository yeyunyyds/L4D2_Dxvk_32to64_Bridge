// SPDX-License-Identifier: MIT
// M105 common integration seam. Entirely Host-local metadata + adapters.
// DOES NOT change m100_contract.h, its on-wire ABI, or M90/M99 binaries.
// Original PSCS allocator + original ordered consumer remain authoritative.
#pragma once
#include "m100_host_handoff.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>

namespace ldb_m105 {
using ldb_m100::BlockHeader;
using ldb_m100::Delivery;
using ldb_m100::ResourceToken;
using ldb_m100::SlotDescriptor;
using ldb_m100::SlotState;
constexpr uint32_t FullV1Capabilities=ldb_m100::SupportedCapabilities;
constexpr uint32_t NoReplyV1=ldb_m100::FlagAsyncNoReply;
// First 64 bits of canonical M100 header SHA256
// 1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff.
// Fast handshake discriminator ONLY; CI and source manifests check full SHA256.
// Never use the 64-bit value as a security/integrity digest.
constexpr uint64_t CanonicalM100V1Fingerprint=0x1126135a2ab931b0ULL;

// Host-local identity: hostDeviceId is NOT transmitted or dereferenced as a
// cross-process pointer. Bind one (session,stream) to ONE actual Host D3D9
// device; preserve the key during an epoch and invalidate on Reset/device loss.
// A second device MUST receive a different streamId, even at the same epoch.
struct DeviceKey {
  uint64_t sessionNonce=0;
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  uint64_t hostDeviceId=0;  // Host's per-session device registration identity
};

// Host-only negotiation, done before the first M100 publication. All THREE
// parties must verify the same abi+source fingerprint and exact capabilities.
// No M100 shared block is published before a successful negotiated handshake.
struct Negotiated {
  uint16_t wireAbi=0;
  uint16_t reserved=0;
  uint32_t clientCaps=0;
  uint32_t hostCaps=0;
  uint32_t receiverCaps=0;
  uint64_t sourceFingerprint=0;  // stable digest selected by M at link time
  bool clientReady=false,hostReady=false,receiverReady=false;
};
inline bool v1Ready(const Negotiated& n,uint64_t fingerprint) {
  return n.wireAbi==ldb_m100::Abi && n.reserved==0 &&
    fingerprint==CanonicalM100V1Fingerprint &&\n    n.sourceFingerprint==CanonicalM100V1Fingerprint &&
    n.clientCaps==FullV1Capabilities &&
    n.hostCaps==FullV1Capabilities &&
    n.receiverCaps==FullV1Capabilities &&
    n.clientReady && n.hostReady && n.receiverReady;
}

// ONE original PSCS lease. Fields are returned by the existing shared-span
// allocator and queue; no second allocator, credit pool or unordered channel.
// A monotone lease generation belongs to each slot. Generation=0/UINT32_MAX
// and sequence wrap require drain/reseed with a new session; never reuse a
// published or borrowed slot in the same session.
struct OriginalPscsGrant {
  DeviceKey device{};
  uint32_t slotIndex=0;      // original bounded PSCS slot, not game resource slot
  uint32_t leaseGeneration=0;// original allocator generation for slotIndex
  uint32_t offset=0;         // original shared allocation window
  uint32_t capacity=0;       // original credit reservation
  uint64_t leaseId=0;        // original unique lease within session
  uint64_t blockSequence=0;  // original ordered consumer block ordinal
  uint64_t firstSequence=0;  // first logical operation ordinal in original queue
  uint32_t recordCount=0;    // publisher's original logical record count
  uint32_t committedBytes=0; // immutable published bytes incl header
  uint32_t flags=NoReplyV1;
  uint32_t reserved=0;
};

// Existing ordered reader grants one head at a time, including interleaved
// compatibility/reply operations. M100 MUST NOT pull work around a barrier.
// 'nextSequence' and 'nextBlockSequence' are the ORIGINAL stream reader's
// current expected values; they are not advanced by this adapter.
struct OriginalQueueHead {
  DeviceKey device{};
  uint64_t nextSequence=0;
  uint64_t nextBlockSequence=0;
  bool previousControlCompleted=false;
  bool isHeadOfOrderedQueue=false;
  bool resetPending=false;
};

struct PinnedResource {
  void* hostLocalObject=nullptr;  // x64 only; always NULL until successful Pin
  uint64_t referenceCookie=0;    // S3's opaque reference owner
  uint64_t hostDeviceId=0;       // must be bound to DeviceKey.hostDeviceId
};
// Host resource registry authoritatively registers on existing lifecycle
// events; receiver gets only read-only resolve+pin/release functions. Actual
// D3D9/DXVK type validation and object refs are owned by S3.
using RegisterFn=bool(*)(void* ctx,const DeviceKey&,const ResourceToken&,void* localObject);
using RetireFn=bool(*)(void* ctx,const DeviceKey&,const ResourceToken&);
using ResolvePinFn=bool(*)(void* ctx,const DeviceKey&,const ResourceToken&,PinnedResource*);
using ReleasePinFn=void(*)(void* ctx,const DeviceKey&,PinnedResource*);
// Cross-check each decoded record UID against the ORIGINAL logical stream's
// existing UID ordering evidence, not a newly generated parallel UID counter.
// Only DXVK receiver invokes this after one decode, prior to any side effect.
using VerifyOriginalUidFn=bool(*)(void* ctx,const DeviceKey&,
                               uint64_t originalLogicalOrdinal,uint32_t uid);
struct ResourceApi {
  void* context=nullptr;
  RegisterFn onRegister=nullptr;
  RetireFn onRetire=nullptr;
  ResolvePinFn resolveAndPin=nullptr;
  ReleasePinFn releasePin=nullptr;
  VerifyOriginalUidFn verifyOriginalUid=nullptr;
};
// PinnedResource lifetime: the resolver's CPU ref survives through synchronous
// DXVK consume and is released by S1 after apply completes (or preflight fails).
// If GPU references persist, DXVK MUST retain its own internal GPU-safe
// reference; CPU return + PSCS slot release do NOT prove GPU completion.

using ConsumeBorrowedFn=Delivery(*)(void* receiverCtx,const DeviceKey&,
      const uint8_t* borrowed,uint32_t bytes,const BlockHeader& trusted,
      const ResourceApi&);
struct Receiver {
  void* context=nullptr;
  ConsumeBorrowedFn consumeBorrowed=nullptr;
  ResourceApi resources{};
};

// Host's ORIGINAL PSCS consumer must signal its existing waiter/credit
// channel only once after terminal completion, and advance ordered sequence
// only after successful completion. This callback does not create a new queue.
using CompleteOriginalFn=void(*)(void* context,const OriginalPscsGrant&,Delivery);
struct OriginalCompletion {
  void* context=nullptr;
  CompleteOriginalFn notify=nullptr;
};

// This guard reads ZERO command records and ZERO resource IDs. It must execute
// only on the original queue's head, after acquiring original slot state.
// All identity/scope fields come from original allocator and Host device map.
inline bool granted(const OriginalPscsGrant& g,const OriginalQueueHead& q,
                    const SlotDescriptor& s,const BlockHeader& h,
                    const Negotiated& n,uint64_t expectedSource) {
  if(!v1Ready(n,expectedSource) ||
     !q.isHeadOfOrderedQueue || !q.previousControlCompleted || q.resetPending ||
     !g.device.sessionNonce || !g.device.streamId || !g.device.deviceEpoch ||
     !g.device.hostDeviceId ||
     g.device.sessionNonce!=q.device.sessionNonce ||
     g.device.streamId!=q.device.streamId ||
     g.device.deviceEpoch!=q.device.deviceEpoch ||
     g.device.hostDeviceId!=q.device.hostDeviceId ||
     g.leaseGeneration==0 || g.leaseGeneration==UINT32_MAX ||
     g.leaseId==0 || g.capacity<sizeof(BlockHeader) ||
     g.capacity>ldb_m100::MaxBlockBytes ||
     g.committedBytes<sizeof(BlockHeader) ||
     g.committedBytes>g.capacity ||
     g.blockSequence==UINT64_MAX ||
     g.firstSequence>UINT64_MAX-g.recordCount ||
     g.recordCount==0 || g.recordCount>ldb_m100::MaxRecords ||
     g.flags!=NoReplyV1 || g.reserved!=0 ||
     g.blockSequence!=q.nextBlockSequence ||
     g.firstSequence!=q.nextSequence ||
     s.leaseGeneration!=g.leaseGeneration ||
     s.offset!=g.offset || s.capacityBytes!=g.capacity ||
     s.committedBytes!=g.committedBytes ||
     s.ownerBlockSequence!=g.blockSequence ||
     h.magic!=ldb_m100::Magic || h.abi!=ldb_m100::Abi ||
     h.headerBytes!=sizeof(BlockHeader) ||
     h.sessionNonce!=g.device.sessionNonce ||
     h.streamId!=g.device.streamId ||
     h.deviceEpoch!=g.device.deviceEpoch ||
     h.leaseId!=g.leaseId ||
     h.blockSequence!=g.blockSequence ||
     h.firstSequence!=g.firstSequence ||
     h.recordCount!=g.recordCount ||
     h.requiredCaps!=FullV1Capabilities ||
     h.flags!=NoReplyV1 || h.replyCount!=0)
    return false;
  return true;
}

// The original PSCS ordered consumer supplies CAS implementing process-shared
// Acquire/Release with InterlockedCompareExchange on SlotDescriptor::state.
// The existing allocator MUST prohibit any mutation while Published/Borrowed.
// Invalid grants do not modify unrelated/stale slots. A successfully owned
// malformed block is Poisoned, never scalar-replayed after publication.
// Explicit completion notification occurs exactly once for an OWNED borrow.
template<class AcquireState, class CAS>
Delivery deliverHead(const uint8_t* mapping,size_t mappingBytes,
          SlotDescriptor& slot,const OriginalPscsGrant& grant,
          const OriginalQueueHead& queue,const Negotiated& negotiated,
          uint64_t expectedSource,const Receiver& receiver,
          const OriginalCompletion& completion,AcquireState acquire,CAS cas) {
  if(!mapping || !receiver.consumeBorrowed || !completion.notify)
    return Delivery::StaleLease;
  if(acquire(slot)!=SlotState::Published)return Delivery::StaleLease;
  if(grant.offset>mappingBytes || grant.capacity>mappingBytes-grant.offset ||
     grant.committedBytes>grant.capacity ||
     grant.committedBytes<sizeof(BlockHeader))
    return Delivery::StaleLease;
  BlockHeader h{};
  std::memcpy(&h,mapping+grant.offset,sizeof(h));
  if(!granted(grant,queue,slot,h,negotiated,expectedSource))
    return Delivery::StaleLease;
  // Original M100 adapter performs the one and ONLY CAS to Borrowed, then
  // one submit. An ORIGINAL slot cannot be republished in between because
  // its state is still Published and has an exclusive original lease.
  ldb_m100::ExpectedBlock expected{h,FullV1Capabilities};
  const auto callback=[&](const uint8_t* p,size_t n,const BlockHeader& trusted) {
    return receiver.consumeBorrowed(receiver.context,grant.device,p,
          uint32_t(n),trusted,receiver.resources);
  };
  const Delivery result=ldb_m100::deliver(mapping,mappingBytes,slot,expected,
                                           cas,callback);
  // If the state could not be borrowed (stale racing duplicate), do not ACK
  // another owner's lease. If an owned slot is terminal, existing PSCS
  // completion/credit/waiter is notified once (no extra queue or reply).
  if(result!=Delivery::StaleLease &&
     (acquire(slot)==SlotState::Completed || acquire(slot)==SlotState::Poisoned))
    completion.notify(completion.context,grant,result);
  return result;
}

// Original barrier/reply compatibility policy: never publish v1 for sync,
// lifecycle, unknown op, Reset or Present. Flush earlier v1 first; execute
// original control in the same ordered stream; only after its reply/completion
// may a later fast block be published. Caller is the existing PSCS writer.
enum class LogicalCallClass:uint8_t {
  KnownAsyncStateOrDraw=0,GetOrQuery=1,StateBlock=2,LockOrUnlock=3,
  Present=4,Reset=5,ResourceLifetime=6,UnknownOrSyncReply=7
};
inline bool mayPublishV1(LogicalCallClass kind,
                         const Negotiated& n,uint64_t sourceFingerprint,
                         bool olderOrderedWorkComplete) {
  return kind==LogicalCallClass::KnownAsyncStateOrDraw &&
       olderOrderedWorkComplete && v1Ready(n,sourceFingerprint);
}
} // namespace ldb_m105

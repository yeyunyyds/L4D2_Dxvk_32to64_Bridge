// SPDX-License-Identifier: MIT
// S2 RESEARCH: incremental D3D9 calls directly into ONE original PSCS
// UploadPool lease, while retaining source UIDs and a FIXED V2 UID prefix.
// NOT a change to M100 ABI nor to M-owned M105 V1 provenance envelope.
// Requires a separately negotiated M105 metadata V2 and original Writer
// mutex/ordered queue integration. Default OFF; do NOT install in game.
#pragma once
#include "m101_d3d9_typed_mapper.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <limits>
namespace ldb_m101_incremental {
using ldb_m101::Writer;
using ldb_m101::Grant;
using ldb_m101_callsite::Call;
using ldb_m101_callsite::TrustedIdentity;
using ldb_m101_callsite::ResourceAuthority;
using ldb_m101_callsite::Prepared;
namespace m100=ldb_m100;
constexpr uint32_t Magic=0x3250554du; // MUP2, distinct from M's MUP1 V1
constexpr uint32_t Version=2;
// This is metadata in the original pool, NOT part of the M100 on-wire block.
// Same 64B envelope alignment as M105 V1; the final field now means the
// negotiated FIXED offset instead of "reserved=0". M105 V1 MUST reject it.
#pragma pack(push,1)
struct Envelope {
  uint32_t magic=Magic,version=Version,bytes=sizeof(Envelope),uidCount=0;
  uint64_t sessionNonce=0;
  uint32_t streamId=0,deviceEpoch=0;
  uint64_t leaseId=0,blockSequence=0,firstSequence=0;
  uint32_t blockBytes=0,payloadOffset=0;
};
#pragma pack(pop)
static_assert(sizeof(Envelope)==64,"metadata v2 fixed header 64B");
constexpr uint32_t prefixBytes(uint32_t uidCapacity) noexcept {
  return uidCapacity && uidCapacity<=m100::MaxRecords?
    uint32_t(sizeof(Envelope)+sizeof(uint32_t)*uidCapacity):0;
}
struct Borrowed {
  Envelope proof{};
  const uint8_t* uidBytes=nullptr;
  const uint8_t* m100Block=nullptr;
  uint32_t m100Bytes=0,grantedM100Capacity=0;
};
inline bool borrow(const uint8_t* physical,uint32_t committed,
                   uint32_t originalPoolCapacity,uint32_t expectedMaxUids,
                   uint64_t session,uint32_t stream,uint32_t epoch,
                   uint64_t leaseId,uint64_t blockSeq,Borrowed& out) {
  out={};
  const uint32_t prefix=prefixBytes(expectedMaxUids);
  if(!physical || !prefix || committed>originalPoolCapacity ||
     committed<prefix+sizeof(m100::BlockHeader))return false;
  Envelope e{};
  std::memcpy(&e,physical,sizeof(e));
  if(e.magic!=Magic || e.version!=Version ||
     e.bytes!=sizeof(Envelope) || e.payloadOffset!=prefix ||
     e.uidCount==0 || e.uidCount>expectedMaxUids ||
     e.sessionNonce!=session || !session || e.streamId!=stream || !stream ||
     e.deviceEpoch!=epoch || !epoch || e.leaseId!=leaseId || !leaseId ||
     e.blockSequence!=blockSeq ||
     e.firstSequence>UINT64_MAX-e.uidCount ||
     e.blockBytes!=committed-prefix ||
     e.blockBytes>m100::MaxBlockBytes)return false;
  m100::BlockHeader h{};
  std::memcpy(&h,physical+prefix,sizeof(h));
  if(h.magic!=m100::Magic || h.abi!=m100::Abi ||
     h.headerBytes!=sizeof(h) ||
     h.sessionNonce!=e.sessionNonce || h.streamId!=e.streamId ||
     h.deviceEpoch!=e.deviceEpoch || h.leaseId!=e.leaseId ||
     h.blockSequence!=e.blockSequence ||
     h.firstSequence!=e.firstSequence || h.recordCount!=e.uidCount ||
     h.requiredCaps!=m100::SupportedCapabilities ||
     h.flags!=m100::FlagAsyncNoReply || h.replyCount!=0 ||
     h.reservedCapacity>originalPoolCapacity-prefix ||
     !m100::envelope(physical+prefix,e.blockBytes,h,
         h.reservedCapacity,m100::SupportedCapabilities))return false;
  // Bounded metadata only. The actual command body/FNV is decoded ONCE
  // downstream by the authoritative x64 DXVK V2 receiver.
  for(uint32_t i=e.uidCount;i<expectedMaxUids;++i) {
    uint32_t padding=1;
    std::memcpy(&padding,physical+sizeof(Envelope)+i*4u,sizeof(padding));
    if(padding!=0)return false;
  }
  out.proof=e;
  out.uidBytes=physical+sizeof(Envelope);
  out.m100Block=physical+prefix;
  out.m100Bytes=e.blockBytes;
  out.grantedM100Capacity=originalPoolCapacity-prefix;
  return true;
}
inline bool verifyOriginalUid(const Borrowed& b,uint64_t ordinal,
                              uint32_t uid) noexcept {
  if(!b.uidBytes || ordinal<b.proof.firstSequence ||
     ordinal-b.proof.firstSequence>=b.proof.uidCount)return false;
  uint32_t authority=UINT32_MAX;
  std::memcpy(&authority,b.uidBytes+
      uint32_t(ordinal-b.proof.firstSequence)*4u,4);
  return authority==uid;
}
// A跨 public-D3D9-call MUP2 reservation must retain the ORIGINAL PSCS FIFO
// frontier throughout the lease. The owner supplies THESE callbacks under
// its authentic writer mutex, from its own StreamWriter and lease gate.
// They must not be derived from M100 block bytes or a new counter.
struct OriginalQueueGate {
  void* context=nullptr;
  uint64_t (*originalPublished)(void*) noexcept=nullptr;
  bool (*originalLeaseExclusivelyHeld)(void*,uint64_t) noexcept=nullptr;
  bool authenticated(uint64_t seq,uint64_t lease)const noexcept {
    return context && originalPublished && originalLeaseExclusivelyHeld &&
      originalPublished(context)==seq &&
      originalLeaseExclusivelyHeld(context,lease);
  }
};
// S2 production integration witness: under the SAME original source Writer
// mutex, independently peek the next original ordinal, then atomically mint
// the original (UID, ordinal) pair. The original s_cmdUID and s_cmdCounter
// are independent; gaps in UID are legal, gaps in a single M100 block's
// original record ordinals are not. Neither value is synthesized here.
// M owns actual x86↔x64 original PSCS feature negotiation. M100 v1
// capability 7 is NOT evidence that the original Host accepts MUP2 metadata.
// This witness is not a new IPC handshake: it is only the result of a
// confirmed negotiation, supplied under the original DeviceBridge lock.
// Unknown/partial V2 support must refuse BEFORE reserving a pool credit.
struct Mup2Negotiation {
  uint64_t sessionNonce=0;
  uint64_t originalHostDeviceId=0;
  uint32_t streamId=0,deviceEpoch=0,uidCapacity=0;
  uint32_t metadataVersion=0;
  bool originalClientAndHostConfirmed=false;
  bool allows(const ldb_m101_callsite::TrustedIdentity& id,
              uint32_t requestedUidCapacity)const noexcept {
    return originalClientAndHostConfirmed &&
      metadataVersion==Version && originalHostDeviceId!=0 &&
      sessionNonce==id.sessionNonce && sessionNonce!=0 &&
      streamId==id.streamId && streamId!=0 &&
      deviceEpoch==id.deviceEpoch && deviceEpoch!=0 &&
      uidCapacity==requestedUidCapacity &&
      prefixBytes(uidCapacity)!=0 && id.negotiatedFullV1;
  }
};
struct OriginalSourceCursor {
  void* context=nullptr;
  bool (*peekNextOrdinal)(void*,uint64_t*) noexcept=nullptr;
  bool (*issueOriginalPair)(void*,uint32_t*,uint64_t*) noexcept=nullptr;
  bool ready()const noexcept {
    return context && peekNextOrdinal && issueOriginalPair;
  }
};
// Host receipt validation must not accept self-consistent UID bytes merely
// because they were inside a borrowed original UploadPool span. M's actual
// original ordered UID oracle is a separate authority, supplied by original
// PSCS queue ownership / authenticated source witness. Never derive it from
// the MUP2 envelope or from ordinal arithmetic.
struct OriginalUidOracle {
  void* context=nullptr;
  bool (*verify)(void*,uint64_t ordinal,uint32_t originalUid) noexcept=nullptr;
  bool ready()const noexcept{return context && verify;}
};
inline bool borrowWithOriginalOracle(
                   const uint8_t* physical,uint32_t committed,
                   uint32_t originalPoolCapacity,uint32_t expectedMaxUids,
                   uint64_t session,uint32_t stream,uint32_t epoch,
                   uint64_t leaseId,uint64_t blockSeq,
                   const OriginalUidOracle& original,Borrowed& out) {
  out={};
  if(!original.ready())return false;
  Borrowed staged{};
  if(!borrow(physical,committed,originalPoolCapacity,expectedMaxUids,
             session,stream,epoch,leaseId,blockSeq,staged))
    return false;
  uint32_t last=0;
  for(uint32_t i=0;i<staged.proof.uidCount;++i) {
    uint32_t uid=UINT32_MAX;
    std::memcpy(&uid,staged.uidBytes+4u*i,sizeof(uid));
    if(uid==UINT32_MAX || (i && uid<=last) ||
       !original.verify(original.context,staged.proof.firstSequence+i,uid))
      return false;
    last=uid;
  }
  out=staged;return true;
}
enum class AppendResult:uint8_t {
  Appended, LegacyBeforeUid, FlushBeforeNextUid, Fatal
};
enum class Phase:uint8_t {
  Empty, Building, Published, Cancelled, Poisoned
};
struct Counters {
  uint32_t records=0,committedPhysical=0,committedM100=0;
  uint32_t authorizedM100Capacity=0,authorizedPhysicalCapacity=0;
  uint32_t sourceValueCopies=0,hashInputBytes=0;
  uint32_t originalUidCallbacks=0;
  uint32_t metadataBytes=0,metadataPadding=0;
  uint32_t extraM100BodyCopies=0;
};
class Batch {
 public:
  // Already owns one authentic ORIGINAL UploadPool slot/credit. Caller
  // holds original writer lock for begin/append/finalize and during each
  // separate D3D9 entry, but need not hold it BETWEEN public calls.
  bool begin(uint8_t* originalPoolRegion,uint32_t physicalCapacity,
             Grant sourceGrant,uint32_t maxUidRecords,
             const TrustedIdentity& id,bool originalLockHeld,
             OriginalQueueGate queueGate,const Mup2Negotiation& negotiated) {
    if(phase_!=Phase::Empty || !originalLockHeld ||
       !ldb_m101_callsite::trusted(id) || !originalPoolRegion ||
       !maxUidRecords || maxUidRecords>m100::MaxRecords ||
       sourceGrant.sessionNonce!=id.sessionNonce ||
       sourceGrant.streamId!=id.streamId ||
       sourceGrant.deviceEpoch!=id.deviceEpoch ||
       sourceGrant.capabilities!=m100::SupportedCapabilities ||
       !negotiated.allows(id,maxUidRecords) ||
       !queueGate.authenticated(sourceGrant.blockSequence,
                                sourceGrant.leaseId))
      return false;
    const uint32_t prefix=prefixBytes(maxUidRecords);
    if(!prefix || sourceGrant.capacity<sizeof(m100::BlockHeader)+sizeof(m100::RecordHeader) ||
       sourceGrant.capacity>m100::MaxBlockBytes ||
       physicalCapacity<prefix+sourceGrant.capacity)return false;
    // Writer only ever receives final shared memory, at a fixed offset.
    // Original credit/leaseId/blockSequence supplied by original PSCS.
    sourceGrant.mappedBytes=originalPoolRegion+prefix;
    if(!writer_.begin(sourceGrant))return false;
    physical_=originalPoolRegion;physicalCapacity_=physicalCapacity;
    maxUids_=maxUidRecords;metadataOffset_=prefix;
    stats_.authorizedM100Capacity=sourceGrant.capacity;
    stats_.authorizedPhysicalCapacity=physicalCapacity;
    grant_=sourceGrant;identity_=id;queueGate_=queueGate;
    std::memset(physical_,0,prefix); // only metadata, not the M100 body
    phase_=Phase::Building;
    return true;
  }
  // Call *before* minting an original UID, without touching block state.
  // The original public D3D9 caller MUST flush any pending block first
  // if this reports unsupported, then use the original ordered lane.
  AppendResult eligible(const Call& call,const ResourceAuthority& auth,
                        const TrustedIdentity& id,bool lockHeld)const {
    if(phase_!=Phase::Building || !lockHeld || !sameIdentity(id) ||
       !queueGate_.authenticated(grant_.blockSequence,grant_.leaseId))
      return AppendResult::Fatal;
    if(writer_.recordCount()>=maxUids_)
      return AppendResult::FlushBeforeNextUid;
    Prepared p{};
    const auto r=ldb_m101_callsite::prepare<false>(call,id,auth,p);
    if(r!=ldb_m101_callsite::Result::FastEligible)
      return AppendResult::LegacyBeforeUid;
    // Exactly project final on-wire bytes BEFORE assigning the next source
    // UID.  The original Writer would otherwise reject on append after UID
    // issuance, and a published or ambiguous block cannot be scalar-replayed.
    // Every metadata-only prepare returns the exact payload byte count.
    const uint32_t used=writer_.payloadBytes();
    constexpr uint32_t recordHeader=sizeof(m100::RecordHeader);
    if(p.bytes>m100::MaxPayload-recordHeader ||
       used>m100::MaxPayload-recordHeader-p.bytes ||
       used+recordHeader+p.bytes>grant_.capacity-sizeof(m100::BlockHeader))
      return AppendResult::FlushBeforeNextUid;
    return AppendResult::Appended;
  }
  AppendResult append(const Call& call,uint32_t originalUid,
                      const ResourceAuthority& auth,
                      const TrustedIdentity& id,bool lockHeld) {
    const auto eligibility=eligible(call,auth,id,lockHeld);
    if(eligibility!=AppendResult::Appended){
      if(eligibility==AppendResult::Fatal && phase_==Phase::Building)
        phase_=Phase::Poisoned;
      return eligibility;
    }
    if(originalUid==UINT32_MAX ||
       (writer_.recordCount() && originalUid<=uids_[writer_.recordCount()-1])) {
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    Prepared one{};
    try {
      if(ldb_m101_callsite::prepare<true>(call,id,auth,one)!=
           ldb_m101_callsite::Result::FastEligible ||
         !ldb_m101_callsite::appendOriginalUid(writer_,originalUid,one)){
        phase_=Phase::Poisoned;return AppendResult::Fatal;
      }
    }catch(...){
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    const auto count=writer_.recordCount();
    uids_[count-1]=originalUid;
    stats_.records=count;
    stats_.sourceValueCopies=uint32_t(writer_.counters().copiedFromTemporary);
    stats_.hashInputBytes=uint32_t(writer_.counters().fnvInputBytes);
    return AppendResult::Appended;
  }
  // Optimized per-public-API entry: EXACTLY ONE resource preflight/lookup
  // while the original DeviceBridge writer+resource lock is held. Copies
  // caller's transient data into ONE bounded local Prepared record, checks
  // credit/queue first, then requests the NEXT original UID from the
  // caller's actual s_cmdUID issuance callback under that SAME lock, and
  // immediately appends to the unique original shared span.
  //
  // A callback that has issued an UID cannot be undone if append fails.
  // In that case this batch/session is poisoned; NEVER scalar-replay.
  // No source UID is generated, counted or guessed by this module.
  template<class OriginalUidIssue>
  AppendResult appendSourceCall(const Call& call,
                const ResourceAuthority& auth,const TrustedIdentity& id,
                bool originalLockHeld,OriginalUidIssue&& issueOriginalUid,
                uint32_t& successfulOriginalUidOut) {
    successfulOriginalUidOut=UINT32_MAX;
    if(phase_!=Phase::Building)return AppendResult::Fatal;
    if(!originalLockHeld || !sameIdentity(id) ||
       !queueGate_.authenticated(grant_.blockSequence,grant_.leaseId)){
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    if(writer_.recordCount()>=maxUids_)
      return AppendResult::FlushBeforeNextUid;
    Prepared one{};
    ldb_m101_callsite::Result r=ldb_m101_callsite::Result::InvalidTrustState;
    try { r=ldb_m101_callsite::prepare<true>(call,id,auth,one); }
    catch(...){phase_=Phase::Poisoned;return AppendResult::Fatal;}
    if(r!=ldb_m101_callsite::Result::FastEligible) {
      if(r==ldb_m101_callsite::Result::LegacyBeforePublish)
        return AppendResult::LegacyBeforeUid;
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    const uint32_t used=writer_.payloadBytes();
    constexpr uint32_t recordHeader=sizeof(m100::RecordHeader);
    if(one.bytes>m100::MaxPayload-recordHeader ||
       used>m100::MaxPayload-recordHeader-one.bytes ||
       used+recordHeader+one.bytes>
           grant_.capacity-sizeof(m100::BlockHeader))
      return AppendResult::FlushBeforeNextUid;
    uint32_t uid=UINT32_MAX;
    ++stats_.originalUidCallbacks;
    try {
      if(!issueOriginalUid(uid) || uid==UINT32_MAX ||
         (writer_.recordCount() &&
          uid<=uids_[writer_.recordCount()-1]) ||
         !ldb_m101_callsite::appendOriginalUid(writer_,uid,one)){
        phase_=Phase::Poisoned;return AppendResult::Fatal;
      }
    }catch(...){
      // Callback may have minted/serialized an authentic original UID.
      // Result unknown -> poison the original session, NEVER replay.
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    uids_[writer_.recordCount()-1]=uid;
    stats_.records=writer_.recordCount();
    stats_.sourceValueCopies=
        uint32_t(writer_.counters().copiedFromTemporary);
    stats_.hashInputBytes=uint32_t(writer_.counters().fnvInputBytes);
    successfulOriginalUidOut=uid;
    return AppendResult::Appended;
  }
  // Safer M-integration interface than appendSourceCall's UID-only
  // research fixture: prevents an unpublished legacy/native command from
  // advancing original s_cmdCounter between separate D3D9 calls while the
  // original FIFO head has not changed. This cannot be caught by FIFO-head
  // checks alone. Source cursor callbacks MUST be the actual original
  // s_cmdCounter + s_cmdUID, evaluated/issued under M's original mutex.
  //
  // A mismatched peek poisons the open block BEFORE minting any new UID.
  // If the issuing callback returns a changed ordinal, the UID might
  // already have been minted: poison and never replay or refund implicitly.
  AppendResult appendSourceCallAttested(
          const Call& call,const ResourceAuthority& auth,
          const TrustedIdentity& id,bool originalLockHeld,
          const OriginalSourceCursor& source,
          uint32_t& successfulOriginalUidOut) {
    successfulOriginalUidOut=UINT32_MAX;
    if(phase_!=Phase::Building)return AppendResult::Fatal;
    if(!originalLockHeld || !source.ready() || !sameIdentity(id) ||
       !queueGate_.authenticated(grant_.blockSequence,grant_.leaseId) ||
       grant_.firstSequence>=UINT64_MAX-writer_.recordCount()) {
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    uint64_t observed=UINT64_MAX;
    if(!source.peekNextOrdinal(source.context,&observed) ||
       observed!=grant_.firstSequence+writer_.recordCount()) {
      // The old original queue may contain an unpublished Native command.
      // Calling finalize now might reorder it. No stale block publish.
      phase_=Phase::Poisoned;return AppendResult::Fatal;
    }
    const uint64_t required=observed;
    return appendSourceCall(call,auth,id,originalLockHeld,
        [&](uint32_t& originalUid)->bool {
          uint64_t actual=UINT64_MAX;
          return source.issueOriginalPair(
              source.context,&originalUid,&actual) && actual==required;
        },successfulOriginalUidOut);
  }
  // Publish callback MUST atomically publish this same original lease into
  // the existing StreamWriter FIFO; its argument is PHYSICAL committed bytes.
  // Unknown outcome on publish failure poisons the channel, NEVER replay.
  template<class OriginalOrderedPublish>
  bool finalize(OriginalOrderedPublish&& originalPublish,bool lockHeld) {
    if(phase_!=Phase::Building || !lockHeld ||
       writer_.recordCount()==0)return false;
    if(!queueGate_.authenticated(grant_.blockSequence,grant_.leaseId)){
      phase_=Phase::Poisoned;return false;
    }
    uint32_t body=0;
    if(!writer_.seal(&body)){phase_=Phase::Poisoned;return false;}
    Envelope proof{};
    proof.sessionNonce=grant_.sessionNonce;proof.streamId=grant_.streamId;
    proof.deviceEpoch=grant_.deviceEpoch;proof.leaseId=grant_.leaseId;
    proof.blockSequence=grant_.blockSequence;
    proof.firstSequence=grant_.firstSequence;
    proof.uidCount=writer_.recordCount();
    proof.blockBytes=body;proof.payloadOffset=metadataOffset_;
    std::memcpy(physical_,&proof,sizeof(proof));
    for(uint32_t i=0;i<proof.uidCount;++i)
      std::memcpy(physical_+sizeof(proof)+i*4u,&uids_[i],4);
    const uint32_t committed=metadataOffset_+body;
    // Original publication has a single lease/credit and no new queue.
    // No fallback to M105 V1: it MUST be explicitly negotiated V2.
    phase_=Phase::Poisoned; // fail-closed once publish is attempted
    const bool ok=writer_.publish(
        [&](const Grant&,uint32_t m100Bytes) {
          return m100Bytes==body && originalPublish(committed,proof);
        },body);
    if(!ok)return false;
    stats_.committedPhysical=committed;
    stats_.committedM100=body;
    stats_.metadataBytes=metadataOffset_;
    stats_.metadataPadding=metadataOffset_-prefixBytes(proof.uidCount);
    phase_=Phase::Published;
    return true;
  }
  template<class OriginalCancel>
  bool cancel(OriginalCancel&& cancelOriginal,bool lockHeld) {
    if(phase_!=Phase::Building || !lockHeld)return false;
    if(!queueGate_.authenticated(grant_.blockSequence,grant_.leaseId)){
      phase_=Phase::Poisoned;return false;
    }
    if(!writer_.cancel([&](const Grant&){return cancelOriginal();}))
      return false;
    phase_=Phase::Cancelled;
    return true;
  }
  Phase phase()const noexcept{return phase_;}
  uint32_t count()const noexcept{return writer_.recordCount();}
  const Counters& counters()const noexcept{return stats_;}
 private:
  bool sameIdentity(const TrustedIdentity& id)const noexcept {
    return id.sessionNonce==identity_.sessionNonce &&
      id.streamId==identity_.streamId &&
      id.sourceDeviceIdentity==identity_.sourceDeviceIdentity &&
      id.deviceEpoch==identity_.deviceEpoch && id.negotiatedFullV1;
  }
  Writer writer_{};
  Grant grant_{};
  TrustedIdentity identity_{};
  OriginalQueueGate queueGate_{};
  std::array<uint32_t,m100::MaxRecords> uids_{};
  uint8_t* physical_=nullptr;
  uint32_t physicalCapacity_=0,maxUids_=0,metadataOffset_=0;
  Counters stats_{};
  Phase phase_=Phase::Empty;
};
} // namespace ldb_m101_incremental

// SPDX-License-Identifier: MIT
// M101 additive client-side direct final-span writer. NOT wired to game runtime.
// Existing PSCS allocator MUST grant the span, credit, epoch and ordered UID range.
#pragma once
#include "m100_contract.h"
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <limits>
namespace ldb_m101 {
using namespace ldb_m100;
struct Grant {
  uint8_t* mappedBytes=nullptr; // local x86 mapping of EXISTING PSCS shared region
  uint32_t capacity=0;
  uint64_t sessionNonce=0, firstSequence=0, blockSequence=0, leaseId=0;
  uint32_t streamId=0, deviceEpoch=0, capabilities=0;
};
// Experimental policy is gated at compile-time and runtime. M105's pinned
// integration continues to use ReadbackAfterCopy with no source changes.
enum class HashPolicy : uint8_t { ReadbackAfterCopy=0, FusedSourceCopy=1,
                                   CopyThenSourceHash=2 };
struct Counters {
  uint64_t committedBytes=0, payloadWritten=0, copiedFromTemporary=0;
  uint64_t fnvInputBytes=0, payloadRescanBytes=0, publishCalls=0;
  uint64_t sharedBytesReadForFnv=0, sourceBytesReadForFnv=0;
  uint64_t rejected=0, cancelled=0, sealedBlocks=0;
};
class Writer {
 public:
  // Caller serializes against the original PSCS writer lock; this class
  // must NOT allocate credit, reorder UIDs or publish into a second queue.
  bool begin(const Grant& g,HashPolicy policy=HashPolicy::ReadbackAfterCopy) {
    reset();
#ifndef LDB_M101_FUSED_HASH_EXPERIMENT
    if(policy!=HashPolicy::ReadbackAfterCopy)return reject();
#endif
    if (!g.mappedBytes || g.capacity<sizeof(BlockHeader)+sizeof(RecordHeader) ||
        g.capacity>MaxBlockBytes || g.deviceEpoch==0 || g.leaseId==0 || g.blockSequence==0 ||
        g.capabilities!=SupportedCapabilities || g.firstSequence==UINT64_MAX) return reject();
    grant_=g;policy_=policy;live_=true;return true;
  }
  bool append(Opcode op,uint32_t uid,const void* data,uint32_t size) {
    if(!live_ || sealed_ || count_>=MaxRecords ||
       (size && !data) || size>MaxPayload ||
       (count_ && uid<=lastUid_) ||
       uid==UINT32_MAX) return reject();
    if(used_>MaxPayload-sizeof(RecordHeader) ||
       size>MaxPayload-used_-sizeof(RecordHeader) ||
       sizeof(BlockHeader)+used_+sizeof(RecordHeader)+size>grant_.capacity) return reject();
    if(!valid(op,data,size)) return reject();
    if((op==Opcode::BindVB || op==Opcode::BindIB || op==Opcode::BindTexture) &&
       resourceEpoch(data)!=grant_.deviceEpoch)return reject();
    // UID can have gaps after original filtering; original ordinal is NOT UID.
    // A caller MUST verify (firstSequence+count_,uid) against the original
    // ordered source oracle before append. We only reject local regression.
    RecordHeader r{uint16_t(op),Lane,uid,size,0};
    uint8_t* target=grant_.mappedBytes+sizeof(BlockHeader)+used_;
    // Direct writes into leased shared storage; no packet staging/vector.
    const uint32_t appended=uint32_t(sizeof(r))+size;
#ifdef LDB_M101_STATIC_SOURCE_HASH_EXPERIMENT
    // B3: compile-time only, NO per-append branch or runtime mode state.
    // Original Writer is still built separately from the exact pinned blob.
    std::memcpy(target,&r,sizeof(r));
    if(size)std::memcpy(target+sizeof(r),data,size);
    sourceHash(reinterpret_cast<const uint8_t*>(&r),sizeof(r));
    if(size)sourceHash(static_cast<const uint8_t*>(data),size);
    stats_.sourceBytesReadForFnv+=appended;
#else
#ifdef LDB_M101_FUSED_HASH_EXPERIMENT
    if(policy_==HashPolicy::FusedSourceCopy){
      // A/B EXPERIMENT ONLY: hash the bytes in CPU registers as they are
      // written to the final reserved span. Receiver still hashes/validates
      // the actual shared bytes; no integrity or payload format is removed.
      copyHashFused(target,reinterpret_cast<const uint8_t*>(&r),sizeof(r));
      if(size)copyHashFused(target+sizeof(r),
                  static_cast<const uint8_t*>(data),size);
      stats_.sourceBytesReadForFnv+=appended;
    }else if(policy_==HashPolicy::CopyThenSourceHash){
      // B2 EXPERIMENT: preserve compiler-optimized memcpy into shared span.
      // FNV reads immutable caller data in logical-record order, never an
      // additional copied packet. Actual shared bytes still checked by DXVK.
      std::memcpy(target,&r,sizeof(r));
      if(size)std::memcpy(target+sizeof(r),data,size);
      sourceHash(reinterpret_cast<const uint8_t*>(&r),sizeof(r));
      if(size)sourceHash(static_cast<const uint8_t*>(data),size);
      stats_.sourceBytesReadForFnv+=appended;
    }else
#endif
    {
      std::memcpy(target,&r,sizeof(r));
      if(size)std::memcpy(target+sizeof(r),data,size);
      for(uint32_t i=0;i<appended;++i){fnv_^=target[i];fnv_*=16777619u;}
      stats_.sharedBytesReadForFnv+=appended;
    }
#endif // LDB_M101_STATIC_SOURCE_HASH_EXPERIMENT
    used_+=appended; count_++; lastUid_=uid;
    stats_.payloadWritten+=appended;
    stats_.copiedFromTemporary+=size; // source payload -> final shared span
    stats_.fnvInputBytes+=appended; // hash input, NOT another packet copy
    return true;
  }
  bool seal(uint32_t* totalBytes) {
    if(!live_||sealed_||!count_||!totalBytes)return reject();
    BlockHeader h{};
    h.magic=Magic;h.abi=Abi;h.headerBytes=sizeof(BlockHeader);
    h.flags=FlagAsyncNoReply;h.requiredCaps=SupportedCapabilities;
    h.sessionNonce=grant_.sessionNonce;h.streamId=grant_.streamId;
    h.deviceEpoch=grant_.deviceEpoch;h.firstSequence=grant_.firstSequence;
    h.blockSequence=grant_.blockSequence;h.recordCount=count_;
    h.payloadBytes=used_;h.reservedCapacity=grant_.capacity;
    h.replyCount=0;h.leaseId=grant_.leaseId;h.fnv1aPayload=fnv_;
    std::memcpy(grant_.mappedBytes,&h,sizeof(h));
    *totalBytes=uint32_t(sizeof(h))+used_;
    stats_.committedBytes+=*totalBytes;stats_.sealedBlocks++;
    sealed_=true;return true;
  }
  // Publish callback is the original ordered PSCS credit/lease state transition.
  // Returns false without claiming published when callback refuses the grant.
  template<class OrderedPublish>
  bool publish(OrderedPublish&& publishFn,uint32_t committedBytes) {
    if(!live_||!sealed_ || committedBytes!=sizeof(BlockHeader)+used_)return reject();
    ++stats_.publishCalls;
    if(!publishFn(grant_,committedBytes))return reject();
    live_=false;published_=true;return true;
  }
  // Requires original allocator to cancel the still-reserved lease.
  template<class CancelLease> bool cancel(CancelLease&& fn) {
    if(!live_||published())return reject();
    bool ok=fn(grant_);if(ok){++stats_.cancelled;live_=false;}else reject();
    return ok;
  }
  bool active()const{return live_;}
  uint32_t recordCount()const{return count_;}
  uint32_t payloadBytes()const{return used_;}
  bool published()const{return published_;}
  const Counters& counters()const{return stats_;}
 private:
#ifdef LDB_M101_FUSED_HASH_EXPERIMENT
  void sourceHash(const uint8_t* src,uint32_t n){
    for(uint32_t i=0;i<n;++i){fnv_^=src[i];fnv_*=16777619u;}
  }
  void copyHashFused(uint8_t* dst,const uint8_t* src,uint32_t n) {
    // No second full buffer. Only safe under the existing exclusive writer
    // lease and non-overlapping record input contract, as with memcpy path.
    for(uint32_t i=0;i<n;++i){
      const uint8_t v=src[i];
      dst[i]=v;
      fnv_^=v;
      fnv_*=16777619u;
    }
  }
#endif
  static uint32_t resourceEpoch(const void* data) {
    ResourceToken t{};std::memcpy(&t,data,sizeof(t));return t.deviceEpoch;
  }
  static bool valid(Opcode op,const void* data,uint32_t bytes) {
    if(!data)return false;
    switch(op) {
      case Opcode::BindVB: {
        if(bytes!=sizeof(BindVB))return false;
        BindVB v{};std::memcpy(&v,data,sizeof(v));
        return v.resource.slot && v.resource.generation && v.resource.kind==uint16_t(Kind::VertexBuffer) &&
          !v.resource.reserved && v.stream<16 && v.stride>0 && v.stride<=4096;
      }
      case Opcode::BindIB:case Opcode::BindTexture: {
        if(bytes!=(op==Opcode::BindIB?sizeof(BindIB):sizeof(BindTexture)))return false;
        ResourceToken t{};std::memcpy(&t,data,sizeof(t));
        if(!t.slot||!t.generation||t.reserved||
           t.kind!=uint16_t(op==Opcode::BindIB?Kind::IndexBuffer:Kind::Texture2D))return false;
        if(op==Opcode::BindTexture){BindTexture b{};std::memcpy(&b,data,sizeof(b));return b.stage<16;}
        return true;
      }
      case Opcode::SetVSFloat:case Opcode::SetPSFloat: {
        if(bytes<sizeof(FloatRange))return false;
        FloatRange r{};std::memcpy(&r,data,sizeof(r));
        return r.registerCount>0 && r.registerCount<=16 &&
          uint32_t(r.startRegister)+r.registerCount<=256 && bytes==4u+16u*r.registerCount;
      }
      case Opcode::DrawIndexed: {
        if(bytes!=sizeof(DrawIndexed))return false;
        DrawIndexed d{};std::memcpy(&d,data,sizeof(d));
        return d.primitiveType==4 && d.numVertices && d.primitiveCount;
      }
      default:return false;
    }
  }
  bool reject(){++stats_.rejected;return false;}
  void reset(){grant_={};policy_=HashPolicy::ReadbackAfterCopy;live_=false;sealed_=false;published_=false;used_=count_=lastUid_=0;fnv_=2166136261u;stats_={};}
  Grant grant_{};Counters stats_{};
  HashPolicy policy_=HashPolicy::ReadbackAfterCopy;
  bool live_=false,sealed_=false,published_=false;
  uint32_t used_=0,count_=0,lastUid_=0,fnv_=2166136261u;
};
// IMPORTANT: Win32 callers must do a true cross-process Interlocked CAS
// Reserved -> Published with Release and Published -> Borrowed with Acquire.
// Do not use volatile-only state stores or reuse a Borrowed span.
} // namespace ldb_m101

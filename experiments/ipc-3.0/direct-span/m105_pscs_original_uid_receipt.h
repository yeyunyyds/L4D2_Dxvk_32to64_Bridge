// SPDX-License-Identifier: MIT
// M105 original-PSCS UploadPool envelope: SOURCE UID provenance travels
// in the SAME original leased span as immutable M100 bytes. No second queue.
// All UIDs MUST originate under the existing PSCS writer mutex. This helper
// does not generate UIDs and never authorizes a packet on its own.
// Experimental opt-in only; not part of M100 wire format.
#pragma once
#include "m100_contract.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
namespace ldb_m105_provenance {
constexpr uint32_t Magic=0x3150554du; // MUP1 (original upload-backed proof)
constexpr uint32_t Version=1;
constexpr uint32_t MaxUidEntries=ldb_m100::MaxRecords;
#pragma pack(push,1)
struct Envelope {
  uint32_t magic=Magic;
  uint32_t version=Version;
  uint32_t bytes=sizeof(Envelope);
  uint32_t uidCount=0;
  uint64_t sessionNonce=0;
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  uint64_t leaseId=0;
  uint64_t blockSequence=0;
  uint64_t firstSequence=0;
  uint32_t blockBytes=0;
  uint32_t reserved=0;
};
#pragma pack(pop)
static_assert(sizeof(Envelope)==64,"M105 original lease envelope ABI");
struct Borrowed {
  Envelope origin{};
  const uint8_t* originalUidBytes=nullptr;
  const uint8_t* block=nullptr;
  uint32_t blockBytes=0;
  uint32_t payloadBytes=0;
  uint32_t grantedCapacity=0; // M100 bytes only, not provenance prefix
};
inline uint32_t prefixBytes(uint32_t n) {
  return n<=MaxUidEntries?uint32_t(sizeof(Envelope)+4u*n):0;
}
// Caller MUST hold original writer mutex and supply UIDs as allocated under
// that mutex. This writes provenance directly to final original UploadPool
// borrowed pages, in a single owner-owned contiguous region.
inline bool writePrefix(uint8_t* finalSpan,uint32_t capacity,
                        const Envelope& e,const uint32_t* originalUids) {
  const uint32_t pre=prefixBytes(e.uidCount);
  if(!finalSpan || !pre || !originalUids || capacity<pre ||
     e.magic!=Magic || e.version!=Version || e.bytes!=sizeof(Envelope) ||
     !e.uidCount || !e.sessionNonce || !e.streamId || !e.deviceEpoch ||
     !e.leaseId || !e.blockBytes || e.reserved!=0 ||
     e.blockBytes>capacity-pre ||
     e.firstSequence>UINT64_MAX-e.uidCount)
    return false;
  std::memcpy(finalSpan,&e,sizeof(e));
  for(uint32_t i=0;i<e.uidCount;++i)
    std::memcpy(finalSpan+sizeof(e)+4*i,originalUids+i,4);
  return true;
}
// x64 Host reads the trusted out-of-band envelope and UID receipt, never
// any opcode/command record. One authoritative DXVK decode still verifies
// all receipt entries by ordinal (including allowed UID gaps).
inline bool borrow(const uint8_t* originalUpload,uint32_t committed,
                   uint32_t originallyGranted,
                   uint64_t expectedSession,uint32_t expectedStream,
                   uint32_t expectedEpoch,uint64_t expectedLease,
                   uint64_t expectedBlockSequence,
                   Borrowed& result) {
  result={};
  if(!originalUpload || committed<sizeof(Envelope) ||
     committed>originallyGranted)return false;
  Envelope e{};std::memcpy(&e,originalUpload,sizeof(e));
  const uint32_t pre=prefixBytes(e.uidCount);
  if(!pre || e.magic!=Magic || e.version!=Version ||
     e.bytes!=sizeof(Envelope) || e.reserved ||
     e.sessionNonce!=expectedSession || e.streamId!=expectedStream ||
     e.deviceEpoch!=expectedEpoch || e.leaseId!=expectedLease ||
     e.blockSequence!=expectedBlockSequence ||
     e.firstSequence>UINT64_MAX-e.uidCount ||
     pre>committed || pre>originallyGranted ||
     e.blockBytes!=committed-pre || !e.blockBytes ||
     e.blockBytes>originallyGranted-pre ||
     e.blockBytes<sizeof(ldb_m100::BlockHeader))
    return false;
  ldb_m100::BlockHeader h{};
  std::memcpy(&h,originalUpload+pre,sizeof(h));
  if(h.magic!=ldb_m100::Magic || h.abi!=ldb_m100::Abi ||
     h.headerBytes!=sizeof(h) ||
     h.sessionNonce!=e.sessionNonce || h.streamId!=e.streamId ||
     h.deviceEpoch!=e.deviceEpoch || h.leaseId!=e.leaseId ||
     h.blockSequence!=e.blockSequence ||
     h.firstSequence!=e.firstSequence || h.recordCount!=e.uidCount ||
     h.requiredCaps!=ldb_m100::SupportedCapabilities ||
     h.flags!=ldb_m100::FlagAsyncNoReply || h.replyCount!=0 ||
     !ldb_m100::envelope(originalUpload+pre,e.blockBytes,h,
                         h.reservedCapacity,ldb_m100::SupportedCapabilities))
    return false;
  result.origin=e;
  result.originalUidBytes=originalUpload+sizeof(Envelope);
  result.block=originalUpload+pre;result.blockBytes=e.blockBytes;
  result.payloadBytes=committed;
  result.grantedCapacity=originallyGranted-pre;
  return true;
}
inline bool originalUid(const Borrowed& b,uint64_t ordinal,uint32_t uid) {
  if(!b.originalUidBytes || ordinal<b.origin.firstSequence ||
     ordinal-b.origin.firstSequence>=b.origin.uidCount)return false;
  const uint32_t index=uint32_t(ordinal-b.origin.firstSequence);
  uint32_t trusted=0;
  std::memcpy(&trusted,b.originalUidBytes+index*4,4);
  return trusted==uid;
}
} // namespace ldb_m105_provenance

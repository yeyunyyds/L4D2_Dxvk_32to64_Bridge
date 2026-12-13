// SPDX-License-Identifier: MIT
// S3 M105 P0: read-only original Host 0xfffc source-stop/frontier precheck.
// This module NEVER authorizes Reset, S_OK, or S3 COM epoch mutation.
// S2/M still MUST produce a genuine authenticated, Host-observable source
// publication-stop record in the ORIGINAL shared channel; it DOES NOT exist
// in the current pinned C53 original queue. A 72B Reset Offer is UNTRUSTED.
// No new queue, memory layout, ABI, pointer, COM or D3D9 calls are added.
#pragma once
#include <cstdint>
#include <limits>
namespace ldb_m102_m105_host_frontier {
enum class ObservationSource : uint8_t {
  CopiedFromRequest=0,
  ReadFromMappedOriginalChannel=1
};
enum class Result : uint8_t {
  Incomplete=0, UntrustedStop=1, ForeignSession=2,
  WrongHead=3, OldWriterNotSealed=4, MissingPublisherCoverage=5,
  FuturePublication=6, ResourceBusy=7, ChangedDuringScan=8,
  ReadOnlyConsistent=9
};
// Four real pinned C53 native writers (NOT StateMessage/StatePacket).
constexpr uint32_t AllKnownWriters=0x0fu;
struct Stop {
  uint64_t sessionNonce=0,hostDeviceId=0;
  uint32_t streamId=0,deviceEpoch=0,originalX86Device=0;
  uint32_t offerUid=0,nextUid=0;
  uint64_t offerOrdinal=0,stopGeneration=0;
  uint64_t producerPublished=0;
  uint32_t coveredPublishers=0;
  ObservationSource origin=ObservationSource::CopiedFromRequest;
  bool originalWriterSealed=false,writerReservationsEmpty=false;
};
struct Head {
  uint64_t sessionNonce=0,hostDeviceId=0;
  uint32_t streamId=0,deviceEpoch=0,originalX86Device=0;
  uint32_t originalUid=0;
  uint64_t originalOrdinal=0,readerBlockSequence=0,producerPublished=0;
  uint16_t opcode=0xffffu;
  bool actualOwnedHead=false,finalRecord=false;
  bool writerSide=false,externalBorrow=false;
};
inline bool equalStop(const Stop& a,const Stop& b) noexcept {
  return a.sessionNonce==b.sessionNonce &&
    a.hostDeviceId==b.hostDeviceId &&
    a.streamId==b.streamId && a.deviceEpoch==b.deviceEpoch &&
    a.originalX86Device==b.originalX86Device &&
    a.offerUid==b.offerUid && a.nextUid==b.nextUid &&
    a.offerOrdinal==b.offerOrdinal &&
    a.stopGeneration==b.stopGeneration &&
    a.producerPublished==b.producerPublished &&
    a.coveredPublishers==b.coveredPublishers &&
    a.origin==b.origin &&
    a.originalWriterSealed==b.originalWriterSealed &&
    a.writerReservationsEmpty==b.writerReservationsEmpty;
}
inline Result checkStopAndHead(const Stop& s,const Head& h) noexcept {
  // This enum is a hint for a REAL Host-mapped reader implementation;
  // passing a fabricated Stop with this label is NEVER authentication.
  if(s.origin!=ObservationSource::ReadFromMappedOriginalChannel)
    return Result::UntrustedStop;
  if(!s.sessionNonce || !s.hostDeviceId || !s.streamId ||
     !s.deviceEpoch || !s.originalX86Device || !s.stopGeneration ||
     s.sessionNonce!=h.sessionNonce || s.hostDeviceId!=h.hostDeviceId ||
     s.streamId!=h.streamId || s.deviceEpoch!=h.deviceEpoch ||
     s.originalX86Device!=h.originalX86Device)
    return Result::ForeignSession;
  if(!h.actualOwnedHead || h.writerSide || h.externalBorrow ||
     h.opcode!=0xfffcu || !h.finalRecord ||
     !s.offerUid || s.offerUid==UINT32_MAX ||
     !h.originalUid || h.originalUid!=s.offerUid ||
     h.originalOrdinal!=s.offerOrdinal ||
     h.readerBlockSequence==UINT64_MAX)
    return Result::WrongHead;
  if(!s.originalWriterSealed || !s.writerReservationsEmpty)
    return Result::OldWriterNotSealed;
  if((s.coveredPublishers&AllKnownWriters)!=AllKnownWriters)
    return Result::MissingPublisherCoverage;
  if(s.nextUid!=s.offerUid+uint32_t(1))
    return Result::WrongHead;
  // Host actual original reader and source shared publication frontier
  // must BOTH observe this 0xfffc last block, and no later publication.
  if(h.readerBlockSequence+uint64_t(1)!=h.producerPublished ||
     h.producerPublished!=s.producerPublished)
    return Result::FuturePublication;
  return Result::ReadOnlyConsistent;
}
// S3 does not obtain ownership of the original C53 writer or its mutex.
// Calls supplied by M/S2 MUST read the actual Host mapping with acquire
// semantics, on the original single-owner Host reader thread. HostPool
// must use the existing read-head Lease/m_refs/m_pins exhaustive scan.
// Never make S_OK from ReadOnlyConsistent: no proof that the source STOP
// remains enforced after returning, and the source of the observation
// still needs independently reviewed authentication/integrity.
template<class HostMappedStopReader,class HostPoolReader>
Result auditReadOnlyTwoSnapshots(const Head& h,
                                 HostMappedStopReader&& readOriginalStop,
                                 HostPoolReader&& actualOriginalPoolDrained) {
  Stop before{},after{};
  if(!readOriginalStop(before))
    return Result::Incomplete;
  const auto first=checkStopAndHead(before,h);
  if(first!=Result::ReadOnlyConsistent)return first;
  if(!actualOriginalPoolDrained())
    return Result::ResourceBusy;
  if(!readOriginalStop(after))
    return Result::Incomplete;
  if(!equalStop(before,after))
    return Result::ChangedDuringScan;
  return checkStopAndHead(after,h);
}
} // namespace ldb_m102_m105_host_frontier

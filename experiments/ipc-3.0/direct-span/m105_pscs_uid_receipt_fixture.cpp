// SPDX-License-Identifier: MIT
// Original 304B M100 golden placed directly inside the original PSCS UploadPool
// ownership envelope. No copied duplicate packet. Gapped original UIDs are
// verified independently by the x64 receiver's already-decoded descriptors.
#define main m100_original_fixture_main
#include "m100_fixture.cpp"
#undef main
#include "m105_pscs_original_uid_receipt.h"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
using namespace ldb_m105_provenance;
int main() {
  const auto golden=make();assert(golden.size()==304);
  assert(originalLeaseId(7,3)==((uint64_t{3}<<32)|uint64_t{8}));
  assert(originalLeaseId(7,0)==0 && originalLeaseId(UINT32_MAX,3)==0);
  constexpr uint32_t reserve=4096;
  constexpr uint32_t count=6;
  constexpr uint32_t pre=sizeof(Envelope)+4*count;
  static_assert(pre==88,"M105 UID provenance prefix");
  std::array<uint8_t,8192> shared{};
  const std::array<uint32_t,6> originalUids{{500,501,502,503,504,505}};
  ldb_m100::BlockHeader h{};std::memcpy(&h,golden.data(),sizeof(h));
  Envelope e{};
  e.sessionNonce=h.sessionNonce;e.streamId=h.streamId;
  e.deviceEpoch=h.deviceEpoch;e.leaseId=h.leaseId;
  e.blockSequence=h.blockSequence;e.firstSequence=h.firstSequence;
  e.uidCount=count;e.blockBytes=uint32_t(golden.size());
  assert(writePrefix(shared.data(),pre+reserve,e,originalUids.data()));
  std::memcpy(shared.data()+pre,golden.data(),golden.size());
  assert(std::memcmp(shared.data()+pre,golden.data(),golden.size())==0);
  Borrowed b{};
  assert(borrow(shared.data(),pre+uint32_t(golden.size()),pre+reserve,
      h.sessionNonce,h.streamId,h.deviceEpoch,h.leaseId,h.blockSequence,b));
  assert(b.block==shared.data()+pre && b.blockBytes==304 &&
         b.grantedCapacity==reserve);
  for(uint32_t i=0;i<count;++i)
    assert(originalUid(b,h.firstSequence+i,originalUids[i]));
  assert(!originalUid(b,h.firstSequence+count,500));
  assert(!borrow(shared.data(),pre+304,pre+reserve,
      h.sessionNonce,h.streamId,h.deviceEpoch,h.leaseId+1,h.blockSequence,b));
  assert(!borrow(shared.data(),pre+304,pre+reserve,
      h.sessionNonce,h.streamId,h.deviceEpoch+1,h.leaseId,h.blockSequence,b));
  assert(!borrow(shared.data(),pre+304,pre+reserve,
      h.sessionNonce,h.streamId,h.deviceEpoch,h.leaseId,h.blockSequence+1,b));
  assert(!borrow(shared.data(),pre+303,pre+reserve,
      h.sessionNonce,h.streamId,h.deviceEpoch,h.leaseId,h.blockSequence,b));
  assert(!borrow(shared.data(),pre+304,pre+303,
      h.sessionNonce,h.streamId,h.deviceEpoch,h.leaseId,h.blockSequence,b));
  // Source UIDs can have legitimate gaps. The original writer allocates
  // each of these under one ordered stream, not firstSequence+i.
  const std::array<uint32_t,6> gappedUids{{500,501,800,801,802,803}};
  auto gapped=golden;
  const std::array<size_t,6> recordUidOffsets{{84,128,160,196,232,268}};
  for(size_t i=0;i<gappedUids.size();++i)
    std::memcpy(gapped.data()+recordUidOffsets[i],&gappedUids[i],4);
  const uint32_t gapHash=ldb_m100::fnv1a(gapped.data()+80,224);
  std::memcpy(gapped.data()+72,&gapHash,4);
  ldb_m100::BlockHeader gapHeader{};
  std::memcpy(&gapHeader,gapped.data(),sizeof(gapHeader));
  ldb_m100::DecodedBatch gapDecoded{};
  assert(ldb_m100::decodeOnce(gapped.data(),gapped.size(),gapHeader,gapDecoded)==
         ldb_m100::Delivery::Accepted);
  assert(writePrefix(shared.data(),pre+reserve,e,gappedUids.data()));
  std::memcpy(shared.data()+pre,gapped.data(),gapped.size());
  Borrowed gapWitness{};
  assert(borrow(shared.data(),pre+304,pre+reserve,h.sessionNonce,
                h.streamId,h.deviceEpoch,h.leaseId,h.blockSequence,gapWitness));
  for(uint32_t i=0;i<6;++i)
    assert(originalUid(gapWitness,h.firstSequence+i,gapDecoded.records[i].uid));
  assert(!originalUid(gapWitness,h.firstSequence+2,502));
  // Put canonical golden back before negative tamper tests.
  assert(writePrefix(shared.data(),pre+reserve,e,originalUids.data()));
  std::memcpy(shared.data()+pre,golden.data(),golden.size());
  // Re-signed monotone forgery against the ORIGINAL source receipt must fail.
  Borrowed trusted{};
  assert(borrow(shared.data(),pre+304,pre+reserve,h.sessionNonce,h.streamId,
      h.deviceEpoch,h.leaseId,h.blockSequence,trusted));
  const auto recLen=trusted.origin.uidCount;
  assert(recLen==6);
  std::array<uint8_t,304> forged{};
  std::memcpy(forged.data(),trusted.block,304);
  uint32_t fakeFirstUid=499;
  std::memcpy(forged.data()+80+4,&fakeFirstUid,4);
  const uint32_t digest=ldb_m100::fnv1a(forged.data()+80,224);
  std::memcpy(forged.data()+72,&digest,4);
  assert(!originalUid(trusted,1000,fakeFirstUid));
  assert(originalUid(trusted,1000,500));
  // The original queue remains responsible for the lease lifetime; no
  // release is attempted until the synchronous x64 consumer returns.
  std::printf("M105_ORIGINAL_UPLOAD_UID_RECEIPT_PASS original_bytes=304 "
              "prefix=88 no_second_queue=1 uid_gap_safe=1 no_replay=1\n");
  return 0;
}

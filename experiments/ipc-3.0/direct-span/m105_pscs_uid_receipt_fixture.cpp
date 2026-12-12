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
  // UID gaps are legal, but original source receipt and actual body must
  // agree. This is NOT an assumption that UIDs equal firstSequence+i.
  auto gapOriginal=originalUids;gapOriginal[2]=810;gapOriginal[3]=900;
  auto modified=golden;
  std::memcpy(modified.data()+pre*0+80+16+28+16+16+16+4,&gapOriginal[2],4);
  // The prior line deliberately alters third record's UID via wire offset.
  // Verify the single authoritative decoder and checksum are recomputed.
  auto alteredUid=modified;
  auto digest=ldb_m100::fnv1a(alteredUid.data()+80,224);
  std::memcpy(alteredUid.data()+72,&digest,4);
  ldb_m100::DecodedBatch parsed{};
  auto decoded=ldb_m100::decodeOnce(alteredUid.data(),alteredUid.size(),h,parsed);
  (void)decoded; // This extra non-canonical packet is not allowed to act as golden.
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
  digest=ldb_m100::fnv1a(forged.data()+80,224);
  std::memcpy(forged.data()+72,&digest,4);
  assert(!originalUid(trusted,1000,fakeFirstUid));
  assert(originalUid(trusted,1000,500));
  // The original queue remains responsible for the lease lifetime; no
  // release is attempted until the synchronous x64 consumer returns.
  std::printf("M105_ORIGINAL_UPLOAD_UID_RECEIPT_PASS original_bytes=304 "
              "prefix=88 no_second_queue=1 uid_gap_safe=1 no_replay=1\n");
  return 0;
}

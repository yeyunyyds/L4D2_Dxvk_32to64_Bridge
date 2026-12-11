// SPDX-License-Identifier: MIT
// C45 Host read-only scan of an already-owned PSCS block. CPU-only candidate:
// this is NOT a second consumer and never advances shared credits/UIDs.
#pragma once
#include "pscs_dxvk_batch_probe.h"
#include <cstdint>
#include <cstring>

namespace ldb_c45 {
enum class Scan : uint32_t { Ready, NoCandidate, Malformed };
struct BorrowedPrefix {
  const uint8_t* address = nullptr;
  uint32_t bytes = 0;
  uint32_t records = 0;
  uint32_t object = 0;
  uint32_t firstUid = 0;
  uint32_t lastUid = 0;
};
// caller owns block, holds its EXISTING reader mutex and must synchronously
// release/reject the borrowed prefix before publishing a credit.
inline Scan scanSetters(const uint8_t* data, uint32_t availableBytes,
                       uint32_t remainingRecords, uint32_t maxRecords,
                       BorrowedPrefix& output) {
  output = {};
  if (!data || !remainingRecords || !maxRecords) return Scan::NoCandidate;
  uint32_t offset = 0;
  uint32_t count = 0;
  while(count < remainingRecords && count < maxRecords) {
    if (offset > availableBytes ||
        availableBytes-offset < sizeof(ldb_c44::NativeHeader))
      return Scan::Malformed;
    ldb_c44::NativeHeader h{};
    std::memcpy(&h, data+offset,sizeof(h));
    // A non-supported record is an immutable boundary: the old Host
    // reader must resume with this record, not discard it.
    if(h.lane != ldb_c44::NativeLane ||
       (h.opcode != 105 && h.opcode != 117) ||
       (count && h.object != output.object))
      break;
    const uint32_t expected = h.opcode == 105 ? 8u : 12u;
    if (!h.uid || h.bytes != expected ||
        h.bytes > availableBytes-offset-sizeof(h))
      return Scan::Malformed;
    if (!count) {
      output.address=data;
      output.object=h.object;
      output.firstUid=h.uid;
    }
    output.lastUid=h.uid;
    offset += sizeof(h)+h.bytes;
    count++;
  }
  output.bytes=offset;
  output.records=count;
  return count ? Scan::Ready : Scan::NoCandidate;
}
} // namespace ldb_c45

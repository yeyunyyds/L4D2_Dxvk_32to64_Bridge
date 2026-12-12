// SPDX-License-Identifier: MIT
// S2 FR3: opt-in, x86 Client only, no graphics or IPC side effects.
// This header is never enabled in either Host. The same physical packets,
// UID allocation and original HRESULT path remain authoritative.
#pragma once
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT
#include "s2_client_capture_ring.h"

namespace ldb_s2_fr3 {
using ldb_s2::Op;
inline ldb_s2::CaptureRing<2,false>& recorder() noexcept {
  // 2 preallocated diagnostic slots, detail disabled at compile time.
  // Static initialization is C++11 thread safe; once per x86 module.
  static ldb_s2::CaptureRing<2,false> singleton;
  return singleton;
}
inline void original(Op op) noexcept {recorder().originalApi(op);}
inline void existingSkip(Op op) noexcept {recorder().existingSkip(op);}
inline void physical(uint32_t realBlockBytes) noexcept {
  (void)recorder().publishedBlock(realBlockBytes);
}
// Only called under the original DeviceBridge writer mutex after a complete
// command finish succeeded; a recorded command is NOT necessarily a published
// PSCS block yet (block bytes are tracked at the separate writer commit).
inline bool committed(Op op,uint32_t uid,uint32_t object) noexcept {
  ldb_s2::Record rec{};
  rec.op=op;rec.uid=uid;rec.device=object;
  rec.wireMeasured=false;rec.hresultMeasured=false;
  (void)recorder().record(rec);
  static uint32_t committedSinceLog=0; // existing writer mutex only
  return (++committedSinceLog & 0xffffu)==0;
}
inline ldb_s2::CaptureRing<2,false>::ExactCounters summary() noexcept {
  // Invoke under the *original* writer mutex, not from arbitrary API thread.
  return recorder().exactSnapshot();
}
} // namespace ldb_s2_fr3
#endif

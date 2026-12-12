// SPDX-License-Identifier: MIT
// S2 FR3: opt-in, x86 Client only, no graphics or IPC side effects.
// This header is never enabled in either Host. The same physical packets,
// UID allocation and original HRESULT path remain authoritative.
#pragma once
#if defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT
#include "s2_client_capture_ring.h"
#include <optional> // Only a sampled checkpoint constructs the large snapshot.
#include <cstdlib>  // Portable fallback tests only.
#if defined(_WIN32)
// The actual public Bridge Client config is already loaded before D3D9 calls.
// Using the same Config option as other real Client toggles avoids Steam
// environment inheritance ambiguity and permits bridge.conf-only A/A.
#include "../config/config.h"
#endif

namespace ldb_s2_fr3 {
using ldb_s2::Op;
// Same compiled x86 Client and Hosts for OFF/ON A/A: an explicit process
// environment setting enables observation, with an immutable one-time read.
// A standard Client installation remains without this compile-time module.
inline bool enabled() noexcept {
  static const bool active=[]() noexcept {
#if defined(_WIN32)
    // Actual game build: one immutable per-process option. Default OFF.
    // Do not call Config on the hot command path after this first latch.
    try {
      return bridge_util::Config::getOption<bool>("client.s2Fr6Counters",false);
    } catch (...) {
      return false; // Invalid/missing config cannot enable diagnostics.
    }
#else
    // Independent Linux source fixture uses the strict equivalent env gate.
    const char* v=std::getenv("LDB_S2_CLIENT_COUNTERS");
    return v && v[0]=='1' && v[1]=='\0';
#endif
  }();
  return active;
}
inline ldb_s2::CaptureRing<2,false>& recorder() noexcept {
  // 2 preallocated diagnostic slots, detail disabled at compile time.
  // Static initialization is C++11 thread safe; once per x86 module.
  static ldb_s2::CaptureRing<2,false> singleton;
  return singleton;
}
inline void original(Op op) noexcept {
  if(enabled())recorder().originalApi(op);
}
inline void existingSkip(Op op) noexcept {
  if(enabled())recorder().existingSkip(op);
}
// Different PSCS writer queues (Device/Module/response) can have *different*
// original mutexes. Their physical block totals MUST NOT mutate the
// Device-only recorder's writer-owned non-atomic ExactCounters.
inline std::atomic<uint64_t>& physicalBlocks() noexcept {
  static std::atomic<uint64_t> value{0};return value;
}
inline std::atomic<uint64_t>& physicalBytes() noexcept {
  static std::atomic<uint64_t> value{0};return value;
}
inline void physical(uint32_t realBlockBytes) noexcept {
  if(!enabled())return;
  physicalBlocks().fetch_add(1,std::memory_order_relaxed);
  physicalBytes().fetch_add(realBlockBytes,std::memory_order_relaxed);
}
// Only called under the original DeviceBridge writer mutex after a complete
// command finish succeeded; a recorded command is NOT necessarily a published
// PSCS block yet (block bytes are tracked at the separate writer commit).
inline bool committed(Op op,uint32_t uid,uint32_t object) noexcept {
  if(!enabled())return false;
  ldb_s2::Record rec{};
  rec.op=op;rec.uid=uid;rec.device=object;
  rec.wireMeasured=false;rec.hresultMeasured=false;
  (void)recorder().record(rec);
  static uint32_t committedSinceLog=0; // existing writer mutex only
  return (++committedSinceLog & 0xffffu)==0;
}
// FR4: bounded source-command checkpoints. These are *queued* Reset and
// Present commands, NEVER proof of completed Reset or displayed frames.
// Caller holds the same original Device writer mutex as committed().
enum class CheckpointReason : uint32_t {
  None=0,Volume=1,FirstPresent=2,PeriodicPresent=3,ResetQueued=4,
  DestroyQueued=5
};
struct Checkpoint {
  CheckpointReason reason=CheckpointReason::None;
  uint32_t queuedResetEpoch=0;
  uint32_t queuedPresentCount=0;
};
inline Checkpoint checkpoint(bool present,bool reset,bool destroy,
                             bool volume) noexcept {
  if(!enabled())return {};
  static uint32_t resets=0, presents=0; // Device writer mutex only
  Checkpoint result{};
  if(reset) ++resets;
  if(present) ++presents;
  result.queuedResetEpoch=resets;
  result.queuedPresentCount=presents;
  // Give teardown and queued Reset priority over a coincident volume tick.
  if(destroy) result.reason=CheckpointReason::DestroyQueued;
  else if(reset) result.reason=CheckpointReason::ResetQueued;
  else if(present && presents==1) result.reason=CheckpointReason::FirstPresent;
  else if(present && ((presents&255u)==0))
    result.reason=CheckpointReason::PeriodicPresent;
  else if(volume)result.reason=CheckpointReason::Volume;
  return result;
}
inline ldb_s2::CaptureRing<2,false>::ExactCounters summary() noexcept {
  // Device queued records use Device's original writer lock. The physical
  // counters are separately atomic because other original PSCS writers may
  // publish under their own independent mutex. Snapshot may be non-atomic
  // across all queues; this is NOT a frame boundary.
  auto counts=recorder().exactSnapshot();
  counts.actualBlocks=physicalBlocks().load(std::memory_order_relaxed);
  counts.actualBlockBytes=physicalBytes().load(std::memory_order_relaxed);
  return counts;
}
} // namespace ldb_s2_fr3
#endif

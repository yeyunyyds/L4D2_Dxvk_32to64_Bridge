// SPDX-License-Identifier: MIT
#pragma once
#include "m105_s2_native_draw_epoch.h"
namespace ldb_m105_s2 {
struct LiveDrawCoverage {
  NativeDrawCut native{};
  PublishedWindow typed{};
  uint32_t cutUid=0;
  bool valid=false;
};
// Caller holds the ONE original DeviceBridge writer mutex. No inference
// of physical Host dequeue, GPU completion, unsupported Draw APIs or FPS.
inline LiveDrawCoverage liveDrawCoverage(const NativeDrawEpoch& native,
    const WriterEpochPublications& typed,uint32_t uid) noexcept {
  LiveDrawCoverage out{};
  out.cutUid=uid;
  if(!native.readLive(out.native) || typed.incomplete() ||
     uid<out.native.startUid ||
     ((out.native.indexed || out.native.nonindexed) && uid<out.native.lastUid))
    return out;
  // A zero count is valid only for a real active, authenticated native
  // window and no unmatched OPEN typed window.
  out.typed.key=out.native.key;
  for(unsigned i=0;i<typed.windows();++i) {
    PublishedWindow w{};
    if(!typed.read(i,w))return out;
    if(w.key==out.native.key) {
      if(w.complete || (w.count &&
          (w.firstUid<out.native.startUid || w.lastUid>uid)))return out;
      out.typed=w;
    } else if(!w.complete) return out;
  }
  if(out.typed.count && (out.native.indexed || out.native.nonindexed) &&
     out.typed.lastUid==out.native.lastUid)return out;
  const uint64_t available=uint64_t(uid)-out.native.startUid+1;
  if(out.native.indexed>available ||
     out.native.nonindexed>available-out.native.indexed ||
     out.typed.count>available-out.native.indexed-out.native.nonindexed)
    return out;
  out.valid=true;
  return out;
}
} // namespace ldb_m105_s2

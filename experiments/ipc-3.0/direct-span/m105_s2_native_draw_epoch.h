// SPDX-License-Identifier: MIT
#pragma once
#include "m105_s2_writer_epoch_publications.h"
#include <limits>
namespace ldb_m105_s2 {
// Same original DeviceBridge writer mutex for arm, native submit result and
// verified drain. No observer lock, allocation, command, retry or API change.
struct NativeDrawCut {
  PublishedKey key{};
  uint32_t startUid=0, drainUid=0, firstUid=0,lastUid=0;
  uint64_t indexed=0, nonindexed=0;
  bool valid=false;
};
class NativeDrawEpoch {
  NativeDrawCut cut_{};
  bool active_=false, invalid_=false;
public:
  bool begin(PublishedKey key,uint32_t startUid) noexcept {
    if(active_ || !key.valid() || invalid_ ||
       (cut_.key.valid() && (key.source!=cut_.key.source ||
        key.stream!=cut_.key.stream || key.epoch<=cut_.key.epoch ||
        key.session==cut_.key.session || startUid<=cut_.drainUid))) {
      invalid_=true; return false;
    }
    cut_={};cut_.key=key;cut_.startUid=startUid;active_=true;
    return true;
  }
  void note(uint64_t source,uint32_t uid,bool indexed,bool ok) noexcept {
    if(!active_ || source!=cut_.key.source || invalid_)return;
    if(!ok || uid<cut_.startUid ||
       ((cut_.indexed || cut_.nonindexed) && uid<=cut_.lastUid)) {
      invalid_=true;return;
    }
    auto& n=indexed?cut_.indexed:cut_.nonindexed;
    if(n==std::numeric_limits<uint64_t>::max()) {invalid_=true;return;}
    if(!cut_.indexed && !cut_.nonindexed)cut_.firstUid=uid;
    cut_.lastUid=uid;++n;
  }
  bool close(PublishedKey key,uint32_t drainUid,NativeDrawCut& out) noexcept {
    if(!active_ || invalid_ || !(cut_.key==key) || drainUid<cut_.startUid ||
       ((cut_.indexed || cut_.nonindexed) && drainUid<=cut_.lastUid)) {
      invalid_=true;return false;
    }
    cut_.valid=true;cut_.drainUid=drainUid;out=cut_;active_=false;return true;
  }
};
inline NativeDrawEpoch& originalNativeDrawEpoch() noexcept {
  static NativeDrawEpoch observer{};
  return observer;
}
} // namespace ldb_m105_s2

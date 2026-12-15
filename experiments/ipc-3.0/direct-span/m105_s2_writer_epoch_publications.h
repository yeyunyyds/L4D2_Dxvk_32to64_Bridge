// SPDX-License-Identifier: MIT
#pragma once
#include <cstdint>
#include <limits>

namespace ldb_m105_s2 {
struct PublishedKey {
  uint64_t session=0, source=0;
  uint32_t stream=0, epoch=0;
  bool valid() const noexcept { return session && source && stream && epoch; }
  bool operator==(const PublishedKey& o) const noexcept {
    return session==o.session && source==o.source && stream==o.stream && epoch==o.epoch;
  }
};
struct PublishedWindow {
  PublishedKey key{};
  uint64_t count=0;
  uint32_t firstUid=0, lastUid=0;
  bool complete=false; // authenticated source publication cut only
  uint32_t drainUid=0;
};
enum class PublicationNote { Counted, Sample, Unattributed };
// All calls require the existing original DeviceBridge writer mutex.
// The observer never changes a transport result, waits or recycles a slot.
// Fixed storage: on exhaustion the observation is explicitly incomplete.
class WriterEpochPublications {
  static constexpr unsigned Capacity=16;
  PublishedWindow windows_[Capacity]{};
  unsigned used_=0;
  bool incomplete_=false;
public:
  PublicationNote note(PublishedKey key, uint32_t uid, PublishedWindow& sample) noexcept {
    if (!key.valid()) { incomplete_=true; return PublicationNote::Unattributed; }
    PublishedWindow* w=nullptr;
    // Healthy path: only compare the latest key, no per-Draw scan.
    if (used_ && windows_[used_-1].key==key) w=&windows_[used_-1];
    else {
      for(unsigned i=0;i<used_;++i) if(windows_[i].key==key) {
        // Returning to an older observed key is not a valid new window.
        incomplete_=true; return PublicationNote::Unattributed;
      }
      if(used_==Capacity) { incomplete_=true; return PublicationNote::Unattributed; }
      w=&windows_[used_++];
      w->key=key;
      w->firstUid=uid;
    }
    if(w->complete || (w->count && uid<=w->lastUid)) {
      incomplete_=true; return PublicationNote::Unattributed;
    }
    if(w->count==std::numeric_limits<uint64_t>::max()) {
      incomplete_=true; return PublicationNote::Unattributed;
    }
    w->lastUid=uid;
    ++w->count;
    if(w->count==1 || w->count==2 || w->count==64 || w->count==1024 ||
       w->count==16384 || w->count==65536 || w->count==262144 || w->count==1048576) {
      sample=*w;
      return PublicationNote::Sample;
    }
    return PublicationNote::Counted;
  }
  // Called only inside authenticated original old-drain ACK callback under
  // the same writer mutex, after source receipt revocation succeeds.
  // No new publisher can enter until real backend Reset completion.
  bool closeAtVerifiedDrain(PublishedKey key,uint32_t drainUid,
                            PublishedWindow& out) noexcept {
    if(!key.valid() || incomplete_) { incomplete_=true; return false; }
    PublishedWindow* w=nullptr;
    if(used_ && windows_[used_-1].key==key) w=&windows_[used_-1];
    else {
      for(unsigned i=0;i<used_;++i) if(windows_[i].key==key) {
        incomplete_=true; return false;
      }
      if(used_==Capacity || (used_ && !windows_[used_-1].complete)) {
        incomplete_=true; return false;
      }
      // A genuinely authenticated zero-publication epoch still has a cut.
      w=&windows_[used_++];
      w->key=key;
    }
    if(w->complete || (w->count && drainUid<=w->lastUid)) {
      incomplete_=true; return false;
    }
    w->complete=true;
    w->drainUid=drainUid;
    out=*w;
    return true;
  }
  bool incomplete() const noexcept { return incomplete_; }
  unsigned windows() const noexcept { return used_; }
  bool read(unsigned i, PublishedWindow& out) const noexcept {
    if(i>=used_) return false;
    out=windows_[i];
    return true;
  }
};
// Shared by the actual typed writer and old-drain callback. This is an
// observer of the one original DeviceBridge writer, not a second queue.
inline WriterEpochPublications& originalWriterEpochPublications() noexcept {
  static WriterEpochPublications ledger{};
  return ledger;
}
} // namespace ldb_m105_s2

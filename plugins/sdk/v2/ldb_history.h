// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// One instance per device and stream. Serialize calls on the dispatch thread.
// Slot index identifies plugin-owned immutable snapshot storage. Keep the
// instance alive across resets. Advance epoch on device or swapchain change.
// Completion predicates must be non-reentrant, returning true only on proven
// final completion. Errors and timeouts quarantine slots. A successful test
// consumes the proof (e.g. call gpu->release after gpu->completion == S_OK).
namespace ldb {
template<unsigned Capacity=4, unsigned Readers=16>
class History {
  static_assert(Capacity && Readers, "empty history");
  struct Slot {
    uint64_t epoch, frame, producer;
    bool reserved, retired;
  } slots[Capacity]{};
  struct Reader { uint64_t token, finalProof; unsigned slot; } readers[Readers]{};
  uint64_t epoch=0, serial=1, newest=0;
public:
  History()=default;
  History(const History&)=delete;
  History& operator=(const History&)=delete;
  bool advance(uint64_t generation) {
    if (generation<=epoch) return false;
    epoch=generation;
    newest=0;
    for (auto& s:slots) if (s.epoch) s.retired=true;
    return true;
  }
  // Reserve before submitting. Drop incoming frames when all slots are busy.
  bool reserve(uint64_t generation,uint64_t frame,unsigned& index) {
    if (!generation || generation!=epoch || frame<=newest) return false;
    for (unsigned i=0;i<Capacity;++i) if (!slots[i].epoch) {
      slots[i]={epoch,frame,0,true,false};
      newest=frame;
      index=i;
      return true;
    }
    return false;
  }
  // Exactly once per reservation. Pass zero for no submission, and
  // publish=false with the producer token for a partial submission.
  bool commit(unsigned i,uint64_t generation,uint64_t frame,uint64_t proof,bool publish) {
    if (i>=Capacity) return false;
    auto& s=slots[i];
    if (!s.reserved || s.epoch!=generation || s.frame!=frame) return false;
    s.reserved=false;
    s.producer=proof;
    if (!publish || !proof) s.retired=true;
    return true;
  }
  uint64_t acquire(uint64_t generation,uint64_t frame,unsigned& index) {
    if (!serial || !generation || generation!=epoch) return 0;
    for (unsigned i=0;i<Capacity;++i) {
      auto& s=slots[i];
      if (s.epoch!=epoch || s.frame!=frame || s.reserved || s.retired || s.producer) continue;
      for (auto& r:readers) if (!r.token) {
        index=i;
        r={serial++,0,i};
        return r.token;
      }
    }
    return 0;
  }
  // Zero is legal only for CPU-only readers or already completed work.
  bool release(uint64_t token,uint64_t finalProof) {
    for (auto& r:readers) if (token && r.token==token && !r.finalProof) {
      if (finalProof) r.finalProof=finalProof;
      else r={};
      return true;
    }
    return false;
  }
  void retireThrough(uint64_t generation,uint64_t frame) {
    for (auto& s:slots) if (s.epoch==generation && s.frame<=frame) s.retired=true;
  }
  template<class ProducerDone,class ReaderDone,class Recycle>
  void poll(ProducerDone produced,ReaderDone consumed,Recycle recycle) {
    for (auto& r:readers) if (r.finalProof && consumed(r.finalProof)) r={};
    for (unsigned i=0;i<Capacity;++i) {
      auto& s=slots[i];
      if (!s.epoch || s.reserved) continue;
      if (s.producer && produced(s.producer)) s.producer=0;
      if (!s.retired || s.producer) continue;
      bool held=false;
      for (auto& r:readers) if (r.token && r.slot==i) held=true;
      if (!held) {
        recycle(i);
        s={};
      }
    }
  }
};
}

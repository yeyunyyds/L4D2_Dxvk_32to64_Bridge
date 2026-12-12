// SPDX-License-Identifier: MIT
// S2-FR1: bounded, single-publisher/single-consumer read-only Client events.
// The producer must be under the ORIGINAL Bridge writer mutex. NO additional
// lock, heap allocation, spin, raw source pointer, wire modification or UID
// allocation is performed here. Consumer can analyze off the game thread.
#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <type_traits>
#include "s2_client_publication_audit.h"

namespace ldb_s2 {
enum class CaptureKind : uint8_t {
  Published, Failed, PhysicalBlock, Forced, CostSample, LocalBarrier, Count
};
struct CaptureEvent {
  CaptureKind kind=CaptureKind::Published;
  uint64_t sequence=0;
  uint64_t sessionTag=0; // caller-provided synthetic, not a process pointer
  uint32_t frame=0,resetEpoch=0;
  Record record{};
  uint64_t value=0; // physical bytes, sampled nanoseconds, else zero
  uint8_t subtype=0; // Cost, ForceReason or Fence, never an IPC opcode
};

// Single-producer, single-consumer: one original publication mutex owner at
// a time; one independent observer drain thread. Other Client API threads
// use PublicationAudit's separate atomic raw/skip counters, not this ring.
// Power-of-two capacity; no heap, blocking, waiting or malloc in tryPush.
// All source identities remain x86-local scalar copies. Never capture data
// payload pointers or COM interfaces in these events.
template<size_t Capacity=2048,bool Detailed=true>
class CaptureRing {
  static_assert(Capacity>=2 && (Capacity&(Capacity-1))==0,
                "S2 ring capacity must be power-of-two and at least two");
  static_assert(std::is_trivially_copyable<CaptureEvent>::value,
                "S2 event must be safely copied as a value");
  std::array<CaptureEvent,Capacity> slots_{};
  alignas(64) std::atomic<uint64_t> write_{0};
  alignas(64) std::atomic<uint64_t> read_{0};
  // Only writer touches serial_. It advances even when ring overflows so
  // downstream sees a hole before the next accepted event.
  uint64_t serial_=0;
  uint64_t sessionTag_=0;
  uint32_t frame_=0,resetEpoch_=0;
  std::atomic<uint64_t> dropped_{0};
  std::atomic<uint64_t> highWater_{0};
  std::atomic<uint64_t> consumerFailures_{0};
  std::atomic<bool> closed_{false};
  // API setters can arrive on threads distinct from the original PSCS
  // publisher. Track pre-dedup entry and true original Client skip by
  // opcode independently of this ring's single-writer detailed sequence.
  std::array<std::atomic<uint64_t>,static_cast<size_t>(Op::Count)> rawCalls_{};
  std::array<std::atomic<uint64_t>,static_cast<size_t>(Op::Count)> preexistingSkips_{};
  // Writer-owned counters are updated BEFORE lossy diagnostic enqueue.
  // The original writer mutex is the only synchronization mechanism.
  // They therefore remain exact even if the detailed event ring is full.
public:
  struct ExactCounters {
    uint64_t published=0,failed=0,logicalBytes=0;
    uint64_t measuredWireBytes=0,wireMeasured=0,wireUnknown=0;
    uint64_t actualBlocks=0,actualBlockBytes=0;
    uint64_t observedHresults=0;
    uint64_t originalApiCalls=0,existingClientSkipped=0;
    std::array<uint64_t,static_cast<size_t>(Op::Count)> originalByOp{};
    std::array<uint64_t,static_cast<size_t>(Op::Count)> existingSkippedByOp{};
    std::array<uint64_t,static_cast<size_t>(Op::Count)> op{};
    std::array<uint64_t,static_cast<size_t>(ForceReason::Count)> forced{};
    std::array<Metric,static_cast<size_t>(Cost::Count)> costs{};
  };
private:
  ExactCounters exact_{};
  // Only the independent observer thread touches these fields.
  uint64_t consumerSequence_=0,seenDropped_=0;
  bool haveConsumerSequence_=false;

  bool push(CaptureEvent event) noexcept {
    event.sequence=serial_++;
    if(closed_.load(std::memory_order_acquire)) {
      dropped_.fetch_add(1,std::memory_order_release);
      return false;
    }
    event.sessionTag=sessionTag_;event.frame=frame_;
    event.resetEpoch=resetEpoch_;
    const uint64_t head=write_.load(std::memory_order_relaxed);
    const uint64_t tail=read_.load(std::memory_order_acquire);
    const uint64_t used=head-tail;
    if(used>=Capacity) {
      dropped_.fetch_add(1,std::memory_order_release);
      return false;
    }
    // Release makes every field in this slot visible before publication.
    slots_[static_cast<size_t>(head)&(Capacity-1)]=event;
    write_.store(head+1,std::memory_order_release);
    const auto occupied=used+1;
    // Single publisher owns peak updates, so no retry/CAS loop is needed.
    if(occupied>highWater_.load(std::memory_order_relaxed))
      highWater_.store(occupied,std::memory_order_relaxed);
    return true;
  }
  static void apply(const CaptureEvent& e,PublicationAudit& model) {
    switch(e.kind) {
    case CaptureKind::Published: model.published(e.record);break;
    case CaptureKind::Failed: model.attemptFailed();break;
    case CaptureKind::PhysicalBlock:
      model.physicalPublish(static_cast<uint32_t>(e.value));break;
    case CaptureKind::Forced:
      model.forced(static_cast<ForceReason>(e.subtype));break;
    case CaptureKind::CostSample:
      model.cost(static_cast<Cost>(e.subtype),e.value);break;
    case CaptureKind::LocalBarrier:
      model.localBarrier(static_cast<Fence>(e.subtype));break;
    default: model.localBarrier(Fence::Unknown);break;
    }
  }
public:
  CaptureRing() noexcept {
    for(auto& x:rawCalls_)x.store(0,std::memory_order_relaxed);
    for(auto& x:preexistingSkips_)x.store(0,std::memory_order_relaxed);
  }
  CaptureRing(const CaptureRing&)=delete;
  CaptureRing& operator=(const CaptureRing&)=delete;
  // Teardown: M closes the original writer side, drains, joins the optional
  // observer thread, and ONLY THEN destroys the fixed-lifetime object.
  // close() does not alter the real Client command path.
  void close() noexcept {closed_.store(true,std::memory_order_release);}
  bool closed() const noexcept {
    return closed_.load(std::memory_order_acquire);
  }
  // Original writer-mutex owner sets context before publishing events.
  // Do not guess Present means a presented frame; M/S4 supply frame ID.
  void context(uint64_t session,uint32_t frame,uint32_t epoch) noexcept {
    sessionTag_=session;frame_=frame;resetEpoch_=epoch;
  }
  // Raw setter calls may run on any original Client D3D9 API thread.
  // Count BEFORE existing Client dedup; never acquire a new mutex or UID.
  void originalApi(Op kind) noexcept {
    const auto i=static_cast<size_t>(kind);
    rawCalls_[i<static_cast<size_t>(Op::Count)?i:
              static_cast<size_t>(Op::Unknown)]
      .fetch_add(1,std::memory_order_relaxed);
  }
  // Count only if the original Client REALLY returned without sending.
  // Never confuse an estimated register overwrite with an existing skip.
  void existingSkip(Op kind) noexcept {
    const auto i=static_cast<size_t>(kind);
    preexistingSkips_[i<static_cast<size_t>(Op::Count)?i:
                     static_cast<size_t>(Op::Unknown)]
      .fetch_add(1,std::memory_order_relaxed);
  }
  // Source publication snapshot: call under the existing writer mutex or
  // after the publisher stops. Raw thread counters are atomic and can be
  // sampled independently, but a snapshot across active API threads is not
  // a perfectly synchronized single instant.
  ExactCounters exactSnapshot() const noexcept {
    auto result=exact_;
    for(size_t i=0;i<static_cast<size_t>(Op::Count);++i){
      result.originalByOp[i]=rawCalls_[i].load(std::memory_order_relaxed);
      result.existingSkippedByOp[i]=
        preexistingSkips_[i].load(std::memory_order_relaxed);
      result.originalApiCalls+=result.originalByOp[i];
      result.existingClientSkipped+=result.existingSkippedByOp[i];
    }
    return result;
  }

  bool record(const Record& r) noexcept {
    ++exact_.published;
    exact_.logicalBytes+=r.payloadBytes;
    if(r.wireMeasured) {
      ++exact_.wireMeasured;
      exact_.measuredWireBytes+=r.wireBytes;
    }else ++exact_.wireUnknown;
    if(r.hresultMeasured)++exact_.observedHresults;
    const auto op=static_cast<size_t>(r.op);
    ++exact_.op[op<static_cast<size_t>(Op::Count)?op:
                static_cast<size_t>(Op::Unknown)];
    if constexpr(Detailed) {
      CaptureEvent event{};
      event.kind=CaptureKind::Published;
      event.record=r;
      return push(event);
    }else return true; // exact-only: intentionally no detailed events
  }
  bool failed() noexcept {
    ++exact_.failed;
    if constexpr(Detailed) {
      CaptureEvent e{};e.kind=CaptureKind::Failed;return push(e);
    }else return true;
  }
  bool publishedBlock(uint32_t bytes) noexcept {
    ++exact_.actualBlocks;exact_.actualBlockBytes+=bytes;
    if constexpr(Detailed) {
      CaptureEvent e{};e.kind=CaptureKind::PhysicalBlock;e.value=bytes;
      return push(e);
    }else return true;
  }
  bool force(ForceReason why) noexcept {
    const auto k=static_cast<size_t>(why);
    if(k>=static_cast<size_t>(ForceReason::Count))return false;
    ++exact_.forced[k];
    if constexpr(Detailed) {
      CaptureEvent e{};e.kind=CaptureKind::Forced;
      e.subtype=static_cast<uint8_t>(why);return push(e);
    }else return true;
  }
  bool sample(Cost kind,uint64_t nanoseconds) noexcept {
    const auto k=static_cast<size_t>(kind);
    if(k>=static_cast<size_t>(Cost::Count))return false;
    exact_.costs[k].add(nanoseconds);
    if constexpr(Detailed) {
      CaptureEvent e{};e.kind=CaptureKind::CostSample;e.value=nanoseconds;
      e.subtype=static_cast<uint8_t>(kind);return push(e);
    }else return true;
  }
  bool barrier(Fence why) noexcept {
    if constexpr(Detailed) {
      CaptureEvent e{};e.kind=CaptureKind::LocalBarrier;
      e.subtype=static_cast<uint8_t>(why);return push(e);
    }else return true;
  }
  struct Statistics {
    uint64_t offered=0,accepted=0,dropped=0,backlog=0,highWater=0;
    uint64_t capacity=Capacity;
    bool detailEnabled=Detailed;
    uint64_t consumerFailures=0;
    bool closed=false;
  };
  Statistics stats() const noexcept {
    const uint64_t offered=serial_; // only valid under publisher mutex!
    const uint64_t head=write_.load(std::memory_order_acquire);
    const uint64_t tail=read_.load(std::memory_order_acquire);
    return {offered,head,dropped_.load(std::memory_order_acquire),
            head-tail,highWater_.load(std::memory_order_relaxed),Capacity,
            Detailed,consumerFailures_.load(std::memory_order_relaxed),
            closed()};
  }
  // Reader-thread-safe version: omit offered because serial_ is writable.
  Statistics concurrentStats() const noexcept {
    const uint64_t head=write_.load(std::memory_order_acquire);
    const uint64_t tail=read_.load(std::memory_order_acquire);
    const uint64_t lost=dropped_.load(std::memory_order_acquire);
    return {head+lost,head,lost,head-tail,
            highWater_.load(std::memory_order_relaxed),Capacity,
            Detailed,consumerFailures_.load(std::memory_order_relaxed),
            closed()};
  }

  // Bounded consumer work: take at most budget accepted events. A full ring
  // never pauses the producer. Lost events ALWAYS invalidate C49 and texture
  // candidate windows, even if the missing event was the final one.
  // Consumer must drain (or explicitly flush losses) before reporting output.
  template<typename Observer>
  size_t drainWith(PublicationAudit& model,Observer&& observe,
                   size_t budget=Capacity) {
    const uint64_t observed=dropped_.load(std::memory_order_acquire);
    const bool newLossAtStart=observed!=seenDropped_;
    if(newLossAtStart) {
      model.localBarrier(Fence::Capacity);
      seenDropped_=observed;
    }
    size_t count=0;
    while(count<budget) {
      const uint64_t tail=read_.load(std::memory_order_relaxed);
      const uint64_t head=write_.load(std::memory_order_acquire);
      if(tail==head)break;
      // Writer cannot reuse this element until the read_ release below.
      const CaptureEvent event=slots_[static_cast<size_t>(tail)&(Capacity-1)];
      if(haveConsumerSequence_&&event.sequence!=consumerSequence_+1)
        model.localBarrier(Fence::Capacity);
      if(!haveConsumerSequence_&&event.sequence!=0)
        model.localBarrier(Fence::Capacity);
      consumerSequence_=event.sequence;
      haveConsumerSequence_=true;
      // Release storage as soon as the complete value is copied. Consumer
      // analysis may allocate, but it can never block the game-side producer.
      read_.store(tail+1,std::memory_order_release);
      try {
        observe(event); // callback only on consumer, never in x86 hot path
        apply(event,model);
      }catch(...) {
        // E.g. C49 map allocation failed. Never terminate the process from
        // an optional observer thread or pretend this interval is complete.
        consumerFailures_.fetch_add(1,std::memory_order_relaxed);
        model.localBarrier(Fence::Failed);
      }
      ++count;
    }
    // A trailing drop with no later successful record also invalidates
    // the current observation, not only a hypothetical next drain.
    const uint64_t latest=dropped_.load(std::memory_order_acquire);
    if(latest!=seenDropped_) {
      model.localBarrier(Fence::Capacity);
      seenDropped_=latest;
    }else if(newLossAtStart && count) {
      // A full ring may have dropped the *last* Draw/Reset after every
      // accepted record. Do not leave a pre-drop candidate window live.
      // This is intentionally conservative; lost samples are not valid
      // quantitative evidence even when accepted records are replayed.
      model.localBarrier(Fence::Capacity);
    }
    return count;
  }
  size_t drain(PublicationAudit& model,size_t budget=Capacity) {
    return drainWith(model,[](const CaptureEvent&){},budget);
  }
};
} // namespace ldb_s2

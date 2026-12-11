// SPDX-License-Identifier: MIT
// Candidate 36: isolated, CPU-only draw-boundary state coalescing experiment.
// NOT connected to a shipping Client, Host, IPC writer or D3D9 backend.
// This is a *conditional final-state model*, not a proof of full D3D9 API
// equivalence: COM HRESULTs, StateBlock capture, queries, lost devices and
// validation must be handled before any real admission.
#pragma once
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace pscs_experiment {
enum class Action : uint8_t {
  RenderState, Draw, DrawIndexed, Query, StateBlockBegin, StateBlockEnd,
  StateBlockCapture, Resource, Present, Reset, Readback, Generic
};
struct Event {
  Action action = Action::Generic;
  uint32_t device = 0;
  uint32_t state = 0;
  uint32_t value = 0;
  // Synthetic test trace ID only when transport_uid_reserved == false.
  uint64_t uid = 0;
  // No admission until the caller can prove all conditions. Default is
  // deliberately conservative; an admitted call may NOT require a Host reply.
  bool locally_validated = false;
  bool response_required = true;
  bool recording_stateblock = false;
  bool externally_observable = true;
  // Never drop an already-numbered Host command. Production UID/command
  // counters and reply-router state require separate integration design.
  bool transport_uid_reserved = true;
};
struct CoalesceStats {
  uint64_t accepted = 0;
  uint64_t emitted = 0;
  uint64_t overwritten = 0;
  uint64_t barriers = 0;
  uint64_t forced_flushes = 0;
};
class DrawStateCompactor {
  std::vector<Event> pending_;
  uint32_t pending_device_ = 0;
  std::size_t capacity_;
  CoalesceStats stats_{};
  static bool canHold(const Event& e) noexcept {
    // Exactly one numeric state class; NO sampler state, texture binding,
    // pointers, resources, shaders, control calls or unknown opcodes.
    return e.action == Action::RenderState && e.locally_validated
        && !e.response_required && !e.recording_stateblock
        && !e.externally_observable && !e.transport_uid_reserved;
  }
  template<class Emit>
  void drain(Emit&& emit) {
    // A callback failure poisons the session; the caller must not retry a
    // partly published output or assume that suppressed UIDs were completed.
    for (const auto& e : pending_) {
      emit(e);
      ++stats_.emitted;
    }
    pending_.clear();
    pending_device_ = 0;
  }
public:
  explicit DrawStateCompactor(std::size_t capacity = 64) : capacity_(capacity) {
    if (!capacity || capacity > 4096)
      throw std::invalid_argument("state buffer must be 1..4096");
    pending_.reserve(capacity);
  }
  DrawStateCompactor(const DrawStateCompactor&) = delete;
  DrawStateCompactor& operator=(const DrawStateCompactor&) = delete;
  const CoalesceStats& stats() const noexcept { return stats_; }
  std::size_t pending() const noexcept { return pending_.size(); }
  template<class Emit>
  void submit(const Event& e, Emit&& emit) {
    ++stats_.accepted;
    if (!canHold(e)) {
      ++stats_.barriers;
      drain(emit);
      emit(e);
      ++stats_.emitted;
      return;
    }
    if (!pending_.empty() && e.device != pending_device_) {
      // Never reorder state writes across device IDs.
      ++stats_.barriers;
      drain(emit);
    }
    if (pending_.empty()) pending_device_ = e.device;
    // Last write per (device,state) wins *only under the admission contract*.
    // Move the surviving write to its actual last-occurrence position.
    for (auto it = pending_.begin(); it != pending_.end(); ++it) {
      if (it->state == e.state) {
        pending_.erase(it);
        ++stats_.overwritten;
        break;
      }
    }
    pending_.push_back(e);
    if (pending_.size() == capacity_) {
      // Capacity exhaustion is a correctness-preserving flush.
      ++stats_.forced_flushes;
      drain(emit);
    }
  }
  template<class Emit> void finish(Emit&& emit) { drain(emit); }
};

// Candidate 37: isolated pre-UID publication contract. The caller must own
// the ordered writer exclusively and provide a complete, ordered input stream.
// No runtime integration, real transport UID allocator or HRESULT emulation.
// A failed sink may already have published: permanently poison the session,
// never retry or fall back on the same stream.
struct NumberedEvent {
  uint64_t transport_uid;
  Event event;
};
class PreUidOrderedPublisher {
  DrawStateCompactor compactor_;
  uint64_t next_uid_;
  bool compact_;
  bool poisoned_ = false;
  bool finished_ = false;
  bool active_ = false;

  void checkOpen() const {
    if (poisoned_ || finished_ || active_)
      throw std::logic_error("ordered publisher is not open");
  }
  template<class Sink>
  void publish(const Event& e, Sink& sink) {
    if (next_uid_ == UINT64_MAX)
      throw std::overflow_error("transport UID exhausted");
    // Only survivors consume a UID. A throwing sink makes the stream
    // unusable, even if its external publication status is unknown.
    sink(NumberedEvent{next_uid_++, e});
  }
  template<class Work>
  void run(Work&& work) {
    active_ = true;
    try {
      work();
      active_ = false;
    } catch (...) {
      active_ = false;
      poisoned_ = true;
      throw;
    }
  }
public:
  explicit PreUidOrderedPublisher(bool enable_compaction = false,
                                  std::size_t capacity = 64,
                                  uint64_t first_uid = 1)
      : compactor_(capacity), next_uid_(first_uid),
        compact_(enable_compaction) {}
  bool poisoned() const noexcept { return poisoned_; }
  uint64_t nextUid() const noexcept { return next_uid_; }
  template<class Sink>
  void submit(const Event& e, Sink&& sink) {
    checkOpen();
    // This model owns numbering for the entire input stream. Mixing
    // already-numbered messages would risk collisions with external state.
    if (e.transport_uid_reserved) {
      poisoned_ = true;
      throw std::invalid_argument("input already has a transport UID");
    }
    run([&] {
      if (compact_)
        compactor_.submit(e, [&](const Event& item) { publish(item, sink); });
      else
        publish(e, sink);
    });
  }
  template<class Sink>
  void finish(Sink&& sink) {
    checkOpen();
    run([&] {
      compactor_.finish([&](const Event& item) { publish(item, sink); });
      finished_ = true;
    });
  }
};
} // namespace pscs_experiment

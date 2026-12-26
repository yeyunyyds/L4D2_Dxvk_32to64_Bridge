// SPDX-License-Identifier: MIT
// Candidate 39: optional, no-suppression Native SetRenderState observation.
// Counts syntactic repetition only; NOT evidence of safe D3D9 elimination.
#pragma once
#include <array>
#include <cstdint>
#include <limits>

namespace pscs_experiment {
enum class C39NativeAction : uint8_t { RenderState, Draw, Other };
struct C39NativeCounters {
  uint64_t attempted = 0;
  uint64_t successful = 0;
  uint64_t failed = 0;
  uint64_t render_state_calls = 0;
  uint64_t adjacent_same_value = 0;
  uint64_t adjacent_changed_value = 0;
  uint64_t uid_gaps = 0;
  uint64_t device_changes = 0;
  uint64_t draw_boundaries = 0;
  uint64_t other_boundaries = 0;
  uint64_t capacity_flushes = 0;
};
class C39NativeObserver {
  struct State { uint32_t key = 0, value = 0; };
  std::array<State, 64> pending_{};
  C39NativeCounters counters_{};
  uint32_t device_ = 0;
  uint32_t previous_uid_ = 0;
  uint32_t used_ = 0;
  bool previous_valid_ = false;
  void clear() noexcept { used_ = 0; }
public:
  const C39NativeCounters& counters() const noexcept { return counters_; }
  uint32_t pending() const noexcept { return used_; }
  // Call under the existing Client writer mutex after submission result.
  // Never reserves a UID, sends, returns HRESULT or changes sender state.
  void note(uint32_t uid, uint32_t device, C39NativeAction action,
            uint32_t key, uint32_t value, bool sent) noexcept {
    ++counters_.attempted;
    if (!sent) {
      ++counters_.failed;
      clear();
      previous_valid_ = false;
      return;
    }
    ++counters_.successful;
    if (previous_valid_ &&
        (previous_uid_ == std::numeric_limits<uint32_t>::max() ||
         uid != previous_uid_ + 1u)) {
      ++counters_.uid_gaps;
      clear(); // Unknown generic/upload/query work may be between UIDs.
    }
    previous_uid_ = uid;
    previous_valid_ = true;
    if (action != C39NativeAction::RenderState) {
      if (action == C39NativeAction::Draw) ++counters_.draw_boundaries;
      else ++counters_.other_boundaries;
      clear();
      return;
    }
    ++counters_.render_state_calls;
    if (used_ && device != device_) {
      ++counters_.device_changes;
      clear();
    }
    if (!used_) device_ = device;
    for (uint32_t i = 0; i < used_; ++i) {
      if (pending_[i].key == key) {
        if (pending_[i].value == value) ++counters_.adjacent_same_value;
        else ++counters_.adjacent_changed_value;
        pending_[i].value = value;
        return;
      }
    }
    if (used_ == pending_.size()) {
      ++counters_.capacity_flushes;
      clear();
      device_ = device;
    }
    pending_[used_++] = {key, value};
  }
};
} // namespace pscs_experiment

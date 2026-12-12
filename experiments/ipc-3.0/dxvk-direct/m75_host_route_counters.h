// SPDX-License-Identifier: MIT
// M75: bounded, no-allocation-on-Draw route counters for the real x64 Host.
// No timer, printf, mutex, heap, resource pointer retention or IPC mutation
// on the render submission path. Always retain a minimal receipt: the
// optional summary toggle only changes END-OF-SESSION formatting.
#pragma once

#include <atomic>
#include <cstdint>
#include <limits>
#include <sstream>
#include <string>

namespace ldb_m75 {
enum class Route : uint8_t { Direct, NativeScalar, GenericScalar };
constexpr uint64_t NoUid = std::numeric_limits<uint64_t>::max();

struct Snapshot {
  uint64_t direct = 0;
  uint64_t native_scalar = 0;
  uint64_t generic_scalar = 0;
  uint64_t duplicate_uid_count = 0;  // UID <= previously accepted Draw UID.
  uint64_t first_draw_uid = NoUid;
  uint64_t last_draw_uid = NoUid;
  uint64_t device_token = 0;
  uint64_t different_device_draws = 0;
  uint32_t successful_resets = 0;
};

// The source is a single ordered Host command consumer in normal operation.
// Atomics also prevent data races in exceptional multi-threaded entry: an
// out-of-order Draw is conservatively counted as a duplicate/ordering
// violation rather than guessed to be valid.
class Recorder {
  std::atomic<uint64_t> direct_{0}, native_{0}, generic_{0}, duplicates_{0};
  std::atomic<uint64_t> first_uid_{NoUid}, last_uid_{NoUid};
  std::atomic<uint64_t> device_{0}, mismatched_device_{0};
  std::atomic<uint32_t> resets_{0};

  void device(uint64_t token) noexcept {
    if (!token) {
      mismatched_device_.fetch_add(1, std::memory_order_relaxed);
      return;
    }
    uint64_t expected = 0;
    if (!device_.compare_exchange_strong(expected, token,
             std::memory_order_relaxed, std::memory_order_relaxed) &&
        expected != token)
      mismatched_device_.fetch_add(1, std::memory_order_relaxed);
  }
  void uid(uint32_t draw_uid) noexcept {
    const uint64_t next = draw_uid;
    uint64_t expected = first_uid_.load(std::memory_order_relaxed);
    while ((expected == NoUid || next < expected) &&
           !first_uid_.compare_exchange_weak(expected, next,
              std::memory_order_relaxed, std::memory_order_relaxed)) {}
    expected = last_uid_.load(std::memory_order_relaxed);
    while (true) {
      if (expected != NoUid && next <= expected) {
        duplicates_.fetch_add(1, std::memory_order_relaxed);
        break;
      }
      if (last_uid_.compare_exchange_weak(expected, next,
              std::memory_order_relaxed, std::memory_order_relaxed))
        break;
    }
  }

public:
  void draw(Route route, uint32_t draw_uid, uint64_t device_token) noexcept {
    device(device_token);
    uid(draw_uid);
    switch (route) {
      case Route::Direct: direct_.fetch_add(1, std::memory_order_relaxed); break;
      case Route::NativeScalar: native_.fetch_add(1, std::memory_order_relaxed); break;
      case Route::GenericScalar: generic_.fetch_add(1, std::memory_order_relaxed); break;
    }
  }

  void reset_success(uint64_t device_token) noexcept {
    device(device_token);
    resets_.fetch_add(1, std::memory_order_relaxed);
  }

  Snapshot snapshot() const noexcept {
    Snapshot s{};
    s.direct = direct_.load(std::memory_order_relaxed);
    s.native_scalar = native_.load(std::memory_order_relaxed);
    s.generic_scalar = generic_.load(std::memory_order_relaxed);
    s.duplicate_uid_count = duplicates_.load(std::memory_order_relaxed);
    s.first_draw_uid = first_uid_.load(std::memory_order_relaxed);
    s.last_draw_uid = last_uid_.load(std::memory_order_relaxed);
    s.device_token = device_.load(std::memory_order_relaxed);
    s.different_device_draws = mismatched_device_.load(std::memory_order_relaxed);
    s.successful_resets = resets_.load(std::memory_order_relaxed);
    return s;
  }

  // Called exactly once after the Host command loop exits. No JSON
  // construction or I/O is ever performed from draw()/reset_success().
  std::string json(const std::string& session_id, uint32_t host_pid,
                   bool summary) const {
    const Snapshot s = snapshot();
    std::ostringstream out;
    out << "{\"schema\":\"ldb.m75.host-route.v1\","
        << "\"source\":\"bounded_session_summary\","
        << "\"observer_mode\":\"" << (summary ? "summary" : "off") << "\","
        << "\"session_id\":\"" << session_id << "\","
        << "\"host_pid\":" << host_pid << ","
        << "\"device_id\":\"" << s.device_token << "\","
        << "\"direct\":" << s.direct << ","
        << "\"native_scalar\":" << s.native_scalar << ","
        << "\"generic_scalar\":" << s.generic_scalar << ","
        << "\"executed_draws\":"
        << (s.direct + s.native_scalar + s.generic_scalar) << ","
        << "\"duplicate_uid_count\":" << s.duplicate_uid_count << ","
        << "\"different_device_draws\":" << s.different_device_draws << ","
        << "\"reset_epochs\":[0";
    const auto bounded = s.successful_resets < 16u ? s.successful_resets : 16u;
    for (uint32_t i = 1; i <= bounded; ++i) out << "," << i;
    out << "],\"reset_overflow\":"
        << (s.successful_resets > 16u ? "true" : "false") << ","
        << "\"reset_count\":" << s.successful_resets;
    if (summary) {
      out << ",\"first_draw_uid\":";
      if (s.first_draw_uid == NoUid) out << "null";
      else out << s.first_draw_uid;
      out << ",\"last_draw_uid\":";
      if (s.last_draw_uid == NoUid) out << "null";
      else out << s.last_draw_uid;
    }
    out << "}";
    return out.str();
  }
};
} // namespace ldb_m75

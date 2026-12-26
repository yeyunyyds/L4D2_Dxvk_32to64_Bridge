// SPDX-License-Identifier: MIT
// Fast source-level M75 correctness + allocation refusal. Does not stand
// in for actual paired x86→x64 Host route receipts or real game performance.
#include <atomic>
#include <cstdlib>
#include <cstdio>
#include <new>
#include <stdexcept>
#include <string>
#include "m75_host_route_counters.h"

static std::atomic<bool> deny_heap{false};
void* operator new(std::size_t bytes) {
  if (deny_heap.load(std::memory_order_relaxed)) throw std::bad_alloc();
  if (void* p = std::malloc(bytes)) return p;
  throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

static void require(bool ok, const char* why) {
  if (!ok) throw std::runtime_error(why);
}
static bool has(const std::string& data, const char* token) {
  return data.find(token) != std::string::npos;
}
int main() {
  try {
    ldb_m75::Recorder r;
    auto empty = r.snapshot();
    require(empty.direct == 0 && empty.first_draw_uid == ldb_m75::NoUid,
            "M75 empty start must not invent draw/UID");
    deny_heap.store(true, std::memory_order_relaxed);
    r.draw(ldb_m75::Route::NativeScalar, 7, 42);
    r.draw(ldb_m75::Route::GenericScalar, 9, 42);
    r.draw(ldb_m75::Route::Direct, 15, 42);
    r.draw(ldb_m75::Route::Direct, 19, 42);
    r.reset_success(42);
    auto before = r.snapshot();
    deny_heap.store(false, std::memory_order_relaxed);
    require(before.direct == 2 && before.native_scalar == 1 &&
            before.generic_scalar == 1 && before.duplicate_uid_count == 0 &&
            before.successful_resets == 1 && before.first_draw_uid == 7 &&
            before.last_draw_uid == 19 && before.device_token == 42 &&
            before.different_device_draws == 0,
            "M75 bounded no-heap execution route/Reset contract drift");
    const auto off = r.json("guid-test", 999, false);
    const auto on = r.json("guid-test", 999, true);
    for (const auto& msg : {off, on}) {
      require(has(msg, "\"source\":\"bounded_session_summary\"") &&
              has(msg, "\"direct\":2") &&
              has(msg, "\"native_scalar\":1") &&
              has(msg, "\"generic_scalar\":1") &&
              has(msg, "\"executed_draws\":4") &&
              has(msg, "\"duplicate_uid_count\":0") &&
              has(msg, "\"reset_epochs\":[0,1]") &&
              has(msg, "\"host_pid\":999"),
              "M75 summary-on/off must preserve the same real route accounting");
    }
    require(!has(off, "\"last_draw_uid\":") && has(on,"\"last_draw_uid\":19"),
            "M75 off is a minimal bounded receipt, on only adds end summary");
    require(has(off,"\"observer_mode\":\"off\"") &&
            has(on,"\"observer_mode\":\"summary\""),
            "M75 independent observer mode declaration missing");

    r.draw(ldb_m75::Route::Direct, 9, 42);
    r.draw(ldb_m75::Route::GenericScalar, 20, 99);
    auto bad = r.snapshot();
    require(bad.duplicate_uid_count == 1 && bad.different_device_draws == 1,
            "M75 duplicate/out-of-order and cross-device fail-closed counting missing");

    for (unsigned n = 0; n < 20; ++n) r.reset_success(42);
    auto overflow = r.json("guid-test", 999, true);
    require(has(overflow,"\"reset_overflow\":true") &&
            has(overflow,"\"reset_count\":21") &&
            has(overflow,"\"reset_epochs\":[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16]"),
            "M75 reset epoch truncation not explicitly reported");
    std::puts("M75_BOUNDED_ALLOC_FREE_DRAW_ROUTE_AND_RESET_ACCOUNTING_PASS");
    std::puts("M75_MINIMAL_AND_SUMMARY_ROUTE_SCHEMA_NEGATIVE_CONTROLS_PASS");
    return 0;
  } catch (const std::exception& e) {
    deny_heap.store(false, std::memory_order_relaxed);
    std::fprintf(stderr, "M75_HOST_ROUTE_COUNTERS_FAIL %s\n", e.what());
    return 1;
  }
}

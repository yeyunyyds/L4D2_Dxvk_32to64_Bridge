// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// Same transport, workload, block budget and consumer checks across variants.
#include "../../experiments/ipc-3.0/fixed_stream.h"
#include <cstdio>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#ifndef _WIN32
#include <ctime>
#endif
using namespace ldb_ipc_v2;
using namespace ldb_pscs;
void require(bool condition, const char* why) { if (!condition) throw std::runtime_error(why); }
uint64_t ns() {
  return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());
}
uint64_t cpuNs() {
#ifdef _WIN32
  FILETIME a{}, b{}, k{}, u{};
  require(GetThreadTimes(GetCurrentThread(), &a, &b, &k, &u) != FALSE, "CPU clock");
  return (((uint64_t(k.dwHighDateTime) << 32) | k.dwLowDateTime) +
    ((uint64_t(u.dwHighDateTime) << 32) | u.dwLowDateTime)) * 100;
#else
  timespec t{}; require(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t) == 0, "CPU clock");
  return uint64_t(t.tv_sec) * 1000000000 + uint64_t(t.tv_nsec);
#endif
}
int main(int argc, char** argv) {
  std::unique_ptr<Channel> c;
  try {
    require(argc == 9, "role session variant count bytes slots batch fullcheck");
    const std::string role = argv[1], variant = argv[3];
    const bool client = role == "client", fixed = variant != "v2-lock", lock = variant != "fixed-spsc";
    require(client || role == "host", "role");
    require(variant == "v2-lock" || variant == "fixed-lock" || variant == "fixed-spsc", "variant");
    auto n = [&](int i) { auto v = std::stoull(argv[i]); require(v <= UINT32_MAX, "argument range"); return uint32_t(v); };
    const uint32_t countPackets = n(4), bytes = n(5), slots = n(6), batch = n(7);
    const bool full = n(8) != 0;
    require(countPackets && bytes <= 256 && batch && batch <= 256, "limits");
    Config config; config.blockBytes = 16384; config.blockCount = slots;
    if (fixed) config.build[0] ^= 0x50534353u; // reject generic/fixed mismatch
    const std::string name = std::string("pscs-") + argv[2];
    const auto setup = milliseconds();
    while (!c) {
      try { c.reset(new Channel(name, config, client)); }
      catch (...) {
        if (client || milliseconds() - setup > 5000) throw;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
      }
    }
    constexpr uint32_t spins = 128;
    // Identical payload and per-record validation in every variant.
    std::vector<uint8_t> payload(bytes);
    for (uint32_t i = 0; i < bytes; ++i) payload[i] = uint8_t((i * 17u + 91u) & 255u);
    // Pre-touch both views before timed traffic. Consumer registration is the
    // start barrier; client does not write commands before it is registered.
    const volatile uint8_t* mapped = reinterpret_cast<const volatile uint8_t*>(&c->shared());
    for (uint32_t i = 0; i < c->bytes(); i += 4096) (void)mapped[i];
    std::unique_ptr<Writer> vw; std::unique_ptr<Reader> vr;
    std::unique_ptr<FixedWriter> fw; std::unique_ptr<FixedReader> fr;
    if (client) {
      if (fixed) fw.reset(new FixedWriter(*c, bytes, batch, spins));
      else vw.reset(new Writer(*c, 5000, spins));
      const auto deadline = milliseconds() + 5000;
      while (!c->shared().cold.consumerPid.load(std::memory_order_acquire)) {
        require(milliseconds() < deadline, "consumer startup"); pauseCpu();
      }
    } else {
      if (fixed) fr.reset(new FixedReader(*c, bytes, spins));
      else vr.reset(new Reader(*c, 5000, spins));
    }
    std::mutex mutex;
    uint32_t processed = 0;
    auto validate = [&](uint32_t uid, uint32_t sequence, const uint8_t* data, uint32_t length) {
      if (processed >= countPackets || uid != processed || sequence != processed || length != bytes) return false;
      if (bytes && (full ? std::memcmp(data, payload.data(), bytes) != 0 :
          (data[0] != payload.front() || data[bytes-1] != payload.back()))) return false;
      ++processed; return true;
    };
    const uint64_t cpuStart = cpuNs(), begin = ns();
    if (client) {
      auto submit = [&](uint32_t seq) {
        if (fixed) fw->append(seq, payload.data());
        else {
          auto cmd = vw->begin(kOpcode, 0, seq, 12 + aligned(bytes));
          require(cmd.valid() && cmd.scalar(seq) && cmd.scalar(bytes) &&
            cmd.blob(bytes ? payload.data() : nullptr, bytes), "generic encode");
          require(cmd.finish((seq + 1) % batch == 0) == Result::Success, "generic submit");
        }
      };
      for (uint32_t i = 0; i < countPackets; ++i) {
        if (lock) { std::lock_guard<std::mutex> guard(mutex); submit(i); }
        else submit(i);
      }
      if (fixed) fw->flush(); else require(vw->flush() == Result::Success, "generic flush");
    } else {
      while (processed < countPackets) {
        if (fixed) fr->consume(validate, countPackets - processed);
        else require(vr->consume([&](Message& m) {
          uint32_t seq = 0, size = 0, length = 0; const uint8_t* data = nullptr;
          return m.header.command == kOpcode && m.scalar(seq) && m.scalar(size) &&
            m.blob(data, length) && size == bytes && m.complete() &&
            validate(m.header.uid, seq, data, length);
        }) == Result::Success, "generic consume");
      }
    }
    const uint64_t end = ns(), cpuEnd = cpuNs();
    if (client) {
      const auto target = c->shared().producer.published.load(std::memory_order_acquire);
      Metrics metrics;
      auto r = c->wait(true, [&] {
        return c->shared().consumer.completed.load(std::memory_order_seq_cst) == target ||
          !c->healthy(std::memory_order_seq_cst);
      }, 5000, spins, c->shared().cold.consumerPid.load(std::memory_order_acquire), metrics);
      require(r == Result::Success && c->healthy() &&
        c->shared().consumer.completed.load(std::memory_order_acquire) == target, "completion");
    }
    const uint64_t done = ns();
    std::printf("{\"role\":\"%s\",\"bits\":%u,\"count\":%u,\"bytes\":%u,\"wall_ns\":%llu,\"cpu_ns\":%llu,\"complete_ns\":%llu,\"mapping_bytes\":%u,\"publications\":%u}\n",
      role.c_str(), unsigned(sizeof(void*) * 8), countPackets, bytes,
      static_cast<unsigned long long>(end - begin), static_cast<unsigned long long>(cpuEnd - cpuStart),
      static_cast<unsigned long long>(done - begin), c->bytes(),
      c->shared().producer.published.load(std::memory_order_acquire));
    return 0;
  } catch (const std::exception& e) {
    if (c) c->fault(Fault::Handler);
    std::fprintf(stderr, "PSCS_FAIL %s\n", e.what()); return 1;
  }
}

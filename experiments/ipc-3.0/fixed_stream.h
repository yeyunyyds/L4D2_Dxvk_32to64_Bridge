// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// Experimental standalone transport. Not a production D3D9 wire protocol.
#pragma once
#include "../ipc-v2/transport.h"

namespace ldb_pscs {
using namespace ldb_ipc_v2;
constexpr uint32_t kOpcode = 5;
// Same logical fields as the generic benchmark. Fixed stride removes per-record
// reservation and variable-length decoding; large uploads are out of scope.
struct FixedHeader {
  uint32_t opcode, uid, sequence, size, length;
};
static_assert(sizeof(FixedHeader) == 20 && alignof(FixedHeader) == 4);

class FixedWriter {
  Channel& c;
  uint32_t seq = 0, cached = 0, used = 0, records = 0;
  const uint32_t size, stride, limit, spins;
  uint8_t* target = nullptr;
  Metrics metrics;
  void acquireBlock() {
    auto& s = c.shared();
    if (uint32_t(seq - cached) >= s.config.blockCount) {
      cached = s.consumer.completed.load(std::memory_order_acquire);
      if (uint32_t(seq - cached) >= s.config.blockCount) {
        auto r = c.wait(true, [&] {
          cached = s.consumer.completed.load(std::memory_order_seq_cst);
          return uint32_t(seq - cached) < s.config.blockCount ||
            !c.healthy(std::memory_order_seq_cst) || s.cold.consumerClosed.load(std::memory_order_seq_cst);
        }, 5000, spins, s.cold.consumerPid.load(std::memory_order_acquire), metrics);
        if (r != Result::Success) throw std::runtime_error("fixed credit wait");
      }
    }
    if (!c.healthy() || s.cold.consumerClosed.load(std::memory_order_acquire))
      throw std::runtime_error("fixed peer closed/fault");
    target = c.data(c.block(seq));
  }
public:
  FixedWriter(Channel& channel, uint32_t bytes, uint32_t batch, uint32_t spin)
    : c(channel), size(bytes), stride(aligned(sizeof(FixedHeader) + bytes)),
      limit(std::min(batch, channel.shared().config.blockBytes / stride)), spins(spin) {
    if (bytes > 256 || !limit) throw std::invalid_argument("fixed layout");
    uint32_t zero = 0;
    if (!c.shared().cold.producerPid.compare_exchange_strong(zero, processId()))
      throw std::runtime_error("duplicate fixed writer");
  }
  FixedWriter(const FixedWriter&) = delete;
  void append(uint32_t sequence, const uint8_t* data) {
    if (!records) acquireBlock();
    const FixedHeader h{kOpcode, sequence, sequence, size, size};
    std::memcpy(target + used, &h, sizeof(h));
    if (size) std::memcpy(target + used + sizeof(h), data, size);
    used += stride;
    if (++records == limit) flush();
  }
  void flush() {
    if (!records) return;
    if (!c.healthy() || c.shared().cold.consumerClosed.load(std::memory_order_acquire))
      throw std::runtime_error("fixed publish peer fault");
    auto& b = c.block(seq);
    b.bytes = used; b.records = records; b.sequence = seq;
    c.shared().producer.published.store(++seq, std::memory_order_seq_cst);
    records = used = 0; target = nullptr;
    if (!c.notifyMessages()) throw std::runtime_error("fixed notify");
  }
  uint32_t publications() const { return seq; }
};

class FixedReader {
  Channel& c;
  uint32_t seq = 0;
  const uint32_t size, stride, spins;
  Metrics metrics;
public:
  FixedReader(Channel& channel, uint32_t bytes, uint32_t spin)
    : c(channel), size(bytes), stride(aligned(sizeof(FixedHeader) + bytes)), spins(spin) {
    if (bytes > 256 || stride > c.shared().config.blockBytes) throw std::invalid_argument("fixed layout");
    uint32_t zero = 0;
    if (!c.shared().cold.consumerPid.compare_exchange_strong(zero, processId()))
      throw std::runtime_error("duplicate fixed reader");
  }
  FixedReader(const FixedReader&) = delete;
  template<class Handler> void consume(Handler&& handler, uint32_t remaining) {
    auto& s = c.shared();
    uint32_t published = s.producer.published.load(std::memory_order_acquire);
    if (published == seq) {
      auto r = c.wait(false, [&] {
        published = s.producer.published.load(std::memory_order_seq_cst);
        return published != seq || !c.healthy(std::memory_order_seq_cst) ||
          s.cold.producerClosed.load(std::memory_order_seq_cst);
      }, 5000, spins, s.cold.producerPid.load(std::memory_order_acquire), metrics);
      if (r != Result::Success) throw std::runtime_error("fixed message wait");
    }
    if (!c.healthy() || published == seq || uint32_t(published - seq) > s.config.blockCount)
      throw std::runtime_error("fixed invalid publication");
    const auto& b = c.block(seq);
    // Validate the whole block before reading any record. Division before
    // multiplication makes the size proof safe even for a corrupt record count.
    if (b.sequence != seq || !b.records || b.records > remaining ||
        b.records > s.config.blockBytes / stride || b.bytes != b.records * stride)
      throw std::runtime_error("fixed invalid block");
    const uint8_t* ptr = c.data(c.block(seq));
    for (uint32_t i = 0; i < b.records; ++i, ptr += stride) {
      FixedHeader h{};
      std::memcpy(&h, ptr, sizeof(h));
      if (h.opcode != kOpcode || h.size != size || h.length != size ||
          !handler(h.uid, h.sequence, ptr + sizeof(h), size))
        throw std::runtime_error("fixed invalid record");
    }
    // No acknowledgement until all handlers have finished reading.
    s.consumer.completed.store(++seq, std::memory_order_seq_cst);
    if (!c.notifyCredits()) throw std::runtime_error("fixed credit notify");
  }
};
}

// SPDX-License-Identifier: MIT
// Standalone F07 design laboratory; not linked into LDB or NVIDIA IPC1.
#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>

namespace ipc1_f07_lab {

enum class Status { Ready, NeedCredit, Oversized, Invalid, Closed };

struct Plan {
  Status status = Status::Invalid;
  uint64_t previous_end = 0, sequence = 0, generation = 0;
  uint64_t begin = 0, end = 0, words = 0, padding = 0;
};

struct Frame {
  uint64_t generation = 0, sequence = 0, begin = 0, end = 0, words = 0;
};

// One shared control block per session generation. NEVER reuse the mapping
// across sessions. This prototype is independent of the original NVIDIA IPC.
struct Shared {
  explicit Shared(uint64_t generation_value, uint64_t initial=0)
    : generation(generation_value), consumed(initial), published_end(initial) {
    if (!generation_value) throw std::invalid_argument("zero generation");
  }
  const uint64_t generation;
  std::atomic<uint64_t> consumed;
  std::atomic<uint64_t> published_end;
  std::atomic<uint64_t> published_sequence {0};
  std::atomic<bool> closed {false};
};

// Preflight must account for the complete command, not one blob at a time.
// All variable-size blobs need an original-style size word plus padded words.
inline bool blob_words(uint64_t bytes, uint64_t& words) {
  if (bytes > std::numeric_limits<uint64_t>::max() - 3) return false;
  const auto payload_words = (bytes + 3) / 4;
  if (payload_words == std::numeric_limits<uint64_t>::max()) return false;
  words = payload_words + 1;
  return true;
}

inline bool add_words(uint64_t& total, uint64_t words) {
  if (words > std::numeric_limits<uint64_t>::max() - total) return false;
  total += words;
  return true;
}

class Writer {
public:
  explicit Writer(Shared& shared, uint64_t capacity, uint64_t initial=0)
      : m_shared(shared), m_capacity(capacity), m_end(initial), m_credit(initial) {
    if (capacity < 3 || capacity > std::numeric_limits<uint32_t>::max() ||
        initial != shared.published_end.load(std::memory_order_acquire) ||
        initial != shared.consumed.load(std::memory_order_acquire))
      throw std::invalid_argument("writer initialization invalid");
  }

  Plan preflight(uint64_t words) {
    Plan p;
    if (m_shared.closed.load(std::memory_order_acquire)) {
      p.status = Status::Closed; return p;
    }
    if (!words || words > m_capacity-1) {
      p.status = Status::Oversized; return p;
    }
    const auto consumed = m_shared.consumed.load(std::memory_order_acquire);
    if (consumed < m_credit || consumed > m_end) {
      close(); p.status = Status::Closed; return p;
    }
    m_credit = consumed;
    const auto offset = m_end % m_capacity;
    // Match original CircularBuffer's >= wrap threshold; accounting here
    // is still a NEW frame layout, not a drop-in original wire replacement.
    const uint64_t padding = (offset + words >= m_capacity) ? m_capacity-offset : 0;
    if (padding > std::numeric_limits<uint64_t>::max() - words ||
        padding + words > std::numeric_limits<uint64_t>::max() - m_end) {
      close(); p.status = Status::Closed; return p;
    }
    const auto end = m_end + padding + words;
    // No outstanding data => unused wrap padding can be skipped immediately.
    // Counting an empty-ring gap as occupied causes a new pre-header deadlock.
    // With live unread data use a conservative bound, leaving one spare word.
    if (consumed != m_end && end - consumed > m_capacity-1) {
      p.status = Status::NeedCredit; return p;
    }
    if (m_sequence == std::numeric_limits<uint64_t>::max()) {
      close(); p.status = Status::Closed; return p;
    }
    p.status=Status::Ready;
    p.previous_end=m_end; p.sequence=m_sequence+1;
    p.generation=m_shared.generation;
    p.begin=m_end+padding; p.end=end; p.words=words; p.padding=padding;
    return p;
  }

  // AFTER filling the reserved payload, BEFORE putting the actual command
  // Header in the real FIFO with release ordering. The queue is NOT modeled
  // here. If later Header publication fails, CLOSE; no reuse or rollback.
  bool publish(const Plan& p, Frame& out, bool payload_prepared) {
    if (m_shared.closed.load(std::memory_order_acquire) || !payload_prepared) return false;
    if (p.status != Status::Ready || p.previous_end != m_end ||
        p.sequence != m_sequence+1 || p.generation != m_shared.generation ||
        !p.words || p.end < p.begin || p.end - p.begin != p.words) return false;
    // Plan is a public value. Recompute canonical geometry; do not trust a
    // caller-edited begin/end/padding or an oversized payload on an empty ring.
    const auto canonical = preflight(p.words);
    if (canonical.status != Status::Ready ||
        p.previous_end != canonical.previous_end || p.sequence != canonical.sequence ||
        p.generation != canonical.generation || p.begin != canonical.begin ||
        p.end != canonical.end || p.padding != canonical.padding) {
      close(); return false;
    }
    m_end=p.end; m_sequence=p.sequence;
    out={p.generation,p.sequence,p.begin,p.end,p.words};
    // LAB witnesses are published before the actual Header release.
    // Reader must acquire the real Header before consulting them.
    m_shared.published_end.store(m_end,std::memory_order_release);
    m_shared.published_sequence.store(m_sequence,std::memory_order_release);
    return true;
  }

  void close() {m_shared.closed.store(true,std::memory_order_release);}
  uint64_t published_end() const {return m_end;}
  uint64_t last_credit() const {return m_credit;}
  uint64_t generation() const {return m_shared.generation;}
private:
  Shared& m_shared;
  const uint64_t m_capacity;
  uint64_t m_end, m_credit, m_sequence=0;
};

class Reader {
public:
  explicit Reader(Shared& shared,uint64_t capacity,uint64_t initial=0)
    : m_shared(shared),m_capacity(capacity),m_end(initial) {
    if (capacity<3 || capacity>std::numeric_limits<uint32_t>::max() ||
        initial!=shared.consumed.load(std::memory_order_acquire))
      throw std::invalid_argument("reader initialization invalid");
  }

  // Must be called ONLY after the Host has copied or finished using all
  // source data. A GPU/deferred pointer still referencing the ring is NOT
  // consumed. The bool models a caller assertion, not a verified GPU fence.
  bool consume(const Frame& f,bool payload_lifetime_finished) {
    if (m_shared.closed.load(std::memory_order_acquire)) return false;
    if (!payload_lifetime_finished || f.generation!=m_shared.generation ||
        f.sequence!=m_sequence+1 || !f.words || f.end<f.begin ||
        f.end-f.begin!=f.words || f.words>m_capacity-1 || f.begin<m_end)
      return fail();
    const auto offset=m_end%m_capacity;
    const auto padding=(offset+f.words>=m_capacity)?m_capacity-offset:0;
    if (padding>std::numeric_limits<uint64_t>::max()-m_end ||
        f.begin!=m_end+padding ||
        f.end>m_shared.published_end.load(std::memory_order_acquire) ||
        f.sequence>m_shared.published_sequence.load(std::memory_order_acquire))
      return fail();
    m_end=f.end; m_sequence=f.sequence;
    m_shared.consumed.store(m_end,std::memory_order_release);
    return true;
  }
  uint64_t consumed_end() const {return m_end;}
private:
  bool fail() {m_shared.closed.store(true,std::memory_order_release);return false;}
  Shared& m_shared;
  uint64_t m_capacity,m_end,m_sequence=0;
};
}

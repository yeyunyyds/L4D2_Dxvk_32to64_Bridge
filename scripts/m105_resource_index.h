// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <cstdint>
#include <cstddef>

namespace ldb_m105_index {
// Source IDs are sparse. Links are one-based Host slots, zero is the sentinel.
// Protected by the existing FIFO/Writer lock. No per-Draw allocations.
template<std::size_t N> class Index {
  static_assert(N>0 && N<UINT32_MAX,"bounded index");
  std::array<uint32_t,N> heads_{}, next_{};
  static std::size_t bucket(uint32_t id) noexcept {
    return ((id ^ (id >> 16)) * 2654435761u) % N;
  }
public:
  template<class Rows>
  uint32_t find(uint32_t id,const Rows& rows) const noexcept {
    for(auto pos=heads_[bucket(id)];pos;pos=next_[pos-1])
      if(rows[pos-1].sourceId==id)return pos;
    return 0;
  }
  void insert(uint32_t id,uint32_t pos) noexcept {
    auto& head=heads_[bucket(id)];
    next_[pos-1]=head;
    head=pos;
  }
  bool erase(uint32_t id,uint32_t pos) noexcept {
    auto* link=&heads_[bucket(id)];
    while(*link && *link!=pos)link=&next_[*link-1];
    if(!*link)return false;
    *link=next_[pos-1];
    next_[pos-1]=0;
    return true;
  }
  void clear() noexcept {heads_.fill(0);next_.fill(0);}
};
}

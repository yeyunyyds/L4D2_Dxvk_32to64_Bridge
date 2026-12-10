// SPDX-License-Identifier: MIT
// Copyright (c) 2026 yeyunyyds.
// Producer-local, bounded bookkeeping. Shared lease ABI is unchanged.
#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>
#include <cstring>
namespace ldb_pscs {
template<uint32_t MaxLeases> class FreeSpans {
  struct Span { uint32_t first, pages; };
  std::array<Span, MaxLeases+1> spans{};
  uint32_t n=0, capacity=0;
  void erase(uint32_t i) {
    --n;
    if(i<n) std::memmove(&spans[i],&spans[i+1],(n-i)*sizeof(Span));
  }
  void consume(uint32_t i,uint32_t pages) {
    spans[i].first+=pages; spans[i].pages-=pages;
    if(!spans[i].pages)erase(i);
  }
public:
  void init(uint32_t pages) {
    if(!pages)throw std::invalid_argument("empty span pool");
    capacity=pages;n=1;spans[0]={0,pages};
  }
  bool take(uint32_t pages,uint32_t& first) {
    if(!pages)return false;
    for(uint32_t i=0;i<n;++i)if(spans[i].pages>=pages){
      first=spans[i].first;consume(i,pages);return true;
    }
    return false;
  }
  bool extend(uint32_t first,uint32_t pages) {
    if(!pages)return true;
    for(uint32_t i=0;i<n&&spans[i].first<=first;++i) {
      if(spans[i].first==first&&spans[i].pages>=pages){consume(i,pages);return true;}
    }
    return false;
  }
  void put(uint32_t first,uint32_t pages) {
    if(!pages||first>=capacity||pages>capacity-first)throw std::logic_error("span bounds");
    uint32_t i=0;while(i<n&&spans[i].first<first)++i;
    if((i&&spans[i-1].first+spans[i-1].pages>first)||(i<n&&first+pages>spans[i].first))
      throw std::logic_error("span overlap/double release");
    if(i&&spans[i-1].first+spans[i-1].pages==first) {
      spans[i-1].pages+=pages;
      if(i<n&&spans[i-1].first+spans[i-1].pages==spans[i].first){
        spans[i-1].pages+=spans[i].pages;erase(i);
      }
    } else if(i<n&&first+pages==spans[i].first) {
      spans[i].first=first;spans[i].pages+=pages;
    } else {
      if(n>=spans.size())throw std::logic_error("span table exhausted");
      if(i<n)std::memmove(&spans[i+1],&spans[i],(n-i)*sizeof(Span));
      spans[i]={first,pages};++n;
    }
  }
};
}

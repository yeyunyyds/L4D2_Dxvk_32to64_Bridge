// SPDX-License-Identifier: MIT
// C72/S3: allocation-free, fixed-window cache of ALREADY validated Host
// resource references within one synchronous DXVK v5 upload prefix.
// Keys are exact x64 Host-local pointer + source resource ID + kind.
// The cache does not own, dereference, or serialize pointers; ScopedOwners
// must retain a strong COM reference until the receiver finishes.
#pragma once
#include <array>
#include <cstdint>

namespace ldb_c72 {
template<uint32_t Slots=4>
class RecentValidated {
  static_assert(Slots>0 && Slots<=128,"bounded DXVK receiver cache only");
  struct Entry {
    const void* pointer=nullptr;
    uint32_t id=0,kind=0,index=0;
  };
  std::array<Entry,Slots> slots_{};
  uint32_t count_=0,next_=0;
public:
  bool find(const void* pointer,uint32_t id,uint32_t kind,
            uint32_t& ownerIndex) const noexcept {
    if(!pointer || !id || !kind)return false;
    for(uint32_t i=0;i<count_;++i) {
      const auto& item=slots_[i];
      if(item.pointer==pointer && item.id==id && item.kind==kind) {
        ownerIndex=item.index;
        return true;
      }
    }
    return false;
  }
  void add(const void* pointer,uint32_t id,uint32_t kind,
           uint32_t ownerIndex) noexcept {
    slots_[next_]={pointer,id,kind,ownerIndex};
    if(count_<Slots)++count_;
    next_=(next_+1)%Slots;
  }
};
} // namespace ldb_c72

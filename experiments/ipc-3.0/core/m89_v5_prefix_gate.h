// SPDX-License-Identifier: MIT
// Fast map-free v5 *preselector*, never a replacement for M80/DXVK validation.
#pragma once
#include <cstdint>
#include <cstring>
namespace ldb_m89 {
#pragma pack(push,4)
struct Header {
  uint16_t opcode,lane;
  uint32_t uid,object,bytes;
};
#pragma pack(pop)
static_assert(sizeof(Header)==16,"Native PSCS record ABI changed");
constexpr uint16_t NativeLane=4,Draw=129,DrawIndexed=130,VsFloat=142,PsFloat=157;
constexpr uint32_t MaxRecords=128;
inline bool eligible(const uint8_t* raw,uint32_t bytes,uint32_t records) noexcept {
  if(!raw || !bytes || !records || records>MaxRecords)return false;
  uint32_t cursor=0;
  bool hasConstant=false,hasDraw=false;
  for(uint32_t i=0;i<records;++i) {
    if(cursor>bytes || bytes-cursor<sizeof(Header))return false;
    Header h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=sizeof(h);
    if(h.lane!=NativeLane || h.bytes%4 || h.bytes>bytes-cursor)return false;
    hasConstant |= h.opcode==VsFloat || h.opcode==PsFloat;
    hasDraw |= h.opcode==Draw || h.opcode==DrawIndexed;
    cursor+=h.bytes;
  }
  return cursor==bytes && hasConstant && hasDraw;
}
}

// SPDX-License-Identifier: MIT
// C68: Host-owned C63 arena in-place DISCARD/NOOVERWRITE compaction.
// This never touches borrowed IPC bytes, DXVK allocation or client protocol.
// Caller MUST pass the exact mutable C63 byteArena and keep it alive through
// the synchronous v5 submit. Every rejection leaves ALL input bytes untouched.
#pragma once
#include "c62_upload_receiver.h"
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>

namespace ldb_c68 {
struct Group {
  uint32_t id=0,kind=0,offset=0,length=0,first=0;
  IUnknown* owner=nullptr;
};
inline bool coalesceOwned(const ldb_c62::Update* updates,uint32_t count,
                          uint8_t* ownedArena,size_t ownedSize,
                          std::array<ldb_c62::Update,ldb_c62::MaxUpdates>& out,
                          uint32_t& outCount) {
  outCount=0;
  if(!updates || !ownedArena || count<2 || count>ldb_c62::MaxUpdates ||
     !ownedSize || ownedSize>ldb_c62::MaxTotalBytes)
    return false;
  // Phase 1: completely validate against C63's exact packed, mutable
  // Host-owned allocation; no mutation, no output descriptor publication.
  std::array<Group,ldb_c62::MaxUpdates> groups{};
  uint32_t groupCount=0;
  size_t cursor=0;
  for(uint32_t i=0;i<count;++i) {
    const auto& u=updates[i];
    if(!u.id || !u.hostLocal || !u.data || !u.length ||
       (u.kind!=ldb_c62::VertexBuffer && u.kind!=ldb_c62::IndexBuffer) ||
       (u.flags!=D3DLOCK_DISCARD && u.flags!=D3DLOCK_NOOVERWRITE) ||
       u.length>ldb_c62::MaxSingleBytes ||
       u.offset>std::numeric_limits<uint32_t>::max()-u.length ||
       cursor>ownedSize || u.length>ownedSize-cursor ||
       u.data!=ownedArena+cursor)
      return false;
    cursor+=u.length;
    uint32_t match=groupCount;
    for(uint32_t j=0;j<groupCount;++j)
      if(groups[j].id==u.id) {match=j;break;}
    if(match==groupCount) {
      if(u.flags!=D3DLOCK_DISCARD)return false;
      groups[groupCount++]={u.id,u.kind,u.offset,u.length,i,u.hostLocal};
    } else {
      const auto& g=groups[match];
      // Same resource identity and one fully initialized DISCARD epoch.
      if(g.kind!=u.kind || g.owner!=u.hostLocal ||
         u.flags!=D3DLOCK_NOOVERWRITE ||
         u.offset<g.offset || u.offset-g.offset>g.length ||
         u.length>g.length-(u.offset-g.offset))
        return false;
    }
  }
  if(cursor!=ownedSize || groupCount==0 || groupCount>=count)
    return false;

  // Phase 2: no failure path after this point. C63 guarantees every payload
  // has its own packed span; sources cannot alias earlier DISCARD storage.
  for(uint32_t j=0;j<groupCount;++j)
    out[j]=updates[groups[j].first];
  for(uint32_t i=0;i<count;++i) {
    if(updates[i].flags!=D3DLOCK_NOOVERWRITE)continue;
    const auto& u=updates[i];
    for(uint32_t j=0;j<groupCount;++j) {
      const auto& g=groups[j];
      if(g.id!=u.id)continue;
      auto* destination=ownedArena+
        (out[j].data-ownedArena)+(u.offset-g.offset);
      std::memcpy(destination,u.data,u.length);
      break;
    }
  }
  outCount=groupCount;
  return true;
}
} // namespace ldb_c68

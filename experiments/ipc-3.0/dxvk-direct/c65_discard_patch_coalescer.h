// SPDX-License-Identifier: MIT
// C65 proof-only compression of D3D9 dynamic VB/IB DISCARD followed by
// NOOVERWRITE patches within the SAME INITIALIZED byte interval.
// Input is a C63 barrier-free, immutable Host-owned batch. No renderer,
// Host live path, x86 wire or v5 DXVK API invokes this candidate yet.
#pragma once
#include "c62_upload_receiver.h"
#include <cstdint>
#include <cstring>
#include <vector>
namespace ldb_c65 {
struct Input {
  uint32_t id,kind,offset,length,flags;
  const uint8_t* bytes;
};
struct Output {
  uint32_t id,kind,offset,flags;
  std::vector<uint8_t> bytes;
};
enum class Status { Safe, Ineligible };
inline Status coalesce(const Input* input,uint32_t count,
                       std::vector<Output>& out) {
  out.clear();
  if(!input||!count||count>ldb_c62::MaxUpdates)
    return Status::Ineligible;
  uint32_t total=0;
  try {
    out.reserve(count);
    for(uint32_t i=0;i<count;++i) {
      const auto& u=input[i];
      if(!u.id||!u.bytes||!u.length||
         u.length>ldb_c62::MaxSingleBytes||
         (u.kind!=ldb_c62::VertexBuffer &&
          u.kind!=ldb_c62::IndexBuffer) ||
         UINT32_MAX-u.offset<u.length ||
         u.length>ldb_c62::MaxTotalBytes-total)
        {out.clear();return Status::Ineligible;}
      total+=u.length;
      Output* match=nullptr;
      for(auto& item:out)
        if(item.id==u.id) {
          // Identical legacy resource ID may not change COM kind in one
          // barrier-free batch, even if future maps reuse that ID.
          if(item.kind!=u.kind){out.clear();return Status::Ineligible;}
          match=&item;
          break;
        }
      if(!match) {
        // Only an initial DISCARD establishes an entire known writable
        // interval. No fabricated untouched/undefined bytes are allowed.
        if(u.flags!=D3DLOCK_DISCARD) {
          out.clear();return Status::Ineligible;
        }
        Output record{u.id,u.kind,u.offset,u.flags,{}};
        record.bytes.assign(u.bytes,u.bytes+u.length);
        out.push_back(std::move(record));
      }else {
        // A subsequent NOOVERWRITE merely patches the same allocated slice.
        // Never grow beyond known initial bytes, cross a second DISCARD,
        // accept default locks, or fold readback/Draw barriers.
        if(u.flags!=D3DLOCK_NOOVERWRITE ||
           u.offset<match->offset ||
           u.offset-match->offset>match->bytes.size() ||
           u.length>match->bytes.size()-(u.offset-match->offset)) {
          out.clear();return Status::Ineligible;
        }
        std::memcpy(match->bytes.data()+(u.offset-match->offset),
                    u.bytes,u.length);
      }
    }
  }catch(...){out.clear();return Status::Ineligible;}
  return Status::Safe;
}
} // namespace ldb_c65

// SPDX-License-Identifier: MIT
// C63: Host-owned deferred x86 Unlock payloads. NOT an IPC layout.
// No pointers into the incoming PSCS block or SharedHeap survive enqueue.
// Flush BEFORE the next non-upload command, Native Draw, Destroy or Reset.
#pragma once
#include "c62_upload_receiver.h"
#include <cstdint>
#include <cstring>
#include <utility>
#include <vector>

namespace ldb_c63 {
struct OwnedUpdate {
  uint32_t uid=0;         // preserve original legacy command identity
  uint32_t id=0;
  uint32_t kind=0;
  uint32_t offset=0;
  uint32_t flags=0;
  std::vector<uint8_t> bytes;
};
enum class FlushResult { Empty, Complete, Reject, Partial };
class Pending {
  std::vector<OwnedUpdate> updates_;
  uint32_t total_=0;
public:
  bool empty() const {return updates_.empty();}
  uint32_t count() const {return static_cast<uint32_t>(updates_.size());}
  uint32_t totalBytes() const {return total_;}
  void clear() {updates_.clear(); total_=0;}
  bool canAppend(uint32_t length) const {
    return length && length<=ldb_c62::MaxSingleBytes &&
      updates_.size()<ldb_c62::MaxUpdates &&
      total_<=ldb_c62::MaxTotalBytes-length;
  }
  // Reject unsupported flags, invalid IDs and sizes BEFORE taking ownership.
  // Caller flushes existing queue on false, then uses the original Host path.
  bool enqueue(uint32_t uid,uint32_t id,uint32_t kind,uint32_t offset,
               uint32_t flags,const void* data,uint32_t size) {
    if(!id || !data || (kind!=ldb_c62::VertexBuffer &&
                        kind!=ldb_c62::IndexBuffer) ||
       (flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE)) ||
       ((flags&D3DLOCK_DISCARD) && (flags&D3DLOCK_NOOVERWRITE)) ||
       !canAppend(size))return false;
    OwnedUpdate u{};
    u.uid=uid;u.id=id;u.kind=kind;u.offset=offset;u.flags=flags;
    try {
      const auto* begin=static_cast<const uint8_t*>(data);
      u.bytes.assign(begin,begin+size);
      updates_.push_back(std::move(u));
    }catch(...){return false;} // no incomplete record published
    total_+=size;
    return true;
  }
  template<class Resolver,class Submit>
  FlushResult flush(Resolver&& resolve,Submit&& submit) {
    if(empty())return FlushResult::Empty;
    // Stable byte pointers are constructed AFTER all copies and moves.
    // Do not let the incoming producer reuse PSCS blocks after this point.
    std::vector<ldb_c62::Update> desc;
    try {desc.reserve(updates_.size());}
    catch(...){return FlushResult::Reject;}
    for(const auto& u:updates_) {
      IUnknown* pointer=resolve(u.id,u.kind);
      if(!pointer)return FlushResult::Reject;
      desc.push_back({u.id,u.kind,u.offset,
        static_cast<uint32_t>(u.bytes.size()),u.flags,
        pointer,u.bytes.data()});
    }
    uint32_t executed=0;
    const auto outcome=submit(desc.data(),static_cast<uint32_t>(desc.size()),
                              &executed);
    if(outcome==ldb_c62::Status::Ok && executed==desc.size()) {
      clear();return FlushResult::Complete;
    }
    // This is a fatal Host error; do not scalar-replay any consumed packet.
    return executed ? FlushResult::Partial : FlushResult::Reject;
  }
};
} // namespace ldb_c63

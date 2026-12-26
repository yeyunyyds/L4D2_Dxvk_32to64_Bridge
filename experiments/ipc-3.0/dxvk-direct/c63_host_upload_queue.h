// SPDX-License-Identifier: MIT
// C63: Host-owned deferred x86 Unlock payloads. NOT an IPC layout.
// No pointers into the incoming PSCS block or SharedHeap survive enqueue.
// Flush BEFORE the next non-upload command, Native Draw, Destroy or Reset.
#pragma once
#include "c62_upload_receiver.h"
#include <array>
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
  uint32_t length=0;
  uint32_t arenaOffset=0;
};
enum class FlushResult { Empty, Complete, Reject, Partial };
class Pending {
  std::vector<OwnedUpdate> updates_;
  // All small IPC payloads share ONE growable allocation rather than a heap
  // allocation per Unlock. Cleared batches retain capacity for reuse.
  std::vector<uint8_t> byteArena_;
  uint32_t total_=0;
public:
  bool empty() const {return updates_.empty();}
  uint32_t count() const {return static_cast<uint32_t>(updates_.size());}
  uint32_t totalBytes() const {return total_;}
  void clear() {updates_.clear(); byteArena_.clear(); total_=0;}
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
    const auto old=byteArena_.size();
    u.arenaOffset=static_cast<uint32_t>(old);
    u.length=size;
    try {
      const auto* begin=static_cast<const uint8_t*>(data);
      byteArena_.insert(byteArena_.end(),begin,begin+size);
      updates_.push_back(std::move(u));
    }catch(...){
      byteArena_.resize(old);
      return false; // no incomplete record published
    }
    total_+=size;
    return true;
  }
  // C68 extension: gives an opt-in synchronous submit callback mutable access
  // ONLY to this queue's already-owned arena. Default flush remains compatible.
  template<class Resolver,class Submit>
  FlushResult flushWithArena(Resolver&& resolve,Submit&& submit) {
    if(empty())return FlushResult::Empty;
    // Stable byte pointers are constructed AFTER all arena growth.
    // No source PSCS or SharedHeap pointer survives into the submission.
    // C71/S3: fixed-size, stack-owned descriptors. The original bounded
    // queue cannot exceed MaxUpdates, so flushing never allocates an extra
    // heap vector on the Host's synchronous submission hot path.
    // Do not zero all 128 slots: only [0, descCount) is published,
    // and every published descriptor is fully initialized below.
    std::array<ldb_c62::Update,ldb_c62::MaxUpdates> desc;
    uint32_t descCount=0;
    for(const auto& u:updates_) {
      IUnknown* pointer=resolve(u.id,u.kind);
      if(!pointer)return FlushResult::Reject;
      desc[descCount++]={u.id,u.kind,u.offset,
        u.length,u.flags,
        pointer,byteArena_.data()+u.arenaOffset};
    }
    uint32_t executed=0;
    const auto outcome=submit(desc.data(),descCount,
                              &executed,byteArena_.data(),byteArena_.size());
    if(outcome==ldb_c62::Status::Ok && executed==descCount) {
      clear();return FlushResult::Complete;
    }
    // This is a fatal Host error; do not scalar-replay any consumed packet.
    return executed ? FlushResult::Partial : FlushResult::Reject;
  }
  template<class Resolver,class Submit>
  FlushResult flush(Resolver&& resolve,Submit&& submit) {
    return flushWithArena(std::forward<Resolver>(resolve),
      [&](const ldb_c62::Update* list,uint32_t n,uint32_t* executed,
          uint8_t*,size_t) {
        return submit(list,n,executed);
      });
  }
};
} // namespace ldb_c63

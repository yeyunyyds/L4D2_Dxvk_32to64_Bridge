// SPDX-License-Identifier: MIT
// C73/S3: optional synchronous, borrowed-byte single Unlock fastpath.
// Caller guarantees that original validated PSCS input bytes stay live
// through the entire callback (before unpinRead/end_read_data).
// Never retain the input pointer; never use for a pending/multi-record batch.
#pragma once
#include "c62_upload_receiver.h"
#include <cstdint>
#include <utility>
namespace ldb_c73 {
enum class Outcome : uint8_t { Bypass=0, Complete=1, Fatal=2 };

template<class Submit>
Outcome tryBorrowed(bool optedIn,bool currentPublishedLast,
                    bool pendingQueueEmpty,bool inputStillLive,
                    const ldb_c62::Update& u,Submit&& submit) {
  if(!optedIn || !currentPublishedLast || !pendingQueueEmpty ||
     !inputStillLive || !u.id || !u.hostLocal || !u.data || !u.length ||
     u.length>ldb_c62::MaxSingleBytes ||
     (u.kind!=ldb_c62::VertexBuffer && u.kind!=ldb_c62::IndexBuffer) ||
     (u.flags&~(D3DLOCK_DISCARD|D3DLOCK_NOOVERWRITE)) ||
     ((u.flags&D3DLOCK_DISCARD) && (u.flags&D3DLOCK_NOOVERWRITE)))
    return Outcome::Bypass;

  ldb_c62::Result result{};
  uint32_t executed=0;
  const auto status=std::forward<Submit>(submit)(&u,&result,&executed);
  if(status==ldb_c62::Status::Ok && executed==1 &&
     result.id==u.id && result.hresult>=0)
    return Outcome::Complete;
  // The v5 receiver preflight returns Unsupported only BEFORE mutation.
  // Any attempted/partial execution, bad output, exception or ambiguous
  // backend failure is fatal. Never replay through legacy Lock/Unlock.
  if(status==ldb_c62::Status::Unsupported && executed==0)
    return Outcome::Bypass;
  return Outcome::Fatal;
}
} // namespace ldb_c73

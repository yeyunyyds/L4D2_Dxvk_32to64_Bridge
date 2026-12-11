// SPDX-License-Identifier: MIT
// S2 C72: zero-copy fusion of physically adjacent NOOVERWRITE VB/IB writes.
// Only for barrier-free C63 Host-owned batches. The original descriptors,
// original Host bytes, x86 wire, and DXVK v5 ABI are never changed.
#pragma once
#include "c62_upload_receiver.h"
#include <array>
#include <cstddef>
#include <cstdint>

namespace ldb_c72 {
enum class Status { Invalid, Unchanged, Fused };

// Returns Invalid without mutating either the original arena or the outputs.
// On Fused, each output is a view into the caller's exact packed, Host-owned
// arena. That arena must live through the synchronous DXVK v5 submission.
// The caller acknowledges original logical commands ONLY on full v5 success;
// a partial v5 failure must never trigger scalar replay.
inline Status fuseAdjacent(
    const ldb_c62::Update* input, uint32_t count,
    const uint8_t* ownedArena, size_t ownedBytes,
    std::array<ldb_c62::Update, ldb_c62::MaxUpdates>& output,
    uint32_t& outputCount) {
  outputCount = 0;
  if (!input || !ownedArena || !count ||
      count > ldb_c62::MaxUpdates || !ownedBytes ||
      ownedBytes > ldb_c62::MaxTotalBytes)
    return Status::Invalid;

  // Phase 1: validate every item and its exact Host-owned packed provenance.
  // Never inspect pointer ranges by subtracting unrelated allocations.
  size_t cursor = 0;
  for (uint32_t i = 0; i < count; ++i) {
    const auto& u = input[i];
    if (!u.id || !u.hostLocal || !u.data || !u.length ||
        (u.kind != ldb_c62::VertexBuffer &&
         u.kind != ldb_c62::IndexBuffer) ||
        (u.flags != 0 && u.flags != D3DLOCK_DISCARD &&
         u.flags != D3DLOCK_NOOVERWRITE) ||
        u.length > ldb_c62::MaxSingleBytes ||
        u.offset > UINT32_MAX - u.length ||
        cursor > ownedBytes || u.length > ownedBytes - cursor ||
        u.data != ownedArena + cursor)
      return Status::Invalid;
    cursor += u.length;
  }
  if (cursor != ownedBytes)
    return Status::Invalid;

  // Phase 2: only fuse consecutive, adjoining NOOVERWRITE ranges for the
  // *same* exact Host COM resource and flag. No DISCARD, default lock, gap,
  // overlap, ID reuse, reordering, cross-resource gather or source copy.
  uint32_t fused = 0;
  for (uint32_t i = 0; i < count; ++i) {
    const auto& u = input[i];
    if (outputCount && u.flags == D3DLOCK_NOOVERWRITE) {
      auto& previous = output[outputCount - 1];
      if (previous.flags == D3DLOCK_NOOVERWRITE &&
          previous.id == u.id &&
          previous.kind == u.kind &&
          previous.hostLocal == u.hostLocal &&
          previous.offset + previous.length == u.offset &&
          previous.length <= ldb_c62::MaxSingleBytes - u.length &&
          previous.data + previous.length == u.data) {
        previous.length += u.length;
        ++fused;
        continue;
      }
    }
    output[outputCount++] = u;
  }
  return fused ? Status::Fused : Status::Unchanged;
}
} // namespace ldb_c72

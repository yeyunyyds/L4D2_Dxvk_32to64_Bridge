// SPDX-License-Identifier: MIT
// Local x64-only S1 entry for M105. Never place this context in a PSCS block.
#pragma once
#include "m103_dxvk_receiver.h"
#include "m105_integration_seam.h"

namespace ldb_s1m103 {
constexpr char VerifiedExport[] = "LdbDxvkM103ConsumeVerifiedM105V1";
// Optional diagnostic samples in current-thread cycles, NOT nanoseconds.
// Decode includes FNV. Never subtract an isolated hash replay from it.
struct Costs {
  uint64_t decodeWithFnv=0, verifyUid=0, resolve=0, comChecks=0, apply=0, release=0;
  uint32_t decodeCalls=0, records=0, uidChecks=0, pinCalls=0, qiCalls=0;
  uint32_t descriptorBytes=0, pinStorageBytes=0, indexBytes=0, fnvBytes=0;
  bool clockFailed=false;
};
// Bind once per real device/stream under M's original ordered owner.
// results, executed and costs are per-call, never shared across threads.
struct VerifiedContext {
  uint32_t size=sizeof(VerifiedContext);
  uint32_t capacity=0;
  ldb_m105::DeviceKey binding{};
  ldb_m105::Negotiated handshake{};
  IDirect3DDevice9* device=nullptr;
  RecordResult* results=nullptr;
  Costs* costs=nullptr; // null in normal operation
  uint32_t executed=0;
};
} // namespace ldb_s1m103

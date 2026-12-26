// SPDX-License-Identifier: MIT
// C44 lab: synchronous, unmodified PSCS Native records into a hypothetical
// DXVK extension. This is an ABI probe, NOT a production DXVK integration.
#pragma once
#include <cstdint>
#include <cstring>
#include <type_traits>

namespace ldb_c44 {
// Must match the prepared PSCS native lane; the API handshake must verify
// the actual wire/build fingerprint before a receiver is activated.
constexpr uint16_t NativeLane = 4;
constexpr uint32_t ReceiverAbi = 1;
struct NativeHeader {
  uint16_t opcode;
  uint16_t lane;
  uint32_t uid;
  uint32_t object;
  uint32_t bytes;
};
static_assert(sizeof(NativeHeader) == 16 && alignof(NativeHeader) == 4,
              "PSCS native header layout drift");
static_assert(std::is_trivially_copyable<NativeHeader>::value,
              "PSCS header must be bytes-only");

enum class Result : uint32_t {
  Accepted = 0,
  BadArguments = 1,
  Malformed = 2,
  NotSupported = 3,
  IncompleteExecution = 4,
};
// preflight(op,width) must be pure, and verify the exact opcode width table.
// apply() executes in order, synchronously, while the Host holds a live block
// lease. It reads the ORIGINAL payload bytes; no Host repacking/copying.
// If apply() fails after partial execution, never fall back and replay.
template<class Preflight, class Apply>
Result dispatchNativePrefix(const uint8_t* data, uint32_t size,
                            uint32_t records, Preflight preflight, Apply apply) {
  if (!data || !records || !size || records > size / sizeof(NativeHeader))
    return Result::BadArguments;
  // Complete validation pass BEFORE invoking any backend operation.
  uint32_t pos = 0;
  for (uint32_t index = 0; index < records; ++index) {
    if (pos > size || size - pos < sizeof(NativeHeader))
      return Result::Malformed;
    NativeHeader h{};
    std::memcpy(&h, data + pos, sizeof(h));
    pos += sizeof(h);
    if (!h.opcode || h.lane != NativeLane || !h.bytes || (h.bytes & 3u) ||
        h.bytes > size - pos || h.bytes > 256)
      return Result::Malformed;
    if (!preflight(h.opcode, h.bytes / 4))
      return Result::NotSupported;
    pos += h.bytes;
  }
  if (pos != size)
    return Result::Malformed;
  pos = 0;
  for (uint32_t index = 0; index < records; ++index) {
    NativeHeader h{};
    std::memcpy(&h, data + pos, sizeof(h));
    pos += sizeof(h);
    if (!apply(h, data + pos, h.bytes))
      return Result::IncompleteExecution;
    pos += h.bytes;
  }
  return Result::Accepted;
}

// Proposed Host-local extension ABI. This symbol does not exist in stock DXVK.
// A modified DXVK DLL would export LdbDxvkQueryBatchV1 and return an ABI/fingerprint-
// matched synchronous function. Device pointer is resolved *inside the Host*,
// never serialized from x86; no CS C++ objects or resource pointers cross IPC.
#ifdef _WIN32
#define LDB_C44_CALL __cdecl
#else
#define LDB_C44_CALL
#endif
using SubmitNativePrefixV1 = Result (LDB_C44_CALL *)(
    void* hostLocalD3D9Device, const uint8_t* bytes, uint32_t byteCount,
    uint32_t recordCount);
struct ReceiverV1 {
  uint32_t structSize;
  uint32_t abi;
  uint32_t protocolFingerprint;
  uint32_t reserved;
  SubmitNativePrefixV1 submit;
};
using QueryReceiverV1 = const ReceiverV1* (LDB_C44_CALL *)(
    uint32_t requestedAbi, uint32_t protocolFingerprint);
inline bool compatible(const ReceiverV1* r, uint32_t fingerprint) {
  return r && r->structSize == sizeof(ReceiverV1) &&
         r->abi == ReceiverAbi && r->protocolFingerprint == fingerprint &&
         r->reserved == 0 && r->submit;
}
} // namespace ldb_c44

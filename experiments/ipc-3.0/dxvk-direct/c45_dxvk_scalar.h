// SPDX-License-Identifier: MIT
// Experimental DXVK v2.6.1-only scalar entrypoint. NOT game-ready.
#pragma once
#include <d3d9.h>
#include <cstdint>
#include <type_traits>
#include "c45_dxvk_identity.h" // generated from the exact experimental source seam

namespace ldb_c45 {
constexpr uint32_t Abi = 2;
constexpr uint16_t NativeLane = 4;
// Private COM identity marker; only a patched DXVK D3D9 device grants it.
inline constexpr GUID DeviceMarker =
  {0xd19b51c4,0x69d3,0x48b5,{0x85,0xb3,0x4d,0x72,0xc3,0x1a,0x50,0x71}};
struct Header {
  uint16_t opcode;
  uint16_t lane;
  uint32_t uid;
  uint32_t object;
  uint32_t bytes;
};
static_assert(sizeof(Header) == 16 && alignof(Header) == 4, "PSCS native ABI");
static_assert(std::is_trivially_copyable<Header>::value, "trivially copyable");
struct Reply { uint32_t uid; int32_t result; };
static_assert(sizeof(Reply) == 8, "C45 reply ABI");
enum class Result : uint32_t {
  Accepted = 0, BadArguments = 1, Malformed = 2,
  NotSupported = 3, IncompleteExecution = 4, WrongDevice = 5,
};
using SubmitV2 = Result (__cdecl *)(
    IDirect3DDevice9* hostDevice, const uint8_t* originalBlock,
    uint32_t size, uint32_t records,
    uint16_t renderStateOpcode, uint16_t samplerStateOpcode,
    Reply* replies, uint32_t replyCapacity, uint32_t* completed);
struct ReceiverV2 {
  uint32_t structSize, abi, fingerprint, reserved;
  SubmitV2 submit;
};
using QueryV2 = const ReceiverV2* (__cdecl *)(uint32_t abi, uint32_t fingerprint);
inline bool compatible(const ReceiverV2* r, uint32_t fingerprint) {
  return r && r->structSize == sizeof(ReceiverV2) &&
         r->abi == Abi && r->fingerprint == fingerprint &&
         r->reserved == 0 && r->submit;
}
const ReceiverV2* query(uint32_t abi, uint32_t fingerprint);
} // namespace ldb_c45

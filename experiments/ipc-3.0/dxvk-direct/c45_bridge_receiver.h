// SPDX-License-Identifier: MIT
// C45 experimental DXVK x64 receiver interface. Deliberately not shipped to
// normal Host or Client. All types are fixed-width except the Host-local COM
// device pointer. Requires the same bitness and a capability handshake.
#pragma once
#include <cstdint>
#include <d3d9.h>

namespace ldb_c45 {
constexpr uint32_t Abi = 1;
constexpr uint32_t ProtocolFingerprint = 0xC4506963u;
constexpr uint16_t NativeLane = 4;
constexpr uint16_t SetRenderState = 105;  // pinned Bridge Commands enum
constexpr uint16_t SetSamplerState = 117; // pinned Bridge Commands enum
constexpr uint32_t MaxRecords = 128;
constexpr uint32_t MaxRecordBytes = 256;
static const GUID DeviceMarker = {
  0xa355bce4,0xb627,0x4386,{0x9e,0xc2,0x45,0x21,0x5f,0xe9,0x03,0x11}
};
#pragma pack(push, 4)
struct Record {
  uint16_t opcode;
  uint16_t lane;
  uint32_t uid;
  uint32_t object;
  uint32_t bytes;
};
struct PerRecordResult {
  uint32_t uid;
  int32_t hresult;
};
#pragma pack(pop)
static_assert(sizeof(Record) == 16, "C45 PSCS Native record ABI drift");
static_assert(sizeof(PerRecordResult) == 8, "C45 HRESULT record ABI drift");
enum class Status : uint32_t {
  Ok=0,
  BadInput=1,
  Unsupported=2,
  WrongDevice=3,
  PartialFailure=4,
};
using SubmitV1 = Status (__cdecl *)(
  IDirect3DDevice9* hostLocalDevice, uint32_t expectedDeviceId,
  const uint8_t* nativeBytes, uint32_t bytes, uint32_t records,
  PerRecordResult* results, uint32_t resultCapacity,
  uint32_t* executed);
struct ReceiverV1 {
  uint32_t structSize;
  uint32_t abi;
  uint32_t protocolFingerprint;
  uint32_t reserved;
  uint16_t opRenderState;
  uint16_t opSamplerState;
  uint32_t maxRecords;
  SubmitV1 submit;
};
using QueryV1 = const ReceiverV1* (__cdecl *)(
  uint32_t requestedAbi, uint32_t protocolFingerprint);
inline bool compatible(const ReceiverV1* r) {
  return r && r->structSize == sizeof(ReceiverV1) &&
    r->abi == Abi && r->protocolFingerprint == ProtocolFingerprint &&
    r->reserved == 0 && r->opRenderState == SetRenderState &&
    r->opSamplerState == SetSamplerState &&
    r->maxRecords == MaxRecords && r->submit;
}
} // namespace ldb_c45

// SPDX-License-Identifier: MIT
// C45A intentionally calls existing DXVK D3D9 setters: no claimed speedup.
#include "c45_dxvk_scalar.h"
#include <cstring>

namespace ldb_c45 {
namespace {
Result submit(IDirect3DDevice9* device, const uint8_t* data,
              uint32_t size, uint32_t records, uint16_t rs, uint16_t ss,
              Reply* replies, uint32_t capacity, uint32_t* completed) {
  if (completed) *completed = 0;
  if (!device || !data || !replies || !completed || !size || !records ||
      !rs || !ss || rs == ss || capacity < records ||
      records > size / (sizeof(Header) + 4))
    return Result::BadArguments;
  // Validate the ENTIRE original shared block before any state mutation.
  uint32_t pos = 0;
  uint32_t object = 0;
  for (uint32_t i = 0; i < records; i++) {
    if (pos > size || size - pos < sizeof(Header))
      return Result::Malformed;
    Header h{};
    std::memcpy(&h, data + pos, sizeof(h));
    pos += sizeof(h);
    if (!h.opcode || h.lane != NativeLane || !h.bytes || (h.bytes & 3) ||
        h.bytes > 256 || h.bytes > size - pos)
      return Result::Malformed;
    if (h.opcode == rs ? h.bytes != 8 : h.opcode == ss ? h.bytes != 12 : true)
      return Result::NotSupported;
    if (i && h.object != object)
      return Result::NotSupported; // one Host-local device per batch
    object = h.object;
    pos += h.bytes;
  }
  if (pos != size) return Result::Malformed;
  // Reject a foreign D3D9 device; QueryInterface reference is temporary.
  void* validated = nullptr;
  if (FAILED(device->QueryInterface(DeviceMarker, &validated)) || !validated)
    return Result::WrongDevice;
  static_cast<IDirect3DDevice9*>(validated)->Release();
  pos = 0;
  for (uint32_t i = 0; i < records; i++) {
    Header h{};
    std::memcpy(&h, data + pos, sizeof(h));
    pos += sizeof(h);
    uint32_t words[3]{};
    std::memcpy(words, data + pos, h.bytes);
    pos += h.bytes;
    HRESULT hr = h.opcode == rs
      ? device->SetRenderState(static_cast<D3DRENDERSTATETYPE>(words[0]), words[1])
      : device->SetSamplerState(words[0], static_cast<D3DSAMPLERSTATETYPE>(words[1]), words[2]);
    replies[i] = {h.uid, static_cast<int32_t>(hr)};
    *completed = i + 1;
  }
  return Result::Accepted;
}
} // namespace
const ReceiverV2* query(uint32_t abi, uint32_t fingerprint) {
  static const ReceiverV2 receiver = {
    sizeof(ReceiverV2), Abi, LDB_C45_PROTOCOL_FINGERPRINT, 0, &submit
  };
  return abi == Abi && fingerprint == LDB_C45_PROTOCOL_FINGERPRINT &&
         fingerprint != 0 ? &receiver : nullptr;
}
} // namespace ldb_c45

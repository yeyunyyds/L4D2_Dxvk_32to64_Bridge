// SPDX-License-Identifier: MIT
// C45 deliberately small *real DXVK DLL* ingress. The public Host->DXVK
// caller is NOT wired into LDB runtime yet. This first-stage receiver proves
// COM-device identity, batch ABI, ordering and HRESULT propagation. It calls
// the existing concrete D3D9 frontend methods, so no FPS improvement is implied.
#include "d3d9_device.h"
#include "c45_bridge_receiver.h"

#include <cstring>

namespace {
using namespace ldb_c45;

bool preflight(const uint8_t* raw, uint32_t size, uint32_t count,
               uint32_t expectedId) {
  uint32_t cursor = 0;
  for (uint32_t i = 0; i < count; ++i) {
    if (cursor > size || size-cursor < sizeof(Record))
      return false;
    Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor += sizeof(h);
    const uint32_t words = h.opcode == SetRenderState ? 2u :
                           h.opcode == SetSamplerState ? 3u : 0u;
    if (!words || h.lane != NativeLane || !h.uid ||
        h.object != expectedId || h.bytes != words*4 ||
        h.bytes > size-cursor)
      return false;
    cursor += h.bytes;
  }
  return cursor == size;
}

Status __cdecl submitToDxvk(IDirect3DDevice9* device, uint32_t expectedId,
    const uint8_t* raw, uint32_t size, uint32_t count,
    PerRecordResult* out, uint32_t capacity, uint32_t* executed) {
  if (executed) *executed = 0;
  if (!device || !raw || !out || !executed ||
      !count || count > MaxRecords || capacity < count ||
      !size || size > MaxRecords * (sizeof(Record)+MaxRecordBytes))
    return Status::BadInput;
  // Transactional preflight: NEVER execute a prefix before validating all
  // bytes. Prevents double execution on a malformed suffix.
  if (!preflight(raw,size,count,expectedId))
    return Status::Unsupported;

  IDirect3DDevice9Ex* marker = nullptr;
  if (FAILED(device->QueryInterface(DeviceMarker,
                         reinterpret_cast<void**>(&marker))) || !marker)
    return Status::WrongDevice;
  // The marker is recognized ONLY by this modified DXVK implementation; the
  // QI result points to its own D3D9DeviceEx IDirect3DDevice9Ex base.
  auto* concrete = static_cast<dxvk::D3D9DeviceEx*>(marker);
  Status finalStatus = Status::Ok;
  try {
    uint32_t cursor = 0;
    for (uint32_t i=0; i<count; ++i) {
      Record h{};
      std::memcpy(&h,raw+cursor,sizeof(h));
      cursor+=sizeof(h);
      uint32_t fields[3]{};
      std::memcpy(fields,raw+cursor,h.bytes);
      cursor+=h.bytes;
      HRESULT hr = h.opcode == SetRenderState
        ? concrete->SetRenderState(static_cast<D3DRENDERSTATETYPE>(fields[0]), fields[1])
        : concrete->SetSamplerState(fields[0],static_cast<D3DSAMPLERSTATETYPE>(fields[1]),fields[2]);
      out[i] = PerRecordResult{h.uid,static_cast<int32_t>(hr)};
      *executed = i+1;
    }
  } catch (...) {
    // Some previous records may already have been applied. The Host must
    // NEVER send this batch through ordinary replay after this status.
    finalStatus = Status::PartialFailure;
  }
  marker->Release();
  return finalStatus;
}
} // anonymous

extern "C" __declspec(dllexport)
const ldb_c45::ReceiverV1* __cdecl LdbDxvkQueryBatchV1(
    uint32_t requestedAbi, uint32_t protocolFingerprint) {
  static const ldb_c45::ReceiverV1 receiver {
    sizeof(ldb_c45::ReceiverV1), ldb_c45::Abi,
    ldb_c45::ProtocolFingerprint, 0,
    ldb_c45::SetRenderState, ldb_c45::SetSamplerState,
    ldb_c45::MaxRecords, &submitToDxvk
  };
  if (requestedAbi != ldb_c45::Abi ||
      protocolFingerprint != ldb_c45::ProtocolFingerprint)
    return nullptr;
  return &receiver;
}

// SPDX-License-Identifier: MIT
// C50 actual DXVK-owned Native state -> Draw ingress.
// All-byte preflight BEFORE mutation; the already-attested D3D9DeviceEx
// executes its original PrepareDraw and EmitCsCmd path with a single lock.
// Does not transmit C++ CS chunk bytes between x86 and x64 processes.
#include "d3d9_device.h"
#include "c50_bridge_receiver.h"
#include <cstring>
namespace {
using namespace ldb_c50;
bool validPrefix(const uint8_t* raw,uint32_t bytes,uint32_t count,uint32_t deviceId) {
  uint32_t cursor=0;
  bool draw=false;
  for(uint32_t i=0;i<count;++i) {
    if(cursor>bytes || bytes-cursor<sizeof(Record))return false;
    Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=sizeof(h);
    const auto n=words(h.opcode);
    if(!n || h.lane!=ldb_c45::NativeLane || h.object!=deviceId ||
       h.bytes!=n*sizeof(uint32_t) || h.bytes>bytes-cursor)
      return false;
    draw |= h.opcode==DrawPrimitive || h.opcode==DrawIndexedPrimitive;
    cursor+=h.bytes;
  }
  // Unlike C45, this interface is explicitly a Draw-containing slice;
  // State-only records are sent to the existing receiver/fallback.
  return draw && cursor==bytes;
}
Status __cdecl submit(IDirect3DDevice9* device,uint32_t object,
    const uint8_t* bytes,uint32_t size,uint32_t count,
    PerRecordResult* results,uint32_t capacity,uint32_t* executed) {
  if(executed)*executed=0;
  if(!device || !bytes || !results || !executed || !count ||
     count>MaxRecords || capacity<count || !size ||
     size>MaxRecords*(sizeof(Record)+MaxRecordBytes))
    return Status::BadInput;
  if(!validPrefix(bytes,size,count,object))
    return Status::Unsupported;
  IDirect3DDevice9Ex* marker=nullptr;
  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,
         reinterpret_cast<void**>(&marker))) || !marker)
    return Status::WrongDevice;
  auto* dxvk=static_cast<dxvk::D3D9DeviceEx*>(marker);
  auto status=Status::Ok;
  try {
    dxvk->C50ApplyNativeDrawBatch(bytes,count,results,executed);
  } catch (...) {
    // Some state changes or Draws may have been recorded; NEVER replay.
    status=Status::PartialFailure;
  }
  marker->Release();
  return status;
}
} // namespace
extern "C" __declspec(dllexport)
const ldb_c50::ReceiverV2* __cdecl LdbDxvkQueryDrawBatchV2(
    uint32_t abi,uint32_t fingerprint) {
  static const ReceiverV2 api{
    sizeof(ReceiverV2),Abi,ProtocolFingerprint,0,
    RenderState,SamplerState,DrawPrimitive,DrawIndexedPrimitive,
    MaxRecords,&submit
  };
  return abi==Abi && fingerprint==ProtocolFingerprint?&api:nullptr;
}

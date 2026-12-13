// SPDX-License-Identifier: MIT
// Versioned ORIGINAL control/reply-lane resource registration receipt. This
// is NOT M100 data and NOT a new IPC lane. The current Bridge legacy Create
// response contains HRESULT only: the production original reply extension
// is still required before any sender can call applyAuthenticated().
#pragma once
#include "m105_host_source_lifecycle_receipts.h"
#include "m105_source_resource_receipts.h"
#include <cstdint>
#include <cstring>
#include <type_traits>
namespace ldb_m105_lifecycle_wire {
constexpr uint32_t Magic=0x3552434c; // "LCR5" little endian
constexpr uint16_t Abi=1;
struct alignas(8) Wire {
  uint64_t sessionNonce=0;
  uint64_t originalOrdinal=0;
  ldb_m100::ResourceToken token{};
  uint32_t magic=Magic;
  uint32_t bytes=64;
  uint32_t sourceId=0;
  uint32_t originalUid=0;
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  uint16_t abi=Abi;
  uint16_t event=0;
  uint32_t reserved=0;
};
static_assert(sizeof(Wire)==64 && std::is_trivially_copyable<Wire>::value,
              "original control receipt x86/x64 ABI");
inline bool encode(const ldb_m105_host_lifecycle::Receipt& r,Wire* out){
  if(!out || !r.device.sessionNonce || !r.device.streamId ||
     !r.device.deviceEpoch || !r.sourceId ||
     !r.token.slot || !r.token.generation || r.token.reserved ||
     r.token.deviceEpoch!=r.device.deviceEpoch)return false;
  Wire w{};
  w.sessionNonce=r.device.sessionNonce;w.originalOrdinal=r.originalOrdinal;
  w.token=r.token;w.sourceId=r.sourceId;w.originalUid=r.originalUid;
  w.streamId=r.device.streamId;w.deviceEpoch=r.device.deviceEpoch;
  w.event=uint16_t(r.event);
  if(w.event!=1 && w.event!=2)return false;
  *out=w;return true;
}
inline bool decode(const void* input,size_t bytes,Wire* out){
  if(!input || !out || bytes!=sizeof(Wire))return false;
  Wire w{};std::memcpy(&w,input,sizeof(w));
  if(w.magic!=Magic || w.abi!=Abi || w.bytes!=sizeof(Wire) ||
     w.reserved || !w.sessionNonce || !w.streamId || !w.deviceEpoch ||
     !w.sourceId || !w.token.slot || !w.token.generation ||
     w.token.deviceEpoch!=w.deviceEpoch ||
     w.token.reserved || w.event<1 || w.event>2 ||
     (w.token.kind!=uint16_t(ldb_m100::Kind::VertexBuffer) &&
      w.token.kind!=uint16_t(ldb_m100::Kind::IndexBuffer) &&
      w.token.kind!=uint16_t(ldb_m100::Kind::Texture2D)))return false;
  *out=w;return true;
}
// MUST execute under the original Client DeviceBridge writer/resource lock.
// Authentication is a real original reply correlated with the request UID,
// ordinal and successfully negotiated session; never a raw copied blob from
// an unrelated queue. A successful old HRESULT alone is NOT authentication.
template<size_t N>
bool applyAuthenticated(ldb_m105_source::Receipts<N>& source,
    const ldb_m101_callsite::TrustedIdentity& identity,
    const void* bytes,size_t count,uint32_t expectedOriginalUid,
    uint64_t expectedOrdinal,bool originalReplyAuthenticated) {
  if(!originalReplyAuthenticated)return false;
  Wire w{};
  if(!decode(bytes,count,&w) ||
     w.sessionNonce!=identity.sessionNonce ||
     w.streamId!=identity.streamId ||
     w.deviceEpoch!=identity.deviceEpoch ||
     w.originalUid!=expectedOriginalUid ||
     w.originalOrdinal!=expectedOrdinal)return false;
  const auto kind=ldb_m100::Kind(w.token.kind);
  if(w.event==uint16_t(ldb_m105_host_lifecycle::Event::Created))
    return source.confirmedCreate(identity,w.sourceId,kind,w.token,true);
  return source.confirmedRetire(identity,w.sourceId,w.token,true);
}
} // namespace ldb_m105_lifecycle_wire

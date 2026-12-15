// SPDX-License-Identifier: MIT
// S2 M101: source D3D9 call -> canonical M100 typed *ONE-record* adapter.
// EXPERIMENTAL, game default OFF. This does NOT mint original source UID,
// own the PSCS queue, allocate credit, register resources or change M100 wire.
// Original DeviceBridge mutex + M105 UID receipt/lease must own publication.
#pragma once
#include "m101_direct_writer.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <limits>
namespace ldb_m101_callsite {
using ldb_m100::ResourceToken;
using ldb_m100::Kind;
using ldb_m100::Opcode;

// The real game D3D9 callsite must pass the already allocated original
// object-id (not a raw x86 pointer) to an existing, authoritative object
// creation/retirement/Reset identity service. No "generation=1" guesses.
struct TrustedIdentity {
  uint64_t sessionNonce=0;
  uint64_t sourceDeviceIdentity=0; // in-process ID; NOT a wire pointer
  uint32_t streamId=0;
  uint32_t deviceEpoch=0;
  bool negotiatedFullV1=false;
};
using ResolveExistingFn=bool(*)(void* ctx,const TrustedIdentity&,
                               uint32_t originalResourceId,Kind expected,
                               ResourceToken* out);
struct ResourceAuthority {
  void* context=nullptr;
  ResolveExistingFn resolveExisting=nullptr;
};
enum class CallKind : uint8_t {
  SetStreamSource, SetIndices, SetTexture, SetVSFloat,
  SetPSFloat, DrawIndexed, UnsupportedSyncOrState
};
// These values are captured from the existing public D3D9 call on its
// original serializing path. No additional UID or reply is allocated.
struct Call {
  CallKind kind=CallKind::UnsupportedSyncOrState;
  uint32_t originalResourceId=0;
  uint32_t streamOrStage=0;
  uint32_t offsetBytes=0;
  uint32_t strideBytes=0;
  uint32_t startRegister=0;
  uint32_t registerCount=0;
  const float* vectors=nullptr; // 4*registerCount source values, caller-owned
  ldb_m100::DrawIndexed indexed{}; // same signed baseVertex as original D3D9
};
enum class Result : uint8_t {
  FastEligible, LegacyBeforePublish, InvalidTrustState
};
constexpr uint32_t MaxFloatPayload=4+16*16;
struct Prepared {
  Opcode opcode=Opcode::BindVB;
  uint32_t bytes=0;
  std::array<uint8_t,MaxFloatPayload> body{};
  // Only ONE record's payload is on the stack, never an assembled PSCS packet.
};
static_assert(sizeof(Prepared)<=272,"per-record temporary must be bounded");
inline bool trusted(const TrustedIdentity& id) {
  return id.negotiatedFullV1 && id.sessionNonce &&
         id.sourceDeviceIdentity && id.streamId && id.deviceEpoch;
}
inline bool resolveToken(const ResourceAuthority& auth,
                         const TrustedIdentity& id,
                         uint32_t resourceId,Kind kind,ResourceToken& out) {
  out={};
  if(!resourceId || !auth.resolveExisting ||
     !auth.resolveExisting(auth.context,id,resourceId,kind,&out))return false;
  return out.slot && out.slot!=UINT32_MAX &&
         out.generation && out.generation!=UINT32_MAX &&
         out.deviceEpoch==id.deviceEpoch &&
         out.kind==uint16_t(kind) && out.reserved==0;
}
template<bool Materialize,class T>
inline void store(Prepared& out,Opcode op,const T& value) {
  static_assert(sizeof(T)<=MaxFloatPayload,"max one-record staging");
  out.opcode=op;out.bytes=uint32_t(sizeof(T));
  if constexpr(Materialize)
    std::memcpy(out.body.data(),&value,sizeof(T));
}
// This single-call adapter should be invoked under the original source Writer
// mutex after preflight of the WHOLE contiguous eligible batch. Any
// unsupported call is flushed on the ORIGINAL ordered legacy channel BEFORE
// reserving a fast lease and UID. After publication, NEVER scalar-replay.
template<bool Materialize=true>
inline Result prepare(const Call& call,const TrustedIdentity& id,
                      const ResourceAuthority& auth,Prepared& out) {
  if constexpr(Materialize)out={};
  else out.bytes=0; // source/float payload is NEVER copied in preflight
  if(!trusted(id))return Result::InvalidTrustState;
  ResourceToken token{};
  switch(call.kind){
    case CallKind::SetStreamSource:{
      if(call.streamOrStage>=16 || !call.strideBytes ||
         call.strideBytes>4096 ||
         !resolveToken(auth,id,call.originalResourceId,Kind::VertexBuffer,token))
        return Result::LegacyBeforePublish;
      const ldb_m100::BindVB rec{token,call.streamOrStage,
                                call.offsetBytes,call.strideBytes};
      store<Materialize>(out,Opcode::BindVB,rec);return Result::FastEligible;
    }
    case CallKind::SetIndices:{
      if(!resolveToken(auth,id,call.originalResourceId,Kind::IndexBuffer,token))
        return Result::LegacyBeforePublish;
      store<Materialize>(out,Opcode::BindIB,ldb_m100::BindIB{token});
      return Result::FastEligible;
    }
    case CallKind::SetTexture:{
      // Null texture unbind and Cube/Volume/other texture kinds are legal
      // ordinary D3D9 but unsupported by M100 v1. Preserve legacy ordering.
      if(call.streamOrStage>=16 ||
         !resolveToken(auth,id,call.originalResourceId,Kind::Texture2D,token))
        return Result::LegacyBeforePublish;
      store<Materialize>(out,Opcode::BindTexture,
            ldb_m100::BindTexture{token,call.streamOrStage});
      return Result::FastEligible;
    }
    case CallKind::SetVSFloat:
    case CallKind::SetPSFloat:{
      if(!call.vectors || !call.registerCount || call.registerCount>16 ||
         call.startRegister>UINT16_MAX ||
         call.startRegister+call.registerCount>256u)
        return Result::LegacyBeforePublish;
      ldb_m100::FloatRange range{
        uint16_t(call.startRegister),uint16_t(call.registerCount)};
      out.opcode=call.kind==CallKind::SetVSFloat?
          Opcode::SetVSFloat:Opcode::SetPSFloat;
      out.bytes=uint32_t(sizeof(range))+call.registerCount*16u;
      if constexpr(Materialize){
        std::memcpy(out.body.data(),&range,sizeof(range));
        std::memcpy(out.body.data()+sizeof(range),call.vectors,
                    call.registerCount*16u);
      }
      return Result::FastEligible;
    }
    case CallKind::DrawIndexed:{
      const auto& draw=call.indexed;
      if(draw.primitiveType!=4 || !draw.numVertices ||
         !draw.primitiveCount)
        return Result::LegacyBeforePublish;
      store<Materialize>(out,Opcode::DrawIndexed,draw);return Result::FastEligible;
    }
    default:return Result::LegacyBeforePublish; // reply/barrier/unknown
  }
}
// Serialized exactly once to caller's existing m101::Writer, using the UID
// authorized by M's existing s_cmdUID under its mutex. No UID creation here.
inline bool appendOriginalUid(ldb_m101::Writer& writer,
                             uint32_t originalUid,const Prepared& in) {
  if(!in.bytes || in.bytes>MaxFloatPayload)return false;
  return writer.append(in.opcode,originalUid,in.body.data(),in.bytes);
}

inline Result preflightBatch(const Call* calls,uint32_t count,
                             const TrustedIdentity& identity,
                             const ResourceAuthority& authority) {
  // MUST run BEFORE source UID allocation or original UploadPool credit.
  // No second record packet: one temporary Prepared object is reused.
  if(!calls || !count || count>ldb_m100::MaxRecords)
    return Result::LegacyBeforePublish;
  Prepared one{};
  for(uint32_t i=0;i<count;++i) {
    const Result r=prepare<false>(calls[i],identity,authority,one);
    if(r!=Result::FastEligible)return r;
  }
  return Result::FastEligible;
}
inline bool appendBatchAuthorized(ldb_m101::Writer& writer,
                           const Call* calls,uint32_t count,
                           const TrustedIdentity& identity,
                           const ResourceAuthority& authority,
                           const uint32_t* originalUids) {
  // ORIGINAL Writer lock and original per-call UID receipt are the authority.
  // UID gaps are legal, ordinal positions are NOT UIDs. No new counter.
  // Changing identity after preflight is a hard failure; no scalar replay.
  if(!calls || !originalUids || !count || count>ldb_m100::MaxRecords ||
     !writer.active() || writer.recordCount()!=0)return false;
  Prepared one{};
  for(uint32_t i=0;i<count;++i) {
    if(originalUids[i]==UINT32_MAX ||
       (i && originalUids[i]<=originalUids[i-1]) ||
       prepare<true>(calls[i],identity,authority,one)!=Result::FastEligible ||
       !appendOriginalUid(writer,originalUids[i],one))
      return false;
  }
  return writer.recordCount()==count;
}
} // namespace ldb_m101_callsite

// SPDX-License-Identifier: MIT
#pragma once
#include "m101_d3d9_typed_mapper.h"
#include "m105_pscs_original_uid_receipt.h"

namespace ldb_m108 {
using namespace ldb_m100;
using namespace ldb_m101_callsite;
constexpr uint32_t Limit=64;
constexpr uint32_t BudgetUs=150;
constexpr uint32_t Prefix=sizeof(ldb_m105_provenance::Envelope)+4;
static_assert(Limit<=MaxRecords);
struct Stream {
  uint8_t* bytes=nullptr;
  BlockHeader header{};
  uint32_t first=0,draws=0,updates=0,wide=0;
  uint64_t opened=0,vb=0,ib=0;
  uint32_t count()const {return header.recordCount;}
  bool due(uint64_t now)const {return count() && now-opened>=BudgetUs;}
  void begin(uint8_t* dest,uint32_t capacity,const TrustedIdentity& id,
             uint32_t uid,uint64_t ordinal,uint64_t block,uint64_t lease,uint64_t now){
    *this={};bytes=dest;first=uid;opened=now;
    auto& h=header;
    h.magic=ldb_m100::Magic;h.abi=Abi;h.headerBytes=sizeof(h);
    h.flags=FlagAsyncNoReply;h.requiredCaps=SupportedCapabilities;
    h.sessionNonce=id.sessionNonce;h.streamId=id.streamId;h.deviceEpoch=id.deviceEpoch;
    h.firstSequence=ordinal;h.blockSequence=block;h.leaseId=lease;
    h.reservedCapacity=capacity;h.reserved=Compact108;
    std::memcpy(bytes+sizeof(h),&uid,4);h.payloadBytes=4;
  }
  bool room(uint32_t n)const {
    return bytes && count()<Limit && n<=MaxPayload-header.payloadBytes &&
      sizeof(header)+header.payloadBytes+n<=header.reservedCapacity;
  }
  bool append(Opcode op,const void* body,uint32_t n,const uint8_t* upload=nullptr,const float* vectors=nullptr){
    const bool render=op==Opcode::Render106;
    if(!body || !n || n>MaxPayload || n%4 || !room(render?8:4+n))return false;
    auto* p=bytes+sizeof(header)+header.payloadBytes;
    uint16_t words[2]={uint16_t(op),uint16_t(n)};
    if(render){
      if(n!=sizeof(State106))return false;
      State106 s;std::memcpy(&s,body,n);
      if(!s.a || s.a>209 || s.c)return false;
      words[1]=uint16_t(s.a);n=4;std::memcpy(p+4,&s.b,4);
    }else if(op==Opcode::Update106){
      if((count() && !(features109(header.reserved)&4u)) || !upload || n<sizeof(Update106))return false;
      ++updates;
      Update106 u;std::memcpy(&u,body,sizeof(u));
      if(!u.length || u.length>Chunk106 || updateBytes106(u.length)!=n)return false;
      std::memcpy(p+4,&u,sizeof(u));
      std::memcpy(p+4+sizeof(u),upload,u.length);
      if(n>sizeof(u)+u.length)std::memset(p+4+sizeof(u)+u.length,0,n-sizeof(u)-u.length);
      if(header.reserved==Compact108)(Kind(u.token.kind)==Kind::VertexBuffer?vb:ib)+=u.length;
    }else if(vectors){
      if(!(features109(header.reserved)&2u) || (op!=Opcode::SetVSFloat && op!=Opcode::SetPSFloat))return false;
      FloatRange range{};std::memcpy(&range,body,sizeof(range));
      if(!range.registerCount || uint32_t(range.startRegister)+range.registerCount>256 ||
         n!=4u+16u*range.registerCount)return false;
      std::memcpy(p+4,&range,4);std::memcpy(p+8,vectors,n-4);
      wide+=range.registerCount>16;
    }else{
      std::memcpy(p+4,body,n);
      if(header.reserved==Compact108 && op==Opcode::DrawIndexed)++draws;
    }
    std::memcpy(p,words,4);header.payloadBytes+=4+n;++header.recordCount;
    return true;
  }
  bool seal(ldb_m105_provenance::Envelope& proof){
    if(!count() || first>UINT32_MAX-count())return false;
    auto& h=header;
    uint32_t hash=h.reserved==NoFnv108?0u:2166136261u;
    if(hash)for(uint32_t i=0;i<h.payloadBytes;i++){hash^=bytes[sizeof(h)+i];hash*=16777619u;}
    h.fnv1aPayload=hash;
    std::memcpy(bytes,&h,sizeof(h));
    proof.sessionNonce=h.sessionNonce;proof.streamId=h.streamId;proof.deviceEpoch=h.deviceEpoch;
    proof.leaseId=h.leaseId;proof.blockSequence=h.blockSequence;proof.firstSequence=h.firstSequence;
    proof.uidCount=count();proof.blockBytes=uint32_t(sizeof(h))+h.payloadBytes;
    return ldb_m105_provenance::writeRange108(bytes-Prefix,Prefix+h.reservedCapacity,proof,first);
  }
};
} // namespace ldb_m108

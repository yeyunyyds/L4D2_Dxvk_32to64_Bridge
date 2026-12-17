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
  // Only borrow vector bytes from this same unpublished block. The consumer
  // validates every backward reference before applying any step.
  uint8_t* packet=nullptr;
  uint8_t* previous=nullptr;
  uint8_t* history[2]{};
  uint32_t direct=0,steps=0,packets=0,folded=0,paired=0,refs=0,saved=0,merged=0;
  bool packetAppend(Opcode op,const void* body,uint32_t n,const float* vectors){
    auto* cursor=bytes+sizeof(header)+header.payloadBytes;
    auto* p=cursor+(packet?0:4);
    Step110 x{};
    uint32_t len=4;
    if(op==Opcode::DrawIndexed){
      if(n!=sizeof(DrawIndexed) || !packet)return false;
      x.kind=Draw110;len=n;std::memcpy(p+4,body,n);++paired;
    }else if(op==Opcode::Render106 || op==Opcode::Sampler106){
      if(n!=sizeof(State106))return false;
      State106 st;std::memcpy(&st,body,n);
      if(op==Opcode::Render106){
        if(!st.a || st.a>209 || st.c)return false;
        x={Render110,uint8_t(st.a),0};std::memcpy(p+4,&st.b,4);
      }else{
        if(st.a>=16 || !st.b || st.b>13)return false;
        x={Sampler110,uint8_t(st.a),uint16_t(st.b)};std::memcpy(p+4,&st.c,4);
      }
    }else{
      FloatRange r;std::memcpy(&r,body,sizeof(r));
      if(!vectors || !r.registerCount || uint32_t(r.startRegister)+r.registerCount>256 ||
         n!=4u+16u*r.registerCount)return false;
      const bool vs=op==Opcode::SetVSFloat;
      x={uint8_t(vs?VS110:PS110),uint8_t(r.startRegister),r.registerCount};
      wide+=r.registerCount>16;
      len=16u*r.registerCount;
      auto& old=history[vs?0:1];
      if(previous){
        Step110 last;std::memcpy(&last,previous,4);
        if(last.kind==x.kind && last.index+last.count==x.index){
          last.count=uint16_t(last.count+x.count);
          std::memcpy(previous,&last,4);std::memcpy(cursor,vectors,len);
          header.payloadBytes+=len;
          uint16_t total=uint16_t(cursor+len-packet-4);
          std::memcpy(packet+2,&total,2);++folded;++merged;
          old=previous;return true;
        }
      }
      if((features109(header.reserved)&16u) && len>=48 && old &&
          !std::memcmp(old,&x,4) && !std::memcmp(old+4,vectors,len)){
        const uint32_t back=uint32_t(p-old);
        x.kind=vs?RefVS110:RefPS110;
        std::memcpy(p+4,&back,4);++refs;saved+=len-4;len=4;
      }else{
        std::memcpy(p+4,vectors,len);old=p;
      }
    }
    std::memcpy(p,&x,4);
    if(!packet){packet=cursor;++header.recordCount;++packets;steps=0;}
    else ++folded;
    uint16_t pair[2]={uint16_t(Opcode::Packet110),uint16_t(p+len-packet)};
    std::memcpy(packet,pair,4);
    header.payloadBytes+=uint32_t(p+4+len-cursor);
    previous=p;
    if(++steps==64 || op==Opcode::DrawIndexed){packet=nullptr;previous=nullptr;}
    return true;
  }
  // The current block is exclusively producer-owned until Unlock. A small
  // upload uses a padded header so the game gets a 16-byte aligned address.
  uint32_t smallUpdates=0,hits=0,bounced=0;
  uint32_t pad111()const{
    return uint32_t((16u-(uintptr_t(bytes+sizeof(header)+header.payloadBytes+32)&15u))&15u);
  }
  uint8_t* tail111(uint32_t len)const{
    if(!count() || features109(header.reserved)!=71 || !len || len>=4096 ||
       !room(4+pad111()+updateBytes106(len)))return nullptr;
    return bytes+sizeof(header)+header.payloadBytes+32+pad111();
  }
  bool commit111(const uint8_t* src,uint32_t len,const void* body){
    if(!src || tail111(len)!=src || !body)return false;
    Update106 u;std::memcpy(&u,body,sizeof(u));
    if(u.length!=len)return false;
    const uint32_t pad=pad111(),n=updateBytes106(len);
    auto* p=bytes+sizeof(header)+header.payloadBytes;
    const uint16_t pair[]={uint16_t(0x1110u+pad/4),uint16_t(n)};
    std::memcpy(p,pair,4);std::memset(p+4,0,pad);
    std::memcpy(p+4+pad,&u,sizeof(u));
    std::memset(p+4+pad+sizeof(u)+len,0,n-sizeof(u)-len);
    ++smallUpdates;++hits;++updates;direct+=len;
    header.payloadBytes+=4+pad+n;++header.recordCount;
    return true;
  }
  bool append(Opcode op,const void* body,uint32_t n,const uint8_t* upload=nullptr,const float* vectors=nullptr){
    const bool render=op==Opcode::Render106;
    if(!body || !n || n>MaxPayload || n%4 || !room(render?8:4+n))return false;
    if(features109(header.reserved)&8u){
      bool use=render || (packet && op==Opcode::DrawIndexed) ||
        (vectors && (op==Opcode::SetVSFloat || op==Opcode::SetPSFloat));
      if(op==Opcode::Sampler106 && n==sizeof(State106)){
        State106 sampler;std::memcpy(&sampler,body,n);use=sampler.a<16;
      }
      if(use){
        if(!room(4+n))return false;
        return packetAppend(op,body,n,vectors);
      }
      packet=nullptr;previous=nullptr;
    }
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
      smallUpdates+=u.length<4096;
      std::memcpy(p+4,&u,sizeof(u));
      if(features109(header.reserved)&32u){
        if(upload!=p+4+sizeof(u) || count())return false;
        direct=u.length;
      }else std::memcpy(p+4+sizeof(u),upload,u.length);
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
    uint32_t hash=(h.reserved==NoFnv108 || h.reserved==Lite112 || h.reserved==Direct113 || h.reserved==BatchTag114)?0u:2166136261u;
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

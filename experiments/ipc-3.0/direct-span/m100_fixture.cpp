// SPDX-License-Identifier: MIT
// Actual native x86/x64 compilable golden vector and strict synthetic rejection.
#include "m100_contract.h"
#include "m100_host_handoff.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace ldb_m100;
template<class T> void add(std::vector<uint8_t>& v,const T& value) {
  const auto* p=reinterpret_cast<const uint8_t*>(&value);
  v.insert(v.end(),p,p+sizeof(T));
}
void record(std::vector<uint8_t>& v,Opcode op,uint32_t uid,const uint8_t* data,
            uint32_t n) {
  RecordHeader h{};h.opcode=uint16_t(op);h.lane=Lane;h.uid=uid;
  h.payloadBytes=n;add(v,h);v.insert(v.end(),data,data+n);
}
template<class T> void recordValue(std::vector<uint8_t>& v,Opcode op,uint32_t uid,
                                   const T& t){record(v,op,uid,
            reinterpret_cast<const uint8_t*>(&t),sizeof(t));}
std::vector<uint8_t> make() {
  std::vector<uint8_t> v;
  const ResourceToken vb{7,3,2,uint16_t(Kind::VertexBuffer),0};
  const ResourceToken ib{8,2,2,uint16_t(Kind::IndexBuffer),0};
  const ResourceToken tx{9,5,2,uint16_t(Kind::Texture2D),0};
  recordValue(v,Opcode::BindVB,500,BindVB{vb,0,0,32});
  recordValue(v,Opcode::BindIB,501,BindIB{ib});
  recordValue(v,Opcode::BindTexture,502,BindTexture{tx,0});
  // Use explicit serialization instead of passing padded native structs.
  std::vector<uint8_t> one;add(one,FloatRange{3,1});
  for (float f:std::array<float,4>{1.0f,2.0f,3.0f,4.0f})add(one,f);
  record(v,Opcode::SetVSFloat,503,one.data(),uint32_t(one.size()));
  one.clear();add(one,FloatRange{5,1});
  for (float f:std::array<float,4>{0.5f,0.25f,0.0f,1.0f})add(one,f);
  record(v,Opcode::SetPSFloat,504,one.data(),uint32_t(one.size()));
  recordValue(v,Opcode::DrawIndexed,505,DrawIndexed{4,0,0,3,0,1});
  assert(v.size()==224);
  BlockHeader h{};h.magic=Magic;h.abi=Abi;
  h.headerBytes=sizeof(BlockHeader);h.flags=FlagAsyncNoReply;
  h.requiredCaps=SupportedCapabilities;h.sessionNonce=0xa1a2a3a4a5a6a7a8ULL;
  h.streamId=1;h.deviceEpoch=2;h.firstSequence=1000;h.blockSequence=42;
  h.recordCount=6;h.payloadBytes=uint32_t(v.size());
  h.reservedCapacity=4096;h.replyCount=0;
  h.leaseId=0x1122334455667788ULL;h.fnv1aPayload=fnv1a(v.data(),v.size());
  std::vector<uint8_t> out;add(out,h);out.insert(out.end(),v.begin(),v.end());
  assert(out.size()==304);assert(envelope(out.data(),out.size(),h,4096,7));
  DecodedBatch parsed{};assert(decodeOnce(out.data(),out.size(),h,parsed)==Delivery::Accepted);
  assert(parsed.count==6 && parsed.records[0].uid==500 &&
         parsed.records[5].uid==505 && parsed.records[5].opcode==Opcode::DrawIndexed);
  return out;
}
void reject(const std::vector<uint8_t>& origin,size_t offset,uint8_t value){
  auto bytes=origin;bytes[offset]=value;
  BlockHeader h{};std::memcpy(&h,origin.data(),80);
  assert(!envelope(bytes.data(),bytes.size(),h,4096,7));
}
int main(int argc,char**argv) {
  const auto v=make();BlockHeader h{};std::memcpy(&h,v.data(),80);
  reject(v,0,0);reject(v,4,2);reject(v,12,0xff);
  reject(v,28,3);reject(v,48,0);reject(v,60,1);
  auto badChecksum=v;badChecksum[72]=0;DecodedBatch decodedHash{};
  assert(envelope(badChecksum.data(),badChecksum.size(),h,4096,7));
  assert(decodeOnce(badChecksum.data(),badChecksum.size(),h,decodedHash)==Delivery::PreflightRejectedNoEffects);
  auto corrupt=v;corrupt[80]=0;DecodedBatch decoded{};
  assert(envelope(corrupt.data(),corrupt.size(),h,4096,7)); // Host never scans body
  assert(decodeOnce(corrupt.data(),corrupt.size(),h,decoded)==Delivery::PreflightRejectedNoEffects);
  assert(decoded.count==0);
  // Tamper LAST primitive so the checksum is VALID but semantics are INVALID.
  // The full preflight must fail before applying any earlier record.
  auto badTail=v;badTail[300]=0; // primitiveCount 1 -> 0 in final record
  const uint32_t newHash=fnv1a(badTail.data()+80,224);
  std::memcpy(badTail.data()+72,&newHash,sizeof(newHash));
  DecodedBatch tailDecoded{};
  assert(decodeOnce(badTail.data(),badTail.size(),h,tailDecoded)==
         Delivery::PreflightRejectedNoEffects);
  assert(tailDecoded.count==0);

  assert(!envelope(v.data(),v.size()-1,h,4096,7));
  assert(!envelope(v.data(),v.size(),h,4095,7));
  assert(!envelope(v.data(),v.size(),h,4096,3));
  h.leaseId++;assert(!envelope(v.data(),v.size(),h,4096,7));
  // Host adapter integration check: true pointer to one borrowed shared span.
  std::array<uint8_t,4096> mapping{};
  std::memcpy(mapping.data()+64,v.data(),v.size());
  SlotDescriptor slot{};slot.state=uint32_t(SlotState::Published);
  slot.offset=64;slot.capacityBytes=4096-64;
  slot.committedBytes=uint32_t(v.size());slot.ownerBlockSequence=42;
  BlockHeader inSlot{};std::memcpy(&inSlot,mapping.data()+64,80);
  // Slot capacity in the header must match granted capacity.
  inSlot.reservedCapacity=4096-64;
  std::memcpy(mapping.data()+64,&inSlot,80);
  auto cas=[](SlotDescriptor& d,SlotState from,SlotState to){
    if(d.state!=uint32_t(from))return false;
    d.state=uint32_t(to);return true;}; // only LOCAL fixture CAS, not production
  uint32_t invokes=0;ExpectedBlock expected{inSlot,7};
  auto submit=[&](const uint8_t* p,size_t n,const BlockHeader& exp){
    assert(p==mapping.data()+64);++invokes;
    DecodedBatch items{};auto rc=decodeOnce(p,n,exp,items);
    assert(rc==Delivery::Accepted && items.count==6);
    return rc;
  };
  assert(deliver(mapping.data(),mapping.size(),slot,expected,cas,submit)==Delivery::Accepted);
  assert(invokes==1 && slot.state==uint32_t(SlotState::Completed));
  assert(deliver(mapping.data(),mapping.size(),slot,expected,cas,submit)==Delivery::StaleLease);
  assert(invokes==1); // no duplicate replay
  slot.state=uint32_t(SlotState::Published);
  expected.identity.leaseId++;
  assert(deliver(mapping.data(),mapping.size(),slot,expected,cas,submit)==
         Delivery::PreflightRejectedNoEffects);
  assert(invokes==1 && slot.state==uint32_t(SlotState::Poisoned));
  if(argc==2) {
    FILE* fp=nullptr;
#ifdef _MSC_VER
    if(fopen_s(&fp,argv[1],"wb")!=0 || !fp)return 2;
#else
    fp=std::fopen(argv[1],"wb");if(!fp)return 2;
#endif
    const size_t n=std::fwrite(v.data(),1,v.size(),fp);
    if(std::fclose(fp)!=0||n!=v.size())return 3;
  }
  std::printf("M100_ABI_FIXTURE_PASS bytes=%zu records=6 lane=%u ",v.size(),Lane);
  std::printf("fnv1a=%08x\n",fnv1a(v.data()+80,224));
  return 0;
}

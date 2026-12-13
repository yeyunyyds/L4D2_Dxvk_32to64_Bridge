// SPDX-License-Identifier: MIT
// M105 integration check: exact S2 typed mapper against M's UNMODIFIED writer.
// This test deliberately uses nonzero block ordinal. Authentic seq0 is tested
// separately by M105 source-locked original-PSCS staging, not by altering S2.
#include "m101_d3d9_typed_mapper.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
using namespace ldb_m100;
using namespace ldb_m101;
using namespace ldb_m101_callsite;
static void require(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
struct Authority {bool retired=false;};
static bool resolve(void* p,const TrustedIdentity& id,uint32_t src,
                    Kind kind,ResourceToken* t){
  if(!t || static_cast<Authority*>(p)->retired || id.deviceEpoch!=2 ||
     id.sessionNonce!=0xa1a2a3a4a5a6a7a8ULL || id.sourceDeviceIdentity!=0x3456)
    return false;
  if(src==101 && kind==Kind::VertexBuffer)*t={7,3,2,uint16_t(kind),0};
  else if(src==102 && kind==Kind::IndexBuffer)*t={8,2,2,uint16_t(kind),0};
  else if(src==103 && kind==Kind::Texture2D)*t={9,5,2,uint16_t(kind),0};
  else return false;
  return true;
}
int main(){
  try{
    Authority a{};
    ResourceAuthority auth{&a,resolve};
    TrustedIdentity id{0xa1a2a3a4a5a6a7a8ULL,0x3456,1,2,true};
    std::array<float,4> v{{1,2,3,4}};
    std::array<Call,6> calls{};
    calls[0].kind=CallKind::SetStreamSource;calls[0].originalResourceId=101;calls[0].strideBytes=32;
    calls[1].kind=CallKind::SetIndices;calls[1].originalResourceId=102;
    calls[2].kind=CallKind::SetTexture;calls[2].originalResourceId=103;
    calls[3].kind=CallKind::SetVSFloat;calls[3].startRegister=3;calls[3].registerCount=1;calls[3].vectors=v.data();
    calls[4].kind=CallKind::SetPSFloat;calls[4].startRegister=5;calls[4].registerCount=1;calls[4].vectors=v.data();
    calls[5].kind=CallKind::DrawIndexed;calls[5].indexed={4,0,0,3,0,1};
    require(preflightBatch(calls.data(),6,id,auth)==Result::FastEligible,"metadata preflight");
    const std::array<uint32_t,6> uids{{600,602,607,610,625,650}};
    std::array<uint8_t,4096> region{};
    Grant g{};
    g.mappedBytes=region.data();g.capacity=4096;g.sessionNonce=id.sessionNonce;
    g.streamId=id.streamId;g.deviceEpoch=id.deviceEpoch;g.firstSequence=42;
    g.blockSequence=1;g.leaseId=27;g.capabilities=7;
    Writer w{};
    require(w.begin(g),"unmodified original M Writer begin");
    require(appendBatchAuthorized(w,calls.data(),6,id,auth,uids.data()),"single shared span append");
    uint32_t bytes=0;
    require(w.seal(&bytes),"seal");
    require(w.publish([](const Grant&,uint32_t){return true;},bytes),"publish");
    BlockHeader h{};std::memcpy(&h,region.data(),sizeof(h));
    DecodedBatch decoded{};
    require(h.recordCount==6 && h.firstSequence==42 && h.blockSequence==1 &&
            decodeOnce(region.data(),bytes,h,decoded)==Delivery::Accepted &&
            decoded.count==6,"decode exact original M100");
    for(unsigned i=0;i<6;++i)require(decoded.records[i].uid==uids[i],"original gapped UID");
    require(w.counters().payloadRescanBytes==0,"no extra payload scan");
    a.retired=true;
    require(preflightBatch(calls.data(),6,id,auth)!=Result::FastEligible,"retirement fails closed");
    a.retired=false;
    calls[2].originalResourceId=0;
    require(preflightBatch(calls.data(),6,id,auth)==Result::LegacyBeforePublish,"null bind legacy");
    std::puts("M105_S2_TYPED_MAPPER_ORIGINAL_WRITER_PASS records=6 uid_gaps=1 legacy=1");
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"M105_S2_MAPPER_FAIL %s\n",e.what());return 1;}
}

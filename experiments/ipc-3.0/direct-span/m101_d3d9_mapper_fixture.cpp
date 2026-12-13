// SPDX-License-Identifier: MIT
// Native x86/x64 public D3D9 API value mapping + exact M100 304B golden.
// The resource authority is a test stub, NOT real game Create/Destroy hooks.
// Also verifies first authentic StreamWriter block 0 under M105-only opt-in.
#include "m101_d3d9_typed_mapper.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
using namespace ldb_m100;
using namespace ldb_m101;
using namespace ldb_m101_callsite;
static void ck(bool b,const char* message){if(!b)throw std::runtime_error(message);}
static std::vector<uint8_t> golden(const char* name){
  std::ifstream in(name);ck(bool(in),"no canonical golden");
  const std::string all((std::istreambuf_iterator<char>(in)),{});
  std::string hex;
  for(char c:all)if(c!=' '&&c!='\r'&&c!='\n'&&c!='\t')hex+=c;
  ck(hex.size()%2==0,"odd canonical hex");
  std::vector<uint8_t> v;
  for(size_t i=0;i<hex.size();i+=2)
    v.push_back(uint8_t(std::stoul(hex.substr(i,2),nullptr,16)));
  return v;
}
struct ActualAuthority {
  uint64_t session=0xa1a2a3a4a5a6a7a8ULL;
  uint64_t device=0x3456;
  uint32_t epoch=2;
  bool retired=false;
  unsigned resolves=0;
};
static bool sourceResolve(void* p,const TrustedIdentity& id,
                          uint32_t srcId,Kind kind,ResourceToken* out) {
  auto& a=*static_cast<ActualAuthority*>(p);
  ++a.resolves;
  if(a.retired || !out || !id.negotiatedFullV1 ||
     id.sessionNonce!=a.session ||
     id.sourceDeviceIdentity!=a.device || id.deviceEpoch!=a.epoch)
    return false;
  if(srcId==101 && kind==Kind::VertexBuffer)
    *out=ResourceToken{7,3,a.epoch,uint16_t(kind),0};
  else if(srcId==102 && kind==Kind::IndexBuffer)
    *out=ResourceToken{8,2,a.epoch,uint16_t(kind),0};
  else if(srcId==103 && kind==Kind::Texture2D)
    *out=ResourceToken{9,5,a.epoch,uint16_t(kind),0};
  else return false;
  return true;
}
static std::array<Call,6> six(const float* vs,const float* ps) {
  std::array<Call,6> calls{};
  calls[0].kind=CallKind::SetStreamSource;
  calls[0].originalResourceId=101;
  calls[0].streamOrStage=0;
  calls[0].offsetBytes=0;
  calls[0].strideBytes=32;
  calls[1].kind=CallKind::SetIndices;
  calls[1].originalResourceId=102;
  calls[2].kind=CallKind::SetTexture;
  calls[2].originalResourceId=103;
  calls[2].streamOrStage=0;
  calls[3].kind=CallKind::SetVSFloat;
  calls[3].startRegister=3;calls[3].registerCount=1;calls[3].vectors=vs;
  calls[4].kind=CallKind::SetPSFloat;
  calls[4].startRegister=5;calls[4].registerCount=1;calls[4].vectors=ps;
  calls[5].kind=CallKind::DrawIndexed;
  calls[5].indexed=DrawIndexed{4,0,0,3,0,1};
  return calls;
}
static bool fullyEligible(const std::array<Call,6>& c,
                          const TrustedIdentity& d,
                          const ResourceAuthority& a) {
  return preflightBatch(c.data(),uint32_t(c.size()),d,a)==
         Result::FastEligible;
}
static uint32_t publishOne(const std::array<Call,6>& calls,
                           const TrustedIdentity& trust,
                           const ResourceAuthority& authority,
                           Grant g,const std::array<uint32_t,6>& uids,
                           std::array<uint8_t,4096>& shared) {
  ck(fullyEligible(calls,trust,authority),
     "all calls eligible BEFORE source UID allocation/lease");
  g.mappedBytes=shared.data();
  Writer writer{};
  ck(writer.begin(g),"begin same old original shared region");
  ck(appendBatchAuthorized(writer,calls.data(),uint32_t(calls.size()),
                           trust,authority,uids.data()),
     "single-record-at-time mapping into original M101/PSCS writer");
  uint32_t bytes=0;ck(writer.seal(&bytes) && bytes==304,"M100 304 length");
  ck(writer.publish([](const Grant&,uint32_t committed){
    return committed==304;},bytes),"one original ordered publish");
  BlockHeader h{};std::memcpy(&h,shared.data(),sizeof(h));
  ck(h.firstSequence==g.firstSequence && h.blockSequence==g.blockSequence &&
     h.recordCount==6 && h.leaseId==g.leaseId,
     "real source ordinal and queue block unmodified");
  DecodedBatch d{};
  ck(envelope(shared.data(),bytes,h,g.capacity,7) &&
     decodeOnce(shared.data(),bytes,h,d)==Delivery::Accepted &&
     d.count==6,"authoritative M100 receiver once");
  for(uint32_t i=0;i<6;++i)
    ck(d.records[i].uid==uids[i],"preserve old per-call UIDs");
  ck(writer.counters().fnvInputBytes==224 &&
     writer.counters().payloadRescanBytes==0 &&
     writer.counters().copiedFromTemporary==128,
     "source copies and hash accounting");
  return bytes;
}
int main(int argc,char** argv) {
  try {
    ck(argc==2,"usage m101_d3d9_fixture canonical-m100-golden.hex");
    ActualAuthority reg{};
    ResourceAuthority authority{&reg,sourceResolve};
    TrustedIdentity trust{0xa1a2a3a4a5a6a7a8ULL,0x3456,1,2,true};
    const std::array<float,4> vs{{1,2,3,4}};
    const std::array<float,4> ps{{0.5f,0.25f,0,1}};
    auto calls=six(vs.data(),ps.data());
    ck(fullyEligible(calls,trust,authority),"six source operations eligible");
    Prepared scanOnly{};
    scanOnly.body.fill(0xa5);
    ck(prepare<false>(calls[3],trust,authority,scanOnly)==Result::FastEligible &&
       scanOnly.bytes==20,"float payload metadata preflight");
    for(uint8_t b:scanOnly.body)
      ck(b==0xa5,"preflight never builds a second temporary payload packet");
    Grant g{};g.capacity=4096;
    g.sessionNonce=trust.sessionNonce;
    g.streamId=trust.streamId;g.deviceEpoch=trust.deviceEpoch;
    g.firstSequence=1000;g.blockSequence=42;
    g.leaseId=0x1122334455667788ULL;
    g.capabilities=7;
    std::array<uint8_t,4096> shared{};
    const std::array<uint32_t,6> goldenUids{{500,501,502,503,504,505}};
    ck(publishOne(calls,trust,authority,g,goldenUids,shared)==304,"canonical writer");
    const auto exact=golden(argv[1]);
    ck(exact.size()==304 && !std::memcmp(shared.data(),exact.data(),304),
       "byte-for-byte original golden sample");

    Prepared p{};
    // All unsupported callsites must remain on ORIGINAL FIFO control path,
    // without minting any UID/allocating any M100 credit.
    auto bad=calls;
    bad[2].originalResourceId=0;
    ck(!fullyEligible(bad,trust,authority),"null texture fallback");
    bad=calls;bad[2].originalResourceId=999;
    ck(!fullyEligible(bad,trust,authority),"unknown texture ID fallback");
    bad=calls;bad[0].originalResourceId=102;
    ck(!fullyEligible(bad,trust,authority),"VB/IB type swap forbidden");
    bad=calls;bad[0].strideBytes=0;
    ck(!fullyEligible(bad,trust,authority),"invalid stride fallback");
    bad=calls;bad[2].streamOrStage=16;
    ck(!fullyEligible(bad,trust,authority),"unsupported texture stage");
    bad=calls;bad[3].registerCount=17;
    ck(!fullyEligible(bad,trust,authority),"large shader block fallback");
    bad=calls;bad[3].registerCount=2;bad[3].startRegister=255;
    ck(!fullyEligible(bad,trust,authority),"shader range crosses 256");
    bad=calls;bad[3].vectors=nullptr;
    ck(!fullyEligible(bad,trust,authority),"shader null array");
    bad=calls;bad[5].indexed.primitiveType=2;
    ck(!fullyEligible(bad,trust,authority),"only indexed triangle");
    bad=calls;bad[5].indexed.numVertices=0;
    ck(!fullyEligible(bad,trust,authority),"zero vertex indexed fallback");
    bad=calls;bad[4].kind=CallKind::UnsupportedSyncOrState;
    ck(!fullyEligible(bad,trust,authority),"Query Reset Present unknown legacy");
    auto different=trust;different.sourceDeviceIdentity=0xdead;
    ck(!fullyEligible(calls,different,authority),"device isolation");
    different=trust;different.negotiatedFullV1=false;
    ck(prepare(calls[0],different,authority,p)==Result::InvalidTrustState,
       "three party negotiated full capability required");
    different=trust;different.deviceEpoch=3;
    ck(!fullyEligible(calls,different,authority),"stale resource epoch");
    different=trust;different.sessionNonce++;
    ck(!fullyEligible(calls,different,authority),"wrong session identity");
    reg.retired=true;ck(!fullyEligible(calls,trust,authority),
                        "retired resource cannot publish");
    reg.retired=false;
    // A resource retired AFTER preflight but BEFORE original reserve/append
    // must not silently acquire a made-up token generation.
    ck(fullyEligible(calls,trust,authority),"preflight initially valid");
    auto probeGrant=g;probeGrant.blockSequence=43;probeGrant.leaseId=9870;
    std::array<uint8_t,4096> failedSpan{};
    probeGrant.mappedBytes=failedSpan.data();
    Writer failed{};
    ck(failed.begin(probeGrant),"pre-publish failure test begin");
    reg.retired=true;
    ck(!appendBatchAuthorized(failed,calls.data(),6,trust,authority,goldenUids.data()) &&
       failed.recordCount()==0,"identity retired after preflight");
    ck(failed.cancel([](const Grant&){return true;}),
       "original credit refund only BEFORE publish");
    reg.retired=false;
    // A forged duplicate of an already issued original UID cannot be
    // inserted into an otherwise valid direct block.
    const std::array<uint32_t,6> duplicated{{500,500,502,503,504,505}};
    auto invalidGrant=g;invalidGrant.blockSequence=45;invalidGrant.leaseId=9992;
    std::array<uint8_t,4096> invalidSpan{};
    invalidGrant.mappedBytes=invalidSpan.data();
    Writer duplicateWriter{};
    ck(duplicateWriter.begin(invalidGrant),"duplicate UID begin");
    ck(!appendBatchAuthorized(duplicateWriter,calls.data(),6,trust,
                              authority,duplicated.data()) &&
       duplicateWriter.recordCount()==1,
       "duplicate source UID must stop before second record and never publish");
    ck(duplicateWriter.cancel([](const Grant&){return true;}),
       "aborted duplicate no original queue publication");
    // Verify the complete M100 v1 maximum single-call FloatRange payload.
    std::array<float,64> sixteenVectors{};
    for(uint32_t i=0;i<64;++i)sixteenVectors[i]=float(i)*0.125f;
    Call bigFloat{};
    bigFloat.kind=CallKind::SetVSFloat;
    bigFloat.startRegister=240;bigFloat.registerCount=16;
    bigFloat.vectors=sixteenVectors.data();
    Prepared oneFloat{};
    ck(prepare(bigFloat,trust,authority,oneFloat)==Result::FastEligible &&
       oneFloat.bytes==MaxFloatPayload,
       "16 register exact upper bound and no oversized packet");
    ck(preflightBatch(nullptr,0,trust,authority)==Result::LegacyBeforePublish,
       "empty fast batch refused before old UID allocation");
    // Source sequence zero must NOT be replaced with artificial priming UID
    // or an added offset. It is allowed ONLY under M's opt-in macro.
    const std::array<uint32_t,6> gapped{{600,602,607,610,625,650}};
    auto gapGrant=g;gapGrant.leaseId=9988;gapGrant.blockSequence=44;
    std::array<uint8_t,4096> gappedSpan{};
    ck(publishOne(calls,trust,authority,gapGrant,gapped,gappedSpan)==304,
       "real original UID gaps preserved in M100 records");
    auto first=g;first.firstSequence=0;first.blockSequence=0;first.leaseId=9871;
    std::array<uint8_t,4096> firstShared{};
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
    const std::array<uint32_t,6> seq0Uids{{0,1,2,3,4,5}};
    ck(publishOne(calls,trust,authority,first,seq0Uids,firstShared)==304,
       "authentic StreamWriter seq0/UID0 without priming");
    reg.epoch=3;reg.session++;
    auto resetScope=trust;resetScope.deviceEpoch=3;
    auto next=first;next.deviceEpoch=3;next.sessionNonce=trust.sessionNonce+1;
    resetScope.sessionNonce=next.sessionNonce;
    next.leaseId=9872;
    std::array<uint8_t,4096> resetShared{};
    ck(publishOne(calls,resetScope,authority,next,seq0Uids,resetShared)==304,
       "reseeded session and epoch with genuine seq0");
#else
    first.mappedBytes=firstShared.data();
    Writer closed{};
    ck(!closed.begin(first),"default M101 refuses seq0 without opt-in");
#endif
    first.blockSequence=UINT64_MAX;first.mappedBytes=firstShared.data();
    Writer wrapped{};
    ck(!wrapped.begin(first),"queue sequence wrap fail closed");
    std::cout<<"M101_S2_TYPED_D3D9_MAPPING_PASS "
                "golden=304 no_second_queue=1 no_resource_guess=1 "
                "original_seq0_optin="
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
             <<"1"
#else
             <<"0"
#endif
             <<" rejected_legacy=11\n";
    return 0;
  } catch(const std::exception& e) {
    std::cerr<<"M101_S2_TYPED_MAPPING_FAIL "<<e.what()<<"\n";
    return 1;
  }
}

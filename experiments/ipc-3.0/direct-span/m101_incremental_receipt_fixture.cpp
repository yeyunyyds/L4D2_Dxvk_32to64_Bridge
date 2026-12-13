// SPDX-License-Identifier: MIT
// Source-only S2 M101 V2 metadata research. Actual old PSCS FIFO/Host game
// are NOT represented here; checks existing M105 V1 borrow rejects V2.
#include "m101_incremental_original_lease_v2.h"
#include "m105_pscs_original_uid_receipt.h" // staging SHA pinned to M-owned V1
#include <array>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
#include <cstring>
using namespace ldb_m100;
using namespace ldb_m101;
using namespace ldb_m101_callsite;
using namespace ldb_m101_incremental;
static void chk(bool v,const char* s){if(!v)throw std::runtime_error(s);}
static std::vector<uint8_t> golden(const char* filename) {
  std::ifstream f(filename);chk(bool(f),"missing original hex");
  std::string all((std::istreambuf_iterator<char>(f)),{});
  std::string h;for(char c:all)if(c!=' '&&c!='\r'&&c!='\n'&&c!='\t')h+=c;
  chk((h.size()&1u)==0,"invalid hex");
  std::vector<uint8_t> v;
  for(size_t i=0;i<h.size();i+=2)
    v.push_back(uint8_t(std::stoul(h.substr(i,2),nullptr,16)));
  return v;
}
struct Registry {
  uint64_t session=0xa1a2a3a4a5a6a7a8ULL,device=887;
  uint32_t epoch=2,generationAdd=0;
  bool registered=true;
  uint32_t resolves=0;
};
static bool resolve(void* context,const TrustedIdentity& id,
                    uint32_t rid,Kind kind,ResourceToken* out) {
  auto* reg=static_cast<Registry*>(context);
  if(reg)++reg->resolves;
  if(!reg || !reg->registered || id.sessionNonce!=reg->session ||
     id.sourceDeviceIdentity!=reg->device || id.deviceEpoch!=reg->epoch ||
     !out)return false;
  if(rid==101 && kind==Kind::VertexBuffer)
    *out=ResourceToken{7,3+reg->generationAdd,id.deviceEpoch,
                      uint16_t(kind),0};
  else if(rid==102 && kind==Kind::IndexBuffer)
    *out=ResourceToken{8,2+reg->generationAdd,id.deviceEpoch,
                      uint16_t(kind),0};
  else if(rid==103 && kind==Kind::Texture2D)
    *out=ResourceToken{9,5+reg->generationAdd,id.deviceEpoch,
                      uint16_t(kind),0};
  else return false;
  return true;
}
struct Six {
  std::array<float,4> vs{{1,2,3,4}},ps{{0.5f,0.25f,0,1}};
  std::array<Call,6> calls{};
  Six() {
    calls[0].kind=CallKind::SetStreamSource;
    calls[0].originalResourceId=101;calls[0].strideBytes=32;
    calls[1].kind=CallKind::SetIndices;calls[1].originalResourceId=102;
    calls[2].kind=CallKind::SetTexture;calls[2].originalResourceId=103;
    calls[3].kind=CallKind::SetVSFloat;
    calls[3].startRegister=3;calls[3].registerCount=1;
    calls[3].vectors=vs.data();
    calls[4].kind=CallKind::SetPSFloat;
    calls[4].startRegister=5;calls[4].registerCount=1;
    calls[4].vectors=ps.data();
    calls[5].kind=CallKind::DrawIndexed;
    calls[5].indexed=DrawIndexed{4,0,0,3,0,1};
  }
};
static Grant grant(const TrustedIdentity& id,uint64_t lease,uint64_t block,
                   uint64_t ordinal) {
  Grant g{};
  g.capacity=4096;g.sessionNonce=id.sessionNonce;
  g.streamId=id.streamId;g.deviceEpoch=id.deviceEpoch;
  g.leaseId=lease;g.blockSequence=block;g.firstSequence=ordinal;
  g.capabilities=SupportedCapabilities;return g;
}
static void checkBorrow(const std::vector<uint8_t>& pool,uint32_t physical,
                        uint32_t capacity,uint32_t maxUids,
                        const TrustedIdentity& id,uint64_t lease,
                        uint64_t seq,uint64_t first,
                        const std::vector<uint8_t>& exact,
                        const std::vector<uint32_t>& uids) {
  Borrowed b{};
  chk(borrow(pool.data(),physical,capacity,maxUids,
             id.sessionNonce,id.streamId,id.deviceEpoch,lease,seq,b),
      "V2 original physical lease receipt");
  chk(b.proof.firstSequence==first && b.proof.uidCount==uids.size(),
      "original ordinal and count");
  chk(b.m100Bytes==exact.size() &&
      !std::memcmp(b.m100Block,exact.data(),exact.size()),
      "M100 final byte-for-byte, ZERO body relocation");
  // V1 source-locked original M105 transport must explicitly reject V2.
  ldb_m105_provenance::Borrowed old{};
  chk(!ldb_m105_provenance::borrow(
        pool.data(),physical,capacity,id.sessionNonce,id.streamId,
        id.deviceEpoch,lease,seq,old),
      "V1 must never mistake V2 metadata for authorized M100");
  BlockHeader h{};std::memcpy(&h,b.m100Block,sizeof(h));
  DecodedBatch d{};
  chk(envelope(b.m100Block,b.m100Bytes,h,h.reservedCapacity,7) &&
      decodeOnce(b.m100Block,b.m100Bytes,h,d)==Delivery::Accepted &&
      d.count==uids.size(),"DXVK one canonical decode");
  for(uint32_t i=0;i<d.count;++i)
    chk(d.records[i].uid==uids[i] &&
        verifyOriginalUid(b,first+i,uids[i]),
        "original UID receipt incl legal gaps");
  chk(!verifyOriginalUid(b,first+uids.size(),UINT32_MAX),
      "out-of-bound ordinal never authorized");
}
// Test-only proxy for the *actual* original StreamWriter publication head and
// original reserved lease fence. Production MUST bind the real PSCS hooks.
struct SourceQueueGate {
  uint64_t published=0,lease=0;
  bool exclusive=false;
};
static SourceQueueGate sourceGate{};
static Mup2Negotiation testNegotiation(const TrustedIdentity& id,
                                      uint32_t cap) {
  // Represents an explicitly HOST-confirmed feature outcome from M, not an
  // actual original PSCS handshake in this source-only test.
  Mup2Negotiation n{};
  n.sessionNonce=id.sessionNonce;n.originalHostDeviceId=0xabc;
  n.streamId=id.streamId;n.deviceEpoch=id.deviceEpoch;
  n.uidCapacity=cap;n.metadataVersion=Version;
  n.originalClientAndHostConfirmed=true;return n;
}
static OriginalQueueGate testGate(uint64_t seq,uint64_t lease) {
  sourceGate={seq,lease,true};
  return OriginalQueueGate{
    &sourceGate,
    [](void* ctx)noexcept ->uint64_t{
      return static_cast<SourceQueueGate*>(ctx)->published;
    },
    [](void* ctx,uint64_t expected)noexcept ->bool{
      const auto* g=static_cast<SourceQueueGate*>(ctx);
      return g->exclusive && g->lease==expected;
    }
  };
}
int main(int argc,char** argv) {
  try {
    chk(argc==2,"usage fixture m100-golden.hex");
    const auto goldenBytes=golden(argv[1]);
    chk(goldenBytes.size()==304,"exact original six-record golden size");
    Registry source{};
    ResourceAuthority authority{&source,&resolve};
    TrustedIdentity id{source.session,source.device,1,source.epoch,true};
    Six c{};
    // M100 V1 capability alone NEVER implies MUP2; missing or mismatched
    // M-side source/Host V2 authentication must reject before original credit.
    {
      std::vector<uint8_t> pool(prefixBytes(6)+MaxBlockBytes);
      Batch b{};auto g=grant(id,0x1122334455667788ULL,42,1000);
      auto wrong=testNegotiation(id,6);
      wrong.originalClientAndHostConfirmed=false;
      chk(!b.begin(pool.data(),uint32_t(pool.size()),g,6,id,true,
                    testGate(42,g.leaseId),wrong),
          "no MUP2 handshake: no reserve or Writer begin");
      wrong=testNegotiation(id,6);wrong.metadataVersion=1;
      chk(!b.begin(pool.data(),uint32_t(pool.size()),g,6,id,true,
                    testGate(42,g.leaseId),wrong),"V1 cannot authorize MUP2");
      wrong=testNegotiation(id,8);
      chk(!b.begin(pool.data(),uint32_t(pool.size()),g,6,id,true,
                    testGate(42,g.leaseId),wrong),
          "different original Host agreed K must reject");
      wrong=testNegotiation(id,6);wrong.sessionNonce++;
      chk(!b.begin(pool.data(),uint32_t(pool.size()),g,6,id,true,
                    testGate(42,g.leaseId),wrong),"wrong negotiated session");
      wrong=testNegotiation(id,6);wrong.originalHostDeviceId=0;
      chk(!b.begin(pool.data(),uint32_t(pool.size()),g,6,id,true,
                    testGate(42,g.leaseId),wrong),"no original Host identity");
    }
    // Case A: 6 records, fixed prefix width 6 -> metadata V2 has EXACT
    // the same physical size as original MUP1 V1, 88B + 304B = 392B.
    {
      constexpr uint32_t Max=6;
      std::vector<uint8_t> pool(prefixBytes(Max)+MaxBlockBytes,0xd3);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),
                  grant(id,0x1122334455667788ULL,42,1000),Max,id,true,testGate(42,0x1122334455667788ULL),
                  testNegotiation(id,Max)),
          "one ORIGINAL PSCS lease, not another packet");
      for(uint32_t i=0;i<6;++i) {
        chk(b.eligible(c.calls[i],authority,id,true)==AppendResult::Appended,
            "D3D9 call is ready before ORIGINAL UID allocation");
        chk(b.append(c.calls[i],500+i,authority,id,true)==AppendResult::Appended,
            "each public D3D9 call appended immediately to final physical span");
      }
      chk(b.eligible(c.calls[0],authority,id,true)==
          AppendResult::FlushBeforeNextUid,
          "at bounded record count must flush FIRST");
      unsigned submits=0;
      chk(b.finalize([&](uint32_t committed,const Envelope& e){
        ++submits;return committed==392u && e.uidCount==6;},true),
        "one physical original queue publish");
      chk(submits==1 && b.phase()==Phase::Published &&
          b.counters().committedPhysical==392 &&
          b.counters().committedM100==304 &&
          b.counters().extraM100BodyCopies==0,
          "single publication / ZERO postseal body relocation");
      checkBorrow(pool,392,uint32_t(pool.size()),Max,id,
                  0x1122334455667788ULL,42,1000,goldenBytes,
                  std::vector<uint32_t>{500,501,502,503,504,505});
      chk(!b.cancel([]{return true;},true),"published cannot refund");
    }
    // Case B: capacity 64 records not known at the FIRST D3D9 call.
    // The v1 dynamic prefix would move the M100 base by 232B after
    // discovering count=6. V2 fixed 320B avoids relocating all 304B.
    {
      constexpr uint32_t Max=64;
      std::vector<uint8_t> pool(prefixBytes(Max)+MaxBlockBytes,0x5a);
      Batch b{};
      const uint32_t offset=prefixBytes(Max);
      chk(offset==320 && offset-prefixBytes(6)==232,
          "V1 variable-prefix shift is 232B on six-record block");
      chk(b.begin(pool.data(),uint32_t(pool.size()),
                  grant(id,0x1122334455667788ULL,42,1000),Max,id,true,testGate(42,0x1122334455667788ULL),
                  testNegotiation(id,Max)),
          "large incremental reserve");
      for(uint32_t i=0;i<6;++i)
        chk(b.append(c.calls[i],500+i,authority,id,true)==AppendResult::Appended,
            "incremental from separate calls, no source input stored");
      chk(b.finalize([&](uint32_t n,const Envelope& e){
        return n==624 && e.payloadOffset==320;},true),
        "one publication without moving 304B packet");
      chk(b.counters().metadataPadding==232 &&
          b.counters().extraM100BodyCopies==0 &&
          b.counters().hashInputBytes==224 &&
          b.counters().sourceValueCopies==128,
          "report full tradeoff: 232B metadata padding vs zero body copy");
      checkBorrow(pool,624,uint32_t(pool.size()),Max,id,
                  0x1122334455667788ULL,42,1000,goldenBytes,
                  std::vector<uint32_t>{500,501,502,503,504,505});
      Borrowed corrupt{};
      pool[sizeof(Envelope)+6*4]=1; // nonzero unused receipt padding
      chk(!borrow(pool.data(),624,uint32_t(pool.size()),Max,
                 id.sessionNonce,id.streamId,id.deviceEpoch,
                 0x1122334455667788ULL,42,corrupt),
          "unused receipt padding must stay zero");
      pool[sizeof(Envelope)+6*4]=0;
      chk(!borrow(pool.data(),624,uint32_t(pool.size()),Max,
                 id.sessionNonce,id.streamId,id.deviceEpoch,
                 0x1122334455667789ULL,42,corrupt),
          "forged old pool lease rejects");
      chk(!borrow(pool.data(),624,uint32_t(pool.size()),6,
                 id.sessionNonce,id.streamId,id.deviceEpoch,
                 0x1122334455667788ULL,42,corrupt),
          "wrong negotiated fixed prefix cap rejects");
      pool[offset+80+4]^=1; // mutate actual M100 payload, not metadata
      Borrowed malformed{};
      chk(borrow(pool.data(),624,uint32_t(pool.size()),Max,
                 id.sessionNonce,id.streamId,id.deviceEpoch,
                 0x1122334455667788ULL,42,malformed),
          "Host envelope intentionally does NOT scan opcode/FNV body");
      BlockHeader h{};std::memcpy(&h,malformed.m100Block,sizeof(h));
      DecodedBatch decoded{};
      chk(decodeOnce(malformed.m100Block,malformed.m100Bytes,h,decoded)==
          Delivery::PreflightRejectedNoEffects,
          "DXVK authoritative FNV stops corrupt payload before any side effect");
    }
    // MUP1 original V1 stays separately valid. The new V2 parser MUST
    // reject it, and the original MUP1 parser MUST reject MUP2.
    {
      const uint32_t dynamic=ldb_m105_provenance::prefixBytes(6);
      chk(dynamic==88,"MUP1 original source header size unchanged");
      std::vector<uint8_t> old(dynamic+4096);
      ldb_m105_provenance::Envelope oldProof{};
      oldProof.sessionNonce=id.sessionNonce;oldProof.streamId=id.streamId;
      oldProof.deviceEpoch=id.deviceEpoch;
      oldProof.leaseId=0x1122334455667788ULL;
      oldProof.blockSequence=42;oldProof.firstSequence=1000;
      oldProof.uidCount=6;oldProof.blockBytes=304;
      const std::array<uint32_t,6> originalUids{{500,501,502,503,504,505}};
      chk(ldb_m105_provenance::writePrefix(
             old.data(),uint32_t(old.size()),oldProof,originalUids.data()),
          "canonical unchanged MUP1 writer metadata");
      std::memcpy(old.data()+dynamic,goldenBytes.data(),304);
      ldb_m105_provenance::Borrowed before{};
      chk(ldb_m105_provenance::borrow(
             old.data(),dynamic+304,uint32_t(old.size()),
             id.sessionNonce,id.streamId,id.deviceEpoch,
             oldProof.leaseId,42,before),
          "MUP1 V1 remains separately accepted");
      Borrowed refused{};
      chk(!borrow(old.data(),dynamic+304,uint32_t(old.size()),6,
                  id.sessionNonce,id.streamId,id.deviceEpoch,
                  oldProof.leaseId,42,refused),
          "MUP2 never accidentally accepts valid MUP1");
    }
    // Large true incremental batch: 8 separate logical Draws, 48 records,
    // source UID gaps and a single original lease. This is NOT 8 pre-staged
    // API call arrays in a replacement packet: append is immediate per call.
    {
      constexpr uint32_t Max=64,Draws=8,Entries=Draws*6;
      std::vector<uint8_t> pool(prefixBytes(Max)+MaxBlockBytes);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),
                  grant(id,7000,78,5000),Max,id,true,testGate(78,7000),
                  testNegotiation(id,Max)),"48-record credit");
      for(uint32_t d=0;d<Draws;++d)
        for(uint32_t i=0;i<6;++i) {
          const uint32_t entry=d*6+i;
          const uint32_t sourceUid=900+2*entry; // genuine UID holes
          chk(b.append(c.calls[i],sourceUid,authority,id,true)==
              AppendResult::Appended,"8 Draws progressive source calls");
        }
      chk(b.count()==Entries,"eight Draws records");
      chk(b.finalize([](uint32_t physical,const Envelope& e) {
           return physical==2192 && e.uidCount==48 && e.blockBytes==1872;
         },true),"exact 48 record original PSCS single publish");
      Borrowed view{};
      chk(borrow(pool.data(),2192,uint32_t(pool.size()),Max,
                 id.sessionNonce,id.streamId,id.deviceEpoch,7000,78,view),
          "48-record V2 original loan and fixed UID prefix");
      BlockHeader header{};
      std::memcpy(&header,view.m100Block,sizeof(header));
      DecodedBatch decoded{};
      chk(decodeOnce(view.m100Block,view.m100Bytes,header,decoded)==
          Delivery::Accepted && decoded.count==Entries,
          "48-record single authoritative decode");
      for(uint32_t i=0;i<Entries;++i) {
        const uint32_t uid=900+2*i;
        chk(decoded.records[i].uid==uid &&
            verifyOriginalUid(view,5000+i,uid),
            "48 source UID gaps preserved without ordinal alias");
      }
      chk(b.counters().metadataPadding==64 &&
          b.counters().extraM100BodyCopies==0 &&
          b.counters().sourceValueCopies==1024 &&
          b.counters().hashInputBytes==1792,
          "8-Draw cost: fixed metadata +64B, zero full packet copy");
    }
    // Case C: unsupported D3D9 call must flush already appended originals,
    // then caller puts the unsupported call into the SAME original FIFO.
    // The tests only audit sequencing, not a replacement PSCS queue.
    {
      std::vector<uint8_t> pool(prefixBytes(16)+MaxBlockBytes);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,200,10,80),16,id,true,testGate(10,200),
                  testNegotiation(id,16)),
          "barrier lease");
      chk(b.append(c.calls[0],100,authority,id,true)==AppendResult::Appended,
          "original source VB");
      Call renderState{};
      renderState.kind=CallKind::UnsupportedSyncOrState;
      chk(b.eligible(renderState,authority,id,true)==
          AppendResult::LegacyBeforeUid &&
          b.count()==1,"LEGACY barrier detected with no new UID consumed");
      std::vector<int> events;
      chk(b.finalize([&](uint32_t, const Envelope&){
         events.push_back(1);return true;},true),"flush queued block");
      events.push_back(2); // existing old PSCS legal control/legacy submit
      chk(events==std::vector<int>({1,2}),
          "original FIFO order: block then ordinary control/reply");
      Borrowed view{};
      chk(borrow(pool.data(),uint32_t(b.counters().committedPhysical),
                 uint32_t(pool.size()),16,id.sessionNonce,id.streamId,
                 id.deviceEpoch,200,10,view),"barrier batch independently valid");
      BlockHeader header{};std::memcpy(&header,view.m100Block,sizeof(header));
      DecodedBatch decoded{};
      chk(decodeOnce(view.m100Block,view.m100Bytes,header,decoded)==
          Delivery::Accepted && decoded.count==1 &&
          verifyOriginalUid(view,80,100),"partial batch can publish first");
    }
    // Case D: actual source UID gaps (not ordinal), rejection and poison.
    {
      std::vector<uint8_t> pool(prefixBytes(16)+MaxBlockBytes);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,300,11,90),16,id,true,testGate(11,300),
                  testNegotiation(id,16)),
          "original gap lease");
      chk(b.append(c.calls[0],600,authority,id,true)==AppendResult::Appended &&
          b.append(c.calls[1],608,authority,id,true)==AppendResult::Appended,
          "original 600,608 nonconsecutive UIDs preserved");
      chk(b.append(c.calls[2],608,authority,id,true)==AppendResult::Fatal &&
          b.phase()==Phase::Poisoned &&
          !b.finalize([](uint32_t,const Envelope&){return true;},true) &&
          !b.cancel([]{return true;},true),
          "duplicate UID fail closed without scalar replay or refund");
    }
    // Source-locked one-lookup optimized API: input pointers may be gone
    // as soon as each public D3D9 method returns.  No UID is requested on
    // rejected routing; there is NO duplicate resource-table lookup.
    {
      std::vector<uint8_t> pool(prefixBytes(6)+MaxBlockBytes);
      Batch b{};
      const uint32_t priorResolves=source.resolves;
      chk(b.begin(pool.data(),uint32_t(pool.size()),
         grant(id,0x1122334455667788ULL,42,1000),6,id,true,testGate(42,0x1122334455667788ULL),
                  testNegotiation(id,6)),
         "single-pass original queue lease");
      uint32_t nextUid=500,uidMintCount=0;
      auto issue=[&](uint32_t& out)->bool{
        out=nextUid++;++uidMintCount;return true;
      };
      Call unsupported{};
      unsupported.kind=CallKind::SetTexture;
      unsupported.originalResourceId=0; // old null-texture unbind
      uint32_t assigned=UINT32_MAX;
      chk(b.appendSourceCall(unsupported,authority,id,true,issue,assigned)==
          AppendResult::LegacyBeforeUid &&
          assigned==UINT32_MAX && uidMintCount==0 && b.count()==0,
          "no original UID before invalid/legacy path");
      for(uint32_t i=0;i<6;++i) {
        chk(b.appendSourceCall(c.calls[i],authority,id,true,issue,
                               assigned)==AppendResult::Appended &&
            assigned==500+i,"source UID callback exactly once per API");
        if(i==3)c.vs[0]=91.0f; // mutate original caller memory AFTER copy
        if(i==4)c.ps[0]=92.0f;
      }
      chk(source.resolves-priorResolves==3u &&
          uidMintCount==6 && b.counters().originalUidCallbacks==6,
          "single-pass resource lookup: exactly VB/IB/Tex 3, UID6");
      chk(b.finalize([](uint32_t committed,const Envelope& e){
         return committed==392 && e.uidCount==6;},true),
         "original source-owned single publication");
      checkBorrow(pool,392,uint32_t(pool.size()),6,id,
                  0x1122334455667788ULL,42,1000,goldenBytes,
                  std::vector<uint32_t>{500,501,502,503,504,505});
      c.vs[0]=1;c.ps[0]=0.5f;
    }
    // Case E0: exact original pool credit projection must reject a
    // *legitimate* next D3D9 call BEFORE the old source UID is issued.
    // With a 124B M100 grant, VB fits (80+16+28), IB cannot fit.
    {
      constexpr uint32_t K=8;
      auto tiny=grant(id,501,13,100);
      tiny.capacity=sizeof(BlockHeader)+sizeof(RecordHeader)+sizeof(BindVB);
      std::vector<uint8_t> pool(prefixBytes(K)+tiny.capacity);
      Batch b{};
      chk(tiny.capacity==124 && b.begin(pool.data(),uint32_t(pool.size()),
            tiny,K,id,true,testGate(13,501),
                  testNegotiation(id,K)),"real bounded 124B grant");
      chk(b.append(c.calls[0],990,authority,id,true)==AppendResult::Appended,
          "first VB exactly exhausts original M100 bytes");
      chk(b.eligible(c.calls[1],authority,id,true)==
          AppendResult::FlushBeforeNextUid,
          "pre-UID capacity prevents post-assignment partial rejection");
      chk(b.count()==1 && b.phase()==Phase::Building,
          "original last UID still belongs to committed source call");
      chk(b.finalize([](uint32_t n,const Envelope& e){
            return n==prefixBytes(8u)+124u && e.uidCount==1;},true),
          "early seal at original capacity boundary");
      Borrowed view{};
      chk(borrow(pool.data(),uint32_t(b.counters().committedPhysical),
          uint32_t(pool.size()),K,id.sessionNonce,id.streamId,
          id.deviceEpoch,501,13,view),"source smaller original lease valid");
      BlockHeader h{};std::memcpy(&h,view.m100Block,sizeof(h));
      DecodedBatch d{};
      chk(decodeOnce(view.m100Block,view.m100Bytes,h,d)==Delivery::Accepted &&
          d.count==1 && d.records[0].uid==990,
          "exact credit projection yields original first UID untouched");
    }
    // Case E1: even with 64 record slots, MaxPayload 8192 is the true
    // 16-float4 source-body limiter, not recordCount. 29*276=8004 fit;
    // the 30th (8280) must flush *before* source UID issuance.
    {
      constexpr uint32_t K=64;
      std::array<float,64> vectors{};
      for(uint32_t i=0;i<64;++i)vectors[i]=float(i)*0.125f;
      Call large{};
      large.kind=CallKind::SetVSFloat;
      large.startRegister=12;large.registerCount=16;
      large.vectors=vectors.data();
      std::vector<uint8_t> pool(prefixBytes(K)+MaxBlockBytes);
      auto fullGrant=grant(id,502,14,300);
      fullGrant.capacity=MaxBlockBytes;
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),
                  fullGrant,K,id,true,testGate(14,502),
                  testNegotiation(id,K)),"full original grant");
      for(uint32_t i=0;i<29;++i)
        chk(b.append(large,1000+i,authority,id,true)==
            AppendResult::Appended,"29 max-size shader calls append");
      chk(b.eligible(large,authority,id,true)==AppendResult::FlushBeforeNextUid &&
          b.count()==29 && b.phase()==Phase::Building,
          "29 VS float upper limit, 30th UID must remain unassigned");
      chk(b.finalize([](uint32_t,const Envelope&){return true;},true),
          "large shader batch early seal");
      Borrowed view{};
      chk(borrow(pool.data(),uint32_t(b.counters().committedPhysical),
          uint32_t(pool.size()),K,id.sessionNonce,id.streamId,
          id.deviceEpoch,502,14,view),"large original loan accepted");
      BlockHeader h{};std::memcpy(&h,view.m100Block,sizeof(h));
      DecodedBatch d{};
      chk(decodeOnce(view.m100Block,view.m100Bytes,h,d)==Delivery::Accepted &&
          d.count==29,"bounded full shader 29-record DXVK decode");
    }
    // A separately published original Native/control record CANNOT overtake
    // an open MUP2 block. If old writer frontier changes without first
    // flushing, MUP2 must hard-stop instead of silently reordering UIDs.
    {
      std::vector<uint8_t> pool(prefixBytes(8)+4096);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),
           grant(id,600,19,100),8,id,true,testGate(19,600),
                  testNegotiation(id,8)),
          "original FIFO reservation with exclusive lease evidence");
      chk(b.append(c.calls[0],1000,authority,id,true)==
          AppendResult::Appended,"owner records first old UID");
      sourceGate.published=20; // M-only original Native published out of order
      chk(b.eligible(c.calls[1],authority,id,true)==AppendResult::Fatal &&
          !b.finalize([](uint32_t,const Envelope&){return true;},true) &&
          b.phase()==Phase::Poisoned,
          "foreign original FIFO advancement must fail closed, never reorder");
      sourceGate.published=19;sourceGate.exclusive=false;
      chk(!b.cancel([]{return true;},true),
          "poisoned original queue cannot silently refund/replay");
    }
    // Even if FIFO head is unchanged, a foreign original submission may
    // steal the exclusive gate before publication (pending native block).
    {
      std::vector<uint8_t> pool(prefixBytes(8)+4096);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),
           grant(id,601,20,101),8,id,true,testGate(20,601),
                  testNegotiation(id,8)),
          "original writer gate reserved");
      chk(b.append(c.calls[0],1001,authority,id,true)==
          AppendResult::Appended,"exclusive original source append");
      sourceGate.exclusive=false;
      chk(b.eligible(c.calls[1],authority,id,true)==AppendResult::Fatal &&
          !b.finalize([](uint32_t,const Envelope&){return true;},true) &&
          b.phase()==Phase::Poisoned,
          "lost original pending gate must reject even unchanged frontier");
    }
    // A real old source UID issue callback can fail or throw AFTER
    // assigning the UID. No game-side fallback is possible then.
    {
      std::vector<uint8_t> pool(prefixBytes(8)+4096);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,602,21,102),
           8,id,true,testGate(21,602),
                  testNegotiation(id,8)),"source callback failure lease");
      uint32_t out=0;
      const auto failing=[](uint32_t& uid)->bool{
        uid=1100;throw std::runtime_error("uncertain original UID issuance");
      };
      chk(b.appendSourceCall(c.calls[0],authority,id,true,
              failing,out)==AppendResult::Fatal &&
          out==UINT32_MAX && b.phase()==Phase::Poisoned &&
          !b.finalize([](uint32_t,const Envelope&){return true;},true),
          "original source UID issuance exception: poison, never scalar-replay");
    }
    // Host-backed source resource receipt callback failure must occur
    // before ANY original UID is minted, and still poisons the session.
    {
      std::vector<uint8_t> pool(prefixBytes(8)+4096);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,603,22,103),
           8,id,true,testGate(22,603),
                  testNegotiation(id,8)),"source lookup exception lease");
      ResourceAuthority throwing{
        nullptr,
        [](void*,const TrustedIdentity&,uint32_t,Kind,
           ResourceToken*)->bool{
          throw std::runtime_error("source receipt unavailable");
        }
      };
      uint32_t out=0,n=0;
      chk(b.appendSourceCall(c.calls[0],throwing,id,true,
             [&](uint32_t& issued)->bool{
               issued=1110;++n;return true;},out)==AppendResult::Fatal &&
          b.phase()==Phase::Poisoned && n==0 && out==UINT32_MAX,
          "no UID on throw before metadata validation");
    }
    // Case E: before first publication lease cancellation; no hidden queue.
    {
      std::vector<uint8_t> pool(prefixBytes(8)+MaxBlockBytes);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,400,12,91),8,id,true,testGate(12,400),
                  testNegotiation(id,8)),
          "cancel reserved original pool");
      chk(!b.cancel([]{return false;},true) && b.phase()==Phase::Building,
          "original allocator must ACK cancellation");
      chk(b.cancel([]{return true;},true) && b.phase()==Phase::Cancelled,
          "only original allocator returns original credit");
    }
#if defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK) && LDB_M105_EXPERIMENTAL_QUEUE_HOOK
    // First authentic StreamWriter block index=0, first UID=0. No primer.
    {
      std::vector<uint8_t> pool(prefixBytes(6)+MaxBlockBytes);
      Batch b{};
      chk(b.begin(pool.data(),uint32_t(pool.size()),grant(id,700,0,0),6,id,true,testGate(0,700),
                  testNegotiation(id,6)),
          "actual source original seq0 allowed only opt-in");
      for(uint32_t i=0;i<6;++i)
        chk(b.append(c.calls[i],i,authority,id,true)==AppendResult::Appended,
            "real first UID0");
      chk(b.finalize([](uint32_t,const Envelope&){return true;},true),
          "first sequence without fake native primer");
    }
#endif
    std::cout<<"M101_INCREMENTAL_MUP2_EXPERIMENT_PASS "
                "source_uid=original same_original_lease=1 "
                "no_second_packet=1 body_relocation=0 v1_reject_v2=1 "
                "game_runtime=0\n";
    return 0;
  }catch(const std::exception& e) {
    std::cerr<<"M101_INCREMENTAL_MUP2_FAIL "<<e.what()<<"\n";
    return 1;
  }
}

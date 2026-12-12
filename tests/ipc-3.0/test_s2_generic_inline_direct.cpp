// SPDX-License-Identifier: MIT
// S2 GI1 byte-for-byte proof of source-side non-Native Generic inline
// construction against the exact same original body encoder. CPU fixture
// ONLY. No real Client/Host/IPC behavior is changed or benchmarked.
#include "s2_generic_inline_direct.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace ldb_s2_gi1;
static void require(bool ok,const char* what) {
  if(!ok)throw std::runtime_error(what);
}
static uint32_t random(uint32_t& s) {
  s^=s<<13;s^=s>>17;s^=s<<5;return s;
}
struct Frame {
  std::vector<uint8_t> bytes;
  std::vector<uint32_t> blockLengths;
  std::vector<uint32_t> blockRecords;
  uint64_t physicalBytes=0;
  bool fail=false;
  bool sink(const uint8_t* p,uint32_t n,uint32_t rec) {
    if(fail)return false;
    require(n<=BlockBytes&&rec&&rec<=MaxRecords,"S2 GI1 sink bound");
    blockLengths.push_back(n);blockRecords.push_back(rec);
    bytes.insert(bytes.end(),p,p+n);
    physicalBytes+=n;
    return true;
  }
};
struct Item {
  Command meta{};
  uint32_t salt=0;
};
static uint32_t build(uint8_t* dst,uint32_t size,const Item& item) {
  // This is ONE common, deterministic complete body encoder. It may stand
  // for any already-validated legacy Generic codec. No guessing how the
  // real Bridge places native UID or shader constants in unowned storage.
  if(size!=item.meta.bodyBytes||size<4)return 0;
  const uint32_t uid=item.meta.semanticUid;
  std::memcpy(dst,&uid,sizeof(uid)); // fixture's opaque legacy body UID
  uint32_t a=item.salt^uint32_t(item.meta.kind);
  for(uint32_t off=4;off<size;off+=4) {
    a=1664525u*a+1013904223u;
    std::memcpy(dst+off,&a,4);
  }
  return size;
}
static bool isSelected(Kind kind){
  return kind==Kind::ShaderF||kind==Kind::ShaderI||
         kind==Kind::ShaderB||kind==Kind::Texture;
}
static void process(Writer& writer,Frame& frame,const Item& item,
                    bool selected) {
  std::array<uint8_t,MaxInlineBody> stage{};
  const auto sink=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return frame.sink(p,n,r);
  };
  auto mode=writer.preflight(item.meta);
  if(selected && isSelected(item.meta.kind)){
    require(mode==Result::Committed,"S2 GI1 selected command rejected preflight");
    const auto r=writer.direct(item.meta,[&](uint8_t* dst,uint32_t cap){
      return build(dst,cap,item);
    },sink);
    require(r==Result::Committed,"S2 GI1 selected complete direct serialize failed");
  }else{
    if(selected)
      require(mode==Result::NeedsOriginalPath,
              "S2 GI1 unknown command must not go direct");
    require(build(stage.data(),item.meta.bodyBytes,item)==item.meta.bodyBytes,
            "S2 GI1 staging codec failure");
    const auto r=writer.ordinary(item.meta,stage.data(),sink);
    require(r==Result::Committed,"S2 GI1 original generic path rejected");
  }
}
static void compareStream(const Frame& baseline,const Frame& direct,
                          const std::vector<Item>& items,
                          const Counters& old,const Counters& next) {
  require(baseline.bytes==direct.bytes&&
          baseline.blockLengths==direct.blockLengths&&
          baseline.blockRecords==direct.blockRecords,
          "S2 GI1 exact physical PSCS block contents/framing differ");
  require(baseline.physicalBytes==direct.physicalBytes &&
          baseline.physicalBytes==old.wireBytes &&
          baseline.physicalBytes==next.wireBytes &&
          old.wireBytes==next.wireBytes,
          "S2 GI1 physical source wire size difference");
  require(old.committed==items.size()&&next.committed==items.size()&&
          old.publishedRecords==items.size()&&
          next.publishedRecords==items.size(),
          "S2 GI1 lost/extra generic commands");
  uint64_t savedBytes=0;
  uint64_t idCount=0;
  size_t pos=0;
  for(const auto& item:items) {
    if(isSelected(item.meta.kind))savedBytes+=item.meta.bodyBytes;
    require(pos+sizeof(Header)+item.meta.bodyBytes<=direct.bytes.size(),
            "S2 GI1 physical command bounds");
    Header h{};
    std::memcpy(&h,direct.bytes.data()+pos,sizeof(h));
    require(h.opcode==item.meta.opcode&&h.lane==GenericLane&&
            h.legacyFlags==item.meta.legacyFlags&&
            h.object==item.meta.object&&
            h.bytes==item.meta.bodyBytes,
            "S2 GI1 changed opcode, flags, resource identity or body length");
    pos+=sizeof(h);
    uint32_t uid=0;
    std::memcpy(&uid,direct.bytes.data()+pos,sizeof(uid));
    require(uid==item.meta.semanticUid,
            "S2 GI1 changed fixture's original legacy UID/reply key");
    pos+=h.bytes;++idCount;
  }
  require(pos==direct.bytes.size()&&idCount==items.size(),
          "S2 GI1 physical block tail/record sequence not exact");
  require(old.additionalStagingCopyBytes==
          next.additionalStagingCopyBytes+savedBytes&&
          next.direct>0,
          "S2 GI1 staging copies not actually eliminated");
  require(old.direct==0 && old.ordinary==items.size() &&
          next.direct+next.ordinary==items.size(),
          "S2 GI1 original and direct paths mixed incorrectly");
  require(old.publishedRecords==next.publishedRecords&&
          old.blocks==next.blocks&&old.forced==next.forced&&
          old.sourceBodyBytes==next.sourceBodyBytes,
          "S2 GI1 transport ordering/flush/bytes changed");
  std::cout<<"S2_GI1_REAL_BYTES_EXACT_PARITY_PASS records="<<items.size()
           <<" blocks="<<old.blocks<<" physical_bytes="<<old.wireBytes
           <<" staging_copy_removed="<<savedBytes<<"\n";
}
static void fixedAndRandom() {
  constexpr uint32_t N=64000;
  uint32_t seed=0x719a2f1bu;
  std::vector<Item> items;items.reserve(N);
  for(uint32_t i=0;i<N;++i){
    const uint32_t r=random(seed);
    const Kind kind=static_cast<Kind>(r%7);
    const uint32_t bodyBytes=4+((r>>8)%64)*4;
    const Command c{
      static_cast<uint16_t>(1+(r>>16)%32000),
      (r>>2)&3u,(r>>7)%1599u,bodyBytes,kind,
      // Forcing on unknown/state/Reset/Readback and some selected ops
      (kind==Kind::Reset||kind==Kind::Readback||i%29==0),i+0xfffffc00u
    };
    items.push_back({c,r});
  }
  Writer old,newPath;Frame baseline,optimized;
  for(const auto& item:items){
    process(old,baseline,item,false);
    process(newPath,optimized,item,true);
  }
  const auto flush1=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return baseline.sink(p,n,r);
  };
  const auto flush2=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return optimized.sink(p,n,r);
  };
  require(old.flush(flush1)&&newPath.flush(flush2),
          "S2 GI1 final flush must preserve unfinished tail");
  compareStream(baseline,optimized,items,old.counters(),newPath.counters());
  std::cout<<"S2_GI1_64000_RANDOM_UID_WRAP_RESET_QUERY_UNKNOWN_PARITY_PASS\n";
}
static void noMutationBeforePreflight() {
  Writer w;Frame f;const auto sink=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return f.sink(p,n,r);
  };
  const auto valid=Command{14,1,99,32,Kind::ShaderF,false,123};
  const auto initial=w.counters();
  for(auto bad:std::array<Command,7>{
    Command{0,0,99,32,Kind::ShaderF,false,1},
    Command{14,0,99,260,Kind::ShaderF,false,1},
    Command{14,0,99,17,Kind::ShaderF,false,1},
    Command{14,0,99,0,Kind::ShaderF,false,1},
    Command{14,0,99,32,Kind::Other,false,1},
    Command{14,0,99,32,Kind::Reset,false,1},
    Command{14,0,99,32,Kind::Readback,false,1}
  }){
    require(w.preflight(bad)==Result::NeedsOriginalPath,
            "S2 GI1 malformed/unknown must stay on legacy path");
    const auto before=w.counters();
    const auto answer=w.direct(bad,[](uint8_t*,uint32_t){
      throw std::runtime_error("S2 GI1 should never call untrusted encoder");
      return uint32_t(0);
    },sink);
    require(answer==Result::NeedsOriginalPath &&
            w.counters().committed==before.committed &&
            w.pendingRecords()==0&&!w.faulted()&&f.bytes.empty(),
            "S2 GI1 refusal must be entirely side-effect-free");
  }
  require(w.counters().unsupported==7 && initial.committed==0,
          "S2 GI1 invalid preflight accounting");
  auto ok=Item{valid,0xdeadbeefu};
  process(w,f,ok,true);
  require(w.pendingRecords()==1 && f.bytes.empty(),
          "S2 GI1 tentative record published prematurely");
  require(w.flush(sink)&&f.bytes.size()==sizeof(Header)+valid.bodyBytes,
          "S2 GI1 valid record cannot be committed after refusals");
  std::cout<<"S2_GI1_MALFORMED_NEGOTIATION_NO_SIDE_EFFECT_PASS\n";
}
static void failClosedAfterMutation() {
  Frame frame;Writer w;
  const auto sink=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return frame.sink(p,n,r);
  };
  const Command c{30,0,1,64,Kind::ShaderF,false,27};
  require(w.direct(c,[](uint8_t* dst,uint32_t capacity){
    if(capacity)dst[0]=0x55;
    return capacity-4;
  },sink)==Result::FaultNoReplay,
  "S2 GI1 malformed/partial encoder may not commit a packet");
  require(w.faulted()&&w.pendingRecords()==0&&
          w.counters().committed==0&&frame.bytes.empty(),
          "S2 GI1 incomplete body must never be published");
  const uint8_t x[64]{};
  require(w.ordinary(c,x,sink)==Result::FaultNoReplay,
          "S2 GI1 post-failure scalar replay must be impossible");
  Writer failSink;Frame rejected;rejected.fail=true;
  const Command forced{30,0,1,64,Kind::ShaderB,true,27};
  require(failSink.direct(forced,[&](uint8_t* dst,uint32_t n){
    std::memset(dst,0,n);return n;
  },[&](const uint8_t* p,uint32_t n,uint32_t r){
    return rejected.sink(p,n,r);
  })==Result::FaultNoReplay&&failSink.faulted(),
  "S2 GI1 failed publish cannot fall back and replay");
  require(failSink.ordinary(forced,x,sink)==Result::FaultNoReplay,
          "S2 GI1 failed sink allowed a second original submission");
  // A valid earlier command may already be published when a later direct
  // codec fails. Never publish/replay the faulty UID or duplicate the first.
  Writer prior;Frame visible;
  const auto receipt=[&](const uint8_t* p,uint32_t n,uint32_t r){
    return visible.sink(p,n,r);
  };
  const Command first{34,1,7,32,Kind::ShaderI,true,31};
  require(prior.direct(first,[&](uint8_t* dst,uint32_t n){
    std::memset(dst,0x22,n);return n;
  },receipt)==Result::Committed &&
          visible.blockRecords.size()==1&&visible.blockRecords[0]==1,
          "S2 GI1 earlier successful record was not published");
  const auto alreadyVisible=visible.bytes;
  const Command later{35,1,7,32,Kind::ShaderI,true,32};
  require(prior.direct(later,[&](uint8_t* dst,uint32_t n){
    dst[0]=0x44;return n-4;
  },receipt)==Result::FaultNoReplay &&
          prior.faulted() &&
          visible.bytes==alreadyVisible &&
          prior.counters().publishedRecords==1,
          "S2 GI1 later failing direct codec corrupted prior committed block");
  require(prior.ordinary(later,x,receipt)==Result::FaultNoReplay,
          "S2 GI1 prior success must not allow replay of faulty later UID");
  std::cout<<"S2_GI1_PRIOR_COMMIT_THEN_PARTIAL_FAULT_NO_DUPLICATE_PASS\\n";
  std::cout<<"S2_GI1_PARTIAL_ENCODER_AND_FAILED_CREDIT_NO_REPLAY_PASS\n";
}
int main() {
  try {
    fixedAndRandom();
    noMutationBeforePreflight();
    failClosedAfterMutation();
    std::cout<<"S2_GI1_CLIENT_GENERIC_INLINE_BOUNDARY_PROOF_PASS\n";
  }catch(const std::exception& e){
    std::cerr<<"S2_GI1_FAILURE "<<e.what()<<"\n";return 1;
  }
}

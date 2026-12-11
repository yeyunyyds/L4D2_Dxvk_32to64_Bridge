// SPDX-License-Identifier: MIT
// S2 plan 2.0 CPU-only diagnostic model; NO live Client command removal.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>
#include "s2_client_publication_audit.h"
using namespace ldb_s2;
static void require(bool v,const char* why) {
  if(!v)throw std::runtime_error(why);
}
static Record mk(Op op,uint32_t uid,uint32_t dev=1,uint32_t first=0,
                 uint32_t count=0,uint32_t bytes=0,uint32_t wire=24,
                 uint32_t resource=0,uint32_t epoch=0) {
  return {op,uid,dev,first,count,bytes,wire,resource,epoch,true};
}
static void deterministic() {
  PublicationAudit a;
  for(unsigned i=0;i<20;++i)a.originalApi();
  for(unsigned i=0;i<3;++i)a.existingSkip();
  a.published(mk(Op::VSFloat,100,1,0,2,32,48));
  a.published(mk(Op::VSFloat,101,1,1,1,16,32));
  a.published(mk(Op::VSFloat,102,1,0,1,16,32));
  // First 2-register setter is structurally *fully* overwritten, but
  // cannot be suppressed without local-read/StateBlock/HRESULT proof.
  auto n=a.snapshot();
  require(n.strictShader.fullCallOverwrites==1 &&
          n.optimisticShader.fullCallOverwrites==1,
          "S2 shader complete interval supersession not observed");
  a.published(mk(Op::Draw,103));
  a.published(mk(Op::Texture,104,1,0,1,0,20,11,2));
  a.published(mk(Op::Texture,105,1,0,1,0,20,12,2));
  a.published(mk(Op::Texture,106,1,0,1,0,20,12,2));
  n=a.snapshot();
  require(n.candidateTextureSuperseded==2&&
          n.identicalTextureRebinds==1,
          "S2 texture same-slot resource-identity observation");
  a.localBarrier(Fence::StateBlock);
  a.published(mk(Op::Texture,107,1,0,1,0,20,12,3));
  require(a.snapshot().candidateTextureSuperseded==2,
          "S2 barrier must fence texture candidate window");
  a.published(mk(Op::Texture,108,1,0,1,0,20,11,3));
  a.published(mk(Op::Unknown,109));
  a.published(mk(Op::Texture,111,1,0,1,0,20,11,4)); // UID 110 unseen
  n=a.snapshot();
  require(n.uidGaps==1&&n.candidateTextureSuperseded==3,
          "S2 gap/unknown must not claim a removable texture write");
  a.published(mk(Op::Texture,112,1,0,1,0,20,11,4));
  a.published(mk(Op::Reset,113));
  a.published(mk(Op::Texture,114,1,0,1,0,20,11,5));
  a.attemptFailed();
  a.physicalPublish(128);
  a.physicalPublish(256);
  a.forced(ForceReason::Draw);
  a.forced(ForceReason::SynchronousQuery);
  a.cost(Cost::ClientSubmitCPU,840);
  a.cost(Cost::ClientSubmitCPU,610);
  a.cost(Cost::PublishMutexWait,150);
  a.cost(Cost::CreditWait,0);
  a.cost(Cost::ReplyWait,300);
  a.cost(Cost::QueueAge,1200);
  n=a.snapshot();
  require(n.originalApiCalls==20 && n.existingClientSkipped==3,
          "S2 original API vs existing Client dedup accounting");
  require(n.publicationAttempts==15 && n.actualPublished==14 &&
          n.failedAttempts==1,"S2 publication attempts/results");
  require(n.shaderPublished==3 && n.texturePublished==8 &&
          n.draws==1 && n.verifiedSafeToSuppress==0,
          "S2 counts must not misstate candidate as safely removable");
  require(n.costs[size_t(Cost::ClientSubmitCPU)].samples==2 &&
          n.costs[size_t(Cost::ClientSubmitCPU)].totalNs==1450 &&
          n.costs[size_t(Cost::ClientSubmitCPU)].minNs==610 &&
          n.costs[size_t(Cost::ClientSubmitCPU)].maxNs==840,
          "S2 exact client submit timing aggregation");
  require(n.costs[size_t(Cost::CreditWait)].samples==1 &&
          n.costs[size_t(Cost::CreditWait)].totalNs==0,
          "S2 measured zero must differ from unmeasured/null");
  require(n.forced[size_t(ForceReason::Draw)]==1 &&
          n.forced[size_t(ForceReason::SynchronousQuery)]==1,
          "S2 actual forced publication cause counters");
  require(n.fences[size_t(Fence::Reset)]==1 &&
          n.fences[size_t(Fence::StateBlock)]==1 &&
          n.fences[size_t(Fence::Failed)]==1,
          "S2 state/readback/failed barrier accounting");
  require(n.physicalPublishedBlocks==2&&n.physicalPublishedBytes==384&&
          n.wireRecordsMeasured==n.actualPublished&&
          n.wireRecordsUnknown==0,
          "S2 physical IPC block byte measurements separate from logical sends");
  require(n.publishedPayloadBytes==64,
          "S2 only real payload bytes from shader accepted");
  PublicationAudit absent;
  auto unmeasured=mk(Op::Texture,7,1,1,1,0,64,21,1);
  unmeasured.wireMeasured=false;
  absent.published(unmeasured);
  const auto missing=absent.snapshot();
  require(missing.wireRecordsUnknown==1&&missing.wireRecordsMeasured==0&&
          missing.publishedWireBytes==0&&missing.physicalPublishedBlocks==0,
          "S2 missing actual byte measurement cannot be mistaken for zero");
  std::cout<<"S2_CLIENT_AUDIT_DETERMINISTIC_INVARIANTS_PASS\n";
}
static void shaderFencesAndWrap() {
  PublicationAudit a;
  // Modulo 2^32 rollover is a valid uninterrupted UID sequence.
  a.published(mk(Op::PSInt,UINT32_MAX-1,2,6,2,32));
  a.published(mk(Op::PSInt,UINT32_MAX,2,6,2,32));
  a.published(mk(Op::PSInt,0,2,6,2,32));
  require(a.snapshot().uidGaps==0 &&
          a.snapshot().strictShader.fullCallOverwrites==2,
          "S2 32-bit wrap or successive whole shader overwrites");
  a.localBarrier(Fence::Query);
  a.published(mk(Op::PSInt,1,2,6,2,32));
  require(a.snapshot().strictShader.fullCallOverwrites==2,
          "S2 readback must not claim cross-query write elimination");
  a.published(mk(Op::Texture,2,2,1,1,0,8,50,7));
  a.published(mk(Op::VSBool,3,2,0,1,4));
  a.published(mk(Op::Texture,4,2,1,1,0,8,51,7));
  require(a.snapshot().candidateTextureSuperseded==0,
          "S2 conservative shader barrier must block texture fusion");
  a.published(mk(Op::Texture,5,2,UINT32_MAX,1,0,8,51,7));
  require(a.snapshot().invalidObservations==1,
          "S2 invalid texture slot must fail closed");
  a.published(mk(Op::PSFloat,6,2,4095,2,32));
  require(a.snapshot().invalidObservations==2,
          "S2 shader interval overrun must fail closed");
  a.published(mk(Op::Texture,7,2,256,1,0,8,0,0));
  a.published(mk(Op::Texture,8,2,256,1,0,8,0,0));
  require(a.snapshot().candidateTextureSuperseded==1 &&
          a.snapshot().identicalTextureRebinds==1,
          "S2 valid vertex sampler slot 256 and null texture unbind");
  a.published(mk(Op::Draw,9));
  require(a.snapshot().verifiedSafeToSuppress==0,
          "S2 only structural estimates, never allow suppression");
  // Published unknown/Reset are already fenced by C49::complete. The S2
  // wrapper must not inflate the existing observer's barrier statistics.
  PublicationAudit barriers;
  barriers.published(mk(Op::Unknown,0));
  require(barriers.snapshot().strictShader.barriers==1 &&
          barriers.snapshot().optimisticShader.barriers==1,
          "S2 unknown must not double-count C49 fences");
  barriers.published(mk(Op::Reset,1));
  require(barriers.snapshot().strictShader.barriers==2 &&
          barriers.snapshot().optimisticShader.barriers==2,
          "S2 Reset must fence once in each C49 window");
  barriers.localBarrier(Fence::Query);
  require(barriers.snapshot().strictShader.barriers==3,
          "S2 local getter must supply a real C49 barrier");
  barriers.published(mk(Op::Texture,2,1,UINT32_MAX,1,0,8));
  require(barriers.snapshot().strictShader.barriers==4 &&
          barriers.snapshot().optimisticShader.barriers==4,
          "S2 invalid texture must fence both windows exactly once");
  std::cout<<"S2_CLIENT_AUDIT_UID_WRAP_GETTER_STATEBLOCK_FAIL_CLOSED_PASS\n";
}
static uint32_t rand32(uint32_t& x) {
  x ^= x<<13; x ^= x>>17; x ^= x<<5; return x;
}
static void randomSequence() {
  PublicationAudit a;
  uint32_t seed=0x9344c72u, uid=UINT32_MAX-200u;
  uint64_t expected=0, wire=0, payload=0,textureCandidates=0;
  bool seen[3][4]{};
  for(unsigned i=0;i<8192;++i) {
    const auto v=rand32(seed);
    Op op; Record rec;
    if((v%11)==0) op=Op::Draw;
    else if((v%13)==0) op=Op::Unknown;
    else if((v%17)==0) op=Op::Readback;
    else op=Op::Texture;
    rec=mk(op,uid++,1+(v%3),v%4,1,0,8+(v%5),1+(v%37),v%9);
    if(op==Op::Texture) {
      // Strict texture candidate oracle within the current ordered window.
      if(seen[rec.device-1][rec.start])++textureCandidates;
      seen[rec.device-1][rec.start]=true;
    } else {
      for(auto& row:seen)for(bool& flag:row)flag=false;
    }
    a.published(rec);
    ++expected;wire+=rec.wireBytes;payload+=rec.payloadBytes;
  }
  const auto n=a.snapshot();
  require(n.actualPublished==expected && n.publishedWireBytes==wire &&
          n.publishedPayloadBytes==payload && n.uidGaps==0,
          "S2 randomized real-byte/UID/command count accounting");
  require(n.candidateTextureSuperseded==textureCandidates,
          "S2 randomized same-window texture overwrite oracle");
  require(n.verifiedSafeToSuppress==0,
          "S2 randomized observer must never remove a command");
  std::cout<<"S2_CLIENT_AUDIT_8192_RANDOM_ORDERED_RECORDS_PASS candidates="
           <<textureCandidates<<" published="<<n.actualPublished<<"\n";
}
int main() {
  try{
    deterministic();shaderFencesAndWrap();randomSequence();
    std::cout<<"S2_CLIENT_PUBLICATION_READ_ONLY_CONTRACT_PASS\n";
  }catch(const std::exception& e) {
    std::cerr<<"S2_CLIENT_AUDIT_FAILURE "<<e.what()<<"\n";return 1;
  }
}

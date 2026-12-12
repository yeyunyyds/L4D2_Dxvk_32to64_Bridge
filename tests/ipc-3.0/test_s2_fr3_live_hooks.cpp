// SPDX-License-Identifier: MIT
// S2 FR3 compile-only Client opt-in test with independent PSCS publishers.
// Never treats a synthetic trace as actual L4D2/game performance.
#include "s2_fr3_live_hooks.h"
#include <array>
#include <atomic>
#include <cstdint>
#include <iostream>
#include <thread>
#include <stdexcept>
#include <cstring>
static void expect(bool ok,const char* why) {
  if(!ok)throw std::runtime_error(why);
}
int main(int argc,char** argv){
#if !(defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT)
#error S2 FR3 test must compile actual Client-only active source
#endif
  try {
    using ldb_s2::Op;
    constexpr uint32_t N=40000;
    if(argc!=2 || (std::strcmp(argv[1],"on")!=0 &&
                   std::strcmp(argv[1],"off")!=0))
      throw std::runtime_error("S2 FR6 requires on|off expectation");
    const bool expectOn=std::strcmp(argv[1],"on")==0;
    expect(ldb_s2_fr3::enabled()==expectOn,
           "S2 FR6 runtime switch does not match this process opt-in");
    if(!expectOn){
      for(uint32_t i=0;i<N;++i){
        ldb_s2_fr3::original(Op::VSFloat);
        ldb_s2_fr3::original(Op::Texture);
        ldb_s2_fr3::existingSkip(Op::VSFloat);
        ldb_s2_fr3::physical(96);
        expect(!ldb_s2_fr3::committed(Op::Texture,i,7),
               "S2 FR6 OFF emitted an active queued command");
        expect(ldb_s2_fr3::checkpoint(true,false,false,true).reason==
               ldb_s2_fr3::CheckpointReason::None,
               "S2 FR6 OFF emitted an active checkpoint");
      }
      const auto frozen=ldb_s2_fr3::summary();
      expect(frozen.originalApiCalls==0&&frozen.existingClientSkipped==0&&
             frozen.published==0&&frozen.actualBlocks==0&&
             frozen.actualBlockBytes==0,
             "S2 FR6 OFF counters changed or allocated source records");
      expect(ldb_s2_fr3::recorder().concurrentStats().accepted==0,
             "S2 FR6 OFF created detailed records");
      std::cout<<"S2_FR6_SAME_BINARY_DEFAULT_OFF_NO_COUNTERS_PASS\\n";
      return 0;
    }
    // Only Device thread invokes the existing-mutex-only record helper.
    // Four separate concurrent non-Device PSCS publishers emit bytes.
    uint32_t logReceipts=0;
    for(uint32_t i=0;i<N;++i){
      ldb_s2_fr3::original(Op::VSFloat);
      if((i%8)==0){
        ldb_s2_fr3::existingSkip(Op::VSFloat);
      }else {
        if(ldb_s2_fr3::committed(Op::VSFloat,i,7))++logReceipts;
      }
      ldb_s2_fr3::original(Op::Texture);
      if(ldb_s2_fr3::committed(Op::Texture,i,7))++logReceipts;
    }
    std::array<std::thread,4> producers;
    for(uint32_t p=0;p<producers.size();++p) {
      producers[p]=std::thread([] {
        for(uint32_t i=0;i<N;++i)
          ldb_s2_fr3::physical(96);
      });
    }
    for(auto& t:producers)t.join();
    // Real short scene may not reach 65,536 setter messages. Verify
    // low-frequency source checkpoints exist independently of setter count.
    using ldb_s2_fr3::CheckpointReason;
    auto cp=ldb_s2_fr3::checkpoint(true,false,false,false);
    expect(cp.reason==CheckpointReason::FirstPresent &&
           cp.queuedPresentCount==1&&cp.queuedResetEpoch==0,
           "FR4 first queued Present must emit a first-session receipt");
    for(uint32_t i=2;i<256;++i){
      cp=ldb_s2_fr3::checkpoint(true,false,false,false);
      expect(cp.reason==CheckpointReason::None &&
             cp.queuedPresentCount==i,"FR4 emitted per-Present log");
    }
    cp=ldb_s2_fr3::checkpoint(true,false,false,false);
    expect(cp.reason==CheckpointReason::PeriodicPresent &&
           cp.queuedPresentCount==256,
           "FR4 256 queued Present checkpoint missing");
    cp=ldb_s2_fr3::checkpoint(false,true,false,false);
    expect(cp.reason==CheckpointReason::ResetQueued &&
           cp.queuedResetEpoch==1,
           "FR4 queued Reset epoch checkpoint missing");
    cp=ldb_s2_fr3::checkpoint(false,true,false,true);
    expect(cp.reason==CheckpointReason::ResetQueued &&
           cp.queuedResetEpoch==2,
           "FR4 queued Reset must take priority over volume interval");
    cp=ldb_s2_fr3::checkpoint(false,false,true,true);
    expect(cp.reason==CheckpointReason::DestroyQueued &&
           cp.queuedResetEpoch==2,
           "FR4 Destroy must take priority over volume interval");
    cp=ldb_s2_fr3::checkpoint(false,false,false,true);
    expect(cp.reason==CheckpointReason::Volume,
           "FR4 65k-setter interval checkpoint lost");
    std::cout<<"S2_FR4_QUEUED_PRESENT_RESET_DESTROY_BOUNDED_CHECKPOINTS_PASS\\n";
    const auto counts=ldb_s2_fr3::summary();
    expect(logReceipts==1,"FR3 bounded summary cadence changed");
    expect(counts.originalByOp[size_t(Op::VSFloat)]==N &&
           counts.existingSkippedByOp[size_t(Op::VSFloat)]==N/8 &&
           counts.op[size_t(Op::VSFloat)]==N-N/8 &&
           counts.originalByOp[size_t(Op::Texture)]==N &&
           counts.existingSkippedByOp[size_t(Op::Texture)]==0 &&
           counts.op[size_t(Op::Texture)]==N &&
           counts.published==(2*N-N/8),
           "FR3 exact read-only source raw/skip/queued counts mismatch");
    expect(counts.actualBlocks==4*N &&
           counts.actualBlockBytes==uint64_t(4)*N*96 &&
           counts.wireMeasured==0&&counts.wireUnknown==counts.published,
           "FR3 physical multi-writer source byte/count isolation wrong");
    expect(ldb_s2_fr3::recorder().concurrentStats().accepted==0&&
           ldb_s2_fr3::recorder().concurrentStats().dropped==0,
           "FR3 counts-only must not allocate/generate detailed events");
    std::cout<<"S2_FR3_FOUR_INDEPENDENT_PSCS_PUBLISHERS_ATOMIC_PHYSICAL_PARITY_PASS "
             <<"queued="<<counts.published<<" bytes="<<counts.actualBlockBytes
             <<" raw="<<counts.originalApiCalls<<" skip="<<counts.existingClientSkipped<<"\n";
  } catch(const std::exception& e) {
    std::cerr<<"S2_FR3_FAILURE "<<e.what()<<"\n";return 1;
  }
}

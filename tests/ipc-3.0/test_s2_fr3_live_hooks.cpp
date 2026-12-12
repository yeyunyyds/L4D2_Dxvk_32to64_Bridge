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
static void expect(bool ok,const char* why) {
  if(!ok)throw std::runtime_error(why);
}
int main(){
#if !(defined(REMIX_BRIDGE_CLIENT) && defined(LDB_PSCS_S2_READ_ONLY_AUDIT) && LDB_PSCS_S2_READ_ONLY_AUDIT)
#error S2 FR3 test must compile actual Client-only active source
#endif
  try {
    using ldb_s2::Op;
    constexpr uint32_t N=40000;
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

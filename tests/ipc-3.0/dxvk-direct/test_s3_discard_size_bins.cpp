// SPDX-License-Identifier: MIT
// S3: pure CPU contract for a bounded true-DXVK DISCARD size histogram.
// Never claim host/game coverage merely because this helper compiles.
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <thread>
#include "s3_dxvk_discard_size_bins.h"
using namespace ldb_s3_bins;
static void require(bool pass,const char* message) {
  if(!pass)throw std::runtime_error(message);
}
int main() {
  try {
    constexpr uint64_t KiB=1024, MiB=KiB*KiB;
    static_assert(bucket(0)==0);
    static_assert(bucket(64*KiB)==0);
    static_assert(bucket(64*KiB+1)==1);
    static_assert(bucket(256*KiB)==1);
    static_assert(bucket(256*KiB+1)==2);
    static_assert(bucket(1*MiB)==2);
    static_assert(bucket(1*MiB+1)==3);
    static_assert(bucket(4*MiB)==3);
    static_assert(bucket(4*MiB+1)==4);
    static_assert(bucket(8*MiB)==4);
    static_assert(bucket(8*MiB+1)==5);
    static_assert(bucket(16*MiB)==5);
    static_assert(bucket(16*MiB+1)==6);
    static_assert(bucket(32*MiB)==6);
    static_assert(bucket(32*MiB+1)==7);
    static_assert(bucket(48*MiB)==7);
    const auto zero=snapshot();
    for(unsigned i=0;i<8;++i)
      require(!zero.discard_calls[i] &&
              !zero.attributed_fence_wait_calls[i],
              "S3 histogram initial counters not zero");
    // Each fixed bucket gets a known positive sample and one genuinely
    // attributed fence. Bytes are ORIGINAL desc.Size, not 60B payload.
    const uint64_t sizes[]={64*KiB,256*KiB,1*MiB,4*MiB,
                            8*MiB,16*MiB,32*MiB,48*MiB};
    for(unsigned i=0;i<8;++i) {
      DiscardScope record(sizes[i],true);
      noteCompletedFenceWait(uint64_t(i+1));
    }
    const auto first=snapshot();
    for(unsigned i=0;i<8;++i) {
      require(first.discard_calls[i]==1,"S3 histogram size bucket wrong");
      require(first.discard_resource_bytes[i]==sizes[i],
              "S3 histogram bytes should count full buffer size");
      require(first.attributed_fence_wait_calls[i]==1,
              "S3 histogram fence count bucket mismatch");
      require(first.attributed_fence_wait_qpc[i]==i+1,
              "S3 histogram fence wall ticks bucket mismatch");
    }
    require(first.max_discard_resource_size_bytes==48*MiB,
            "S3 histogram max full resource size wrong");
    // Scoped original source-locked LockBuffer can nest internal calls;
    // a skipped DISCARD must not inherit its parent's timing bucket.
    {
      DiscardScope outer(48*MiB,true);
      noteCompletedFenceWait(11);
      {
        DiscardScope ignored(24*MiB,false);
        noteCompletedFenceWait(999);
      }
      noteCompletedFenceWait(7);
      {
        DiscardScope inner(8*MiB,true);
        noteCompletedFenceWait(5);
      }
      noteCompletedFenceWait(3);
    }
    noteCompletedFenceWait(1000000); // no v5 current DISCARD, ignore.
    auto nested=snapshot();
    require(nested.discard_calls[7]==2 &&
            nested.attributed_fence_wait_calls[7]==4 &&
            nested.attributed_fence_wait_qpc[7]==8+11+7+3,
            "S3 nested scope did not restore the parent size correctly");
    require(nested.discard_calls[4]==2 &&
            nested.attributed_fence_wait_calls[4]==2 &&
            nested.attributed_fence_wait_qpc[4]==5+5,
            "S3 nested scope inner fence credited to wrong size");
    require(nested.discard_calls[6]==1 &&
            nested.attributed_fence_wait_calls[6]==1,
            "S3 inactive nested scope leaked fence attribution");
    // Independent host threads cannot share a current size bucket.
    std::thread worker([] {
      DiscardScope active(24ull*1024ull*1024ull,true);
      noteCompletedFenceWait(19);
    });
    noteCompletedFenceWait(500); // outside scope on main thread: ignore.
    worker.join();
    auto done=snapshot();
    require(done.discard_calls[6]==2 &&
            done.discard_resource_bytes[6]==32*MiB+24*MiB &&
            done.attributed_fence_wait_calls[6]==2 &&
            done.attributed_fence_wait_qpc[6]==7+19,
            "S3 cross-thread histogram aggregation lost scoped identity");
    require(done.max_discard_resource_size_bytes==48*MiB,
            "S3 histogram high-water corrupted");
    std::puts("S3_DXVK_DISCARD_RESOURCE_HISTOGRAM_8_BIN_ATOMIC_SCOPE_PASS");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"S3_SIZE_BIN_CONTRACT_FAIL %s\n",e.what());
    return 1;
  }
}

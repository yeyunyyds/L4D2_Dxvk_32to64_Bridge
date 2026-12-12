// SPDX-License-Identifier: MIT
// S2 M90: same one binary x86-Client FR6 exact source hook CPU-only load.
// No Vulkan, IPC, game frame, x64 Host, performance promotion or suppression.
#include <chrono>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include "s2_fr3_live_hooks.h"

int main(int argc, char** argv) {
  try {
    if(argc!=2 || (std::strcmp(argv[1],"on") &&
                   std::strcmp(argv[1],"off")))
      throw std::runtime_error("mode must be on/off");
    const bool on=std::strcmp(argv[1],"on")==0;
    if(ldb_s2_fr3::enabled()!=on)
      throw std::runtime_error("latch mismatch");
    constexpr uint32_t n=240000;
    const auto begin=std::chrono::steady_clock::now();
    for(uint32_t i=0;i<n;++i) {
      ldb_s2_fr3::original(ldb_s2::Op::VSFloat);
      if((i&7u)==0u) {
        ldb_s2_fr3::existingSkip(ldb_s2::Op::VSFloat);
      } else {
        (void)ldb_s2_fr3::committed(ldb_s2::Op::VSFloat,i,1);
      }
      if((i&31u)==0u) ldb_s2_fr3::physical(96);
      if((i&255u)==0u) {
        (void)ldb_s2_fr3::checkpoint(true,false,false,false);
      }
    }
    const auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now()-begin).count();
    const auto out=ldb_s2_fr3::summary();
    const uint64_t expectedSkip=n/8;
    const uint64_t expectedQueued=n-expectedSkip;
    const uint64_t expectedBlocks=n/32;
    if(on) {
      if(out.originalApiCalls!=n ||
         out.existingClientSkipped!=expectedSkip ||
         out.published!=expectedQueued ||
         out.actualBlocks!=expectedBlocks ||
         out.actualBlockBytes!=expectedBlocks*96)
        throw std::runtime_error("ON original source evidence parity failed");
    } else {
      if(out.originalApiCalls || out.existingClientSkipped ||
         out.published || out.actualBlocks || out.actualBlockBytes)
        throw std::runtime_error("OFF source counter mutated");
    }
    if(elapsed<0)
      throw std::runtime_error("invalid steady_clock duration");
    std::cout<<"{\"schema\":\"ldb.s2.m90.observer-cost.v1\","
             <<"\"mode\":\""<<(on?"on":"off")<<"\","
             <<"\"calls\":"<<n<<","
             <<"\"elapsed_ns\":"<<elapsed<<","
             <<"\"raw\":"<<out.originalApiCalls<<","
             <<"\"filtered\":"<<out.existingClientSkipped<<","
             <<"\"generic_queued\":"<<out.published<<","
             <<"\"physical_blocks\":"<<out.actualBlocks<<"}\n";
  }catch(const std::exception& e) {
    std::cerr<<"S2_M90_CPU_ONLY_FAIL "<<e.what()<<"\n";
    return 1;
  }
  return 0;
}

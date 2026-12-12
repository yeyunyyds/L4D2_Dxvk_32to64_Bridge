// SPDX-License-Identifier: MIT
// S2 GI1: non-binding *synthetic* source construction A/B microbenchmark.
// Same 32-bit UID, Generic body codec, block sink and input for both modes.
// Reports both orders and timing dispersion. This is NOT real L4D2 frame time.
#include "s2_generic_inline_direct.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>

using namespace ldb_s2_gi1;
namespace {
constexpr size_t N=32768;
struct Item { Command c; uint32_t seed; };
uint32_t random(uint32_t& s) {
  s^=s<<13;s^=s>>17;s^=s<<5;return s;
}
uint32_t emit(uint8_t* dst,uint32_t n,const Item& item) {
  if(n!=item.c.bodyBytes||n<4)return 0;
  std::memcpy(dst,&item.c.semanticUid,4);
  auto x=item.seed;
  for(uint32_t p=4;p<n;p+=4) {
    x=x*1664525u+1013904223u;
    std::memcpy(dst+p,&x,4);
  }
  return n;
}
struct State {
  uint64_t checksum=14695981039346656037ull;
  uint64_t receipts=0;
  bool sink(const uint8_t* p,uint32_t bytes,uint32_t records) {
    // Same source-visible materialization and bounded block sink for both.
    checksum^=(bytes*17ull+records*123ull);
    for(uint32_t i=0;i<bytes;i+=32)
      checksum=(checksum^p[i])*1099511628211ull;
    ++receipts;
    return true;
  }
};
struct Measure {
  uint64_t ns=0,checksum=0,stagedBytes=0;
};
std::array<Item,N> input{};
void initialize() {
  uint32_t seed=0x7eac9d62u;
  for(size_t i=0;i<N;++i) {
    const auto r=random(seed);
    const Kind k=static_cast<Kind>(r%7u);
    input[i]={Command{
      uint16_t(1u+(r>>16)%32760u),r&3u,(r>>8)%2048u,
      4+4*((r>>10)%64u),k,
      k==Kind::Readback||k==Kind::Reset||i%67==0,
      uint32_t(i+0xffffef00u)},r^0x0ddcaae1u};
  }
}
bool eligible(Kind k) {
  return k==Kind::ShaderF||k==Kind::ShaderI||
         k==Kind::ShaderB||k==Kind::Texture;
}
Measure run(bool direct) {
  Writer writer;State sink{};
  std::array<uint8_t,MaxInlineBody> temp{};
  const auto callback=[&](const uint8_t* p,uint32_t n,uint32_t r) {
    return sink.sink(p,n,r);
  };
  const auto start=std::chrono::steady_clock::now();
  for(const auto& item:input){
    Result status=Result::FaultNoReplay;
    if(direct && eligible(item.c.kind)) {
      status=writer.direct(item.c,[&](uint8_t* p,uint32_t n){
        return emit(p,n,item);
      },callback);
    }else{
      if(emit(temp.data(),item.c.bodyBytes,item)!=item.c.bodyBytes)
        throw std::runtime_error("S2 GI1 microbench original codec invalid");
      status=writer.ordinary(item.c,temp.data(),callback);
    }
    if(status!=Result::Committed)
      throw std::runtime_error("S2 GI1 microbench source commit failure");
  }
  if(!writer.flush(callback))
    throw std::runtime_error("S2 GI1 microbench final block failure");
  const auto end=std::chrono::steady_clock::now();
  const auto c=writer.counters();
  if(c.committed!=N||c.publishedRecords!=N)
    throw std::runtime_error("S2 GI1 microbench changed original record count");
  return {uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
             end-start).count()),sink.checksum,c.additionalStagingCopyBytes};
}
uint64_t median(std::array<uint64_t,8> data) {
  std::sort(data.begin(),data.end());
  return (data[3]+data[4])/2;
}
}
int main(){
  try {
    initialize();
    const auto warmA=run(false),warmB=run(true);
    if(warmA.checksum!=warmB.checksum)
      throw std::runtime_error("S2 GI1 microbench warmup byte mismatch");
    std::array<uint64_t,8> a{},b{};
    for(unsigned i=0;i<8;++i) {
      // Matched A/B, B/A alternation; every sample uses exactly same input.
      const bool reversed=i&1;
      const auto first=run(reversed);
      const auto second=run(!reversed);
      const auto old=reversed?second:first;
      const auto newer=reversed?first:second;
      if(old.checksum!=newer.checksum ||
         old.checksum!=warmA.checksum ||
         old.stagedBytes<=newer.stagedBytes)
        throw std::runtime_error("S2 GI1 microbench changed same-wire work");
      a[i]=old.ns;b[i]=newer.ns;
    }
    const auto medA=median(a),medB=median(b);
    std::printf("S2_GI1_SYNTHETIC_SOURCE_ABBA_TIME_ONLY "
                "records=%zu baseline_median_ns=%llu "
                "direct_median_ns=%llu baseline_min_ns=%llu "
                "direct_min_ns=%llu staging_bytes_old=%llu "
                "staging_bytes_new=%llu checksum=%llu\\n",
                N,
                static_cast<unsigned long long>(medA),
                static_cast<unsigned long long>(medB),
                static_cast<unsigned long long>(*std::min_element(a.begin(),a.end())),
                static_cast<unsigned long long>(*std::min_element(b.begin(),b.end())),
                static_cast<unsigned long long>(warmA.stagedBytes),
                static_cast<unsigned long long>(warmB.stagedBytes),
                static_cast<unsigned long long>(warmA.checksum));
    std::puts("S2_GI1_SOURCE_ABBA_MICROBENCH_PARITY_PASS_NO_FPS_CLAIM");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"S2_GI1_MICROBENCH_FAIL %s\\n",e.what());
    return 1;
  }
}

// SPDX-License-Identifier: MIT
// M101 CPU-cost experiment: SAME native Writer, SAME records/bytes/order.
// A: pinned original copy -> shared readback FNV; B3: static memcpy -> source FNV.
// The original PSCS allocator/queue/mutex and in-game CPU ARE NOT modeled.
// No production implementation is switched on by this fixture.
// Exact old S2 M101 source is staged from Git blob 7f19b983a0332e611199b60f849703bcc5d275d2.
// Rename only its internal C++ namespace; never change the original Writer body.
#define ldb_m101 ldb_m101_original
#include "m101_original_writer.h"
#undef ldb_m101
#define LDB_M101_FUSED_HASH_EXPERIMENT 1
#define LDB_M101_STATIC_SOURCE_HASH_EXPERIMENT 1
#include "m101_direct_writer.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>
#else
#include <ctime>
#endif
using namespace ldb_m100;
using namespace ldb_m101;
struct FloatOne { FloatRange range; float data[4]; };
struct Measurement { uint64_t cpu=0; uint64_t wall=0; uint64_t blocks=0;
  uint64_t draws=0;uint64_t hashShared=0,hashSource=0;uint64_t writes=0;
  uint64_t copied=0;uint64_t fnv=0;uint32_t firstTotal=0;
  std::vector<uint8_t> first;uint64_t parityDigest=0; };
static volatile uint64_t observable=0;
#ifdef _WIN32
static uint64_t threadCpu() {
  ULONG64 cycles=0;
  if(!QueryThreadCycleTime(GetCurrentThread(),&cycles))
    throw std::runtime_error("QueryThreadCycleTime failed");
  return static_cast<uint64_t>(cycles);
}
static const char* cpuUnit(){return "thread_cycles";}
#else
static uint64_t threadCpu() {
  timespec ts{};
  if(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts))throw std::runtime_error("thread CPU clock");
  return uint64_t(ts.tv_sec)*1000000000ULL+uint64_t(ts.tv_nsec);
}
static const char* cpuUnit(){return "thread_cpu_ns";}
#endif
static uint64_t wallNs() {
  const auto n=std::chrono::steady_clock::now().time_since_epoch();
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(n).count());
}
#if defined(_MSC_VER)
__declspec(noinline)
#elif defined(__GNUC__)
__attribute__((noinline))
#endif
static void observeBlock(const uint8_t* bytes,uint32_t count) {
  // Compiler must materialize the whole shared block before external read.
  // Deliberately small/equal for A/B; NOT a receiving-side decode.
  observable+=bytes[0]+bytes[80]+bytes[count-1];
}
static void check(bool ok,const char* text) {
  if(!ok)throw std::runtime_error(text);
}
template<bool Fused>
static Measurement runCore(unsigned batch,bool churn,unsigned iterations,
                           bool checkEveryBlock) {
  Measurement m{};m.draws=uint64_t(iterations)*batch;m.blocks=iterations;
  const uint64_t startCpu=threadCpu(),startWall=wallNs();
  for(unsigned i=0;i<iterations;++i) {
    // Original fixed 4096B credit, one ordered M100 grant per block.
    std::array<uint8_t,4096> span{};
    using GrantT=typename std::conditional<Fused,ldb_m101::Grant,
                                            ldb_m101_original::Grant>::type;
    using WriterT=typename std::conditional<Fused,ldb_m101::Writer,
                                             ldb_m101_original::Writer>::type;
    GrantT g{};g.mappedBytes=span.data();g.capacity=4096;
    g.sessionNonce=0xa1a2a3a4a5a6a7a8ULL;
    g.streamId=1;g.deviceEpoch=2;
    g.firstSequence=1000ULL+uint64_t(i)*batch*6u;
    g.blockSequence=42ULL+i;
    g.leaseId=0x1122334455667788ULL+i;
    g.capabilities=SupportedCapabilities;
    WriterT w;
    if constexpr(Fused)
      check(w.begin(g),"begin B3 static source-hash");
    else check(w.begin(g),"begin original");
    const uint32_t slotMove=churn?i%23u:0u;
    const uint32_t genMove=churn?i%17u:0u;
    const BindVB vb{{7+slotMove,3+genMove,2,uint16_t(Kind::VertexBuffer),0},0,0,32};
    const BindIB ib{{8+slotMove,2+genMove,2,uint16_t(Kind::IndexBuffer),0}};
    const BindTexture tex{{9+slotMove,5+genMove,2,uint16_t(Kind::Texture2D),0},0};
    const FloatOne vs{{3,1},{1,2,3,4}},ps{{5,1},{0.5f,0.25f,0,1}};
    const DrawIndexed draw{4,0,0,3,0,1};
    for(unsigned d=0;d<batch;++d) {
      const uint32_t uid=500u+i*batch*6u+d*6u;
      check(w.append(Opcode::BindVB,uid,&vb,sizeof(vb)),"BindVB");
      check(w.append(Opcode::BindIB,uid+1,&ib,sizeof(ib)),"BindIB");
      check(w.append(Opcode::BindTexture,uid+2,&tex,sizeof(tex)),"BindTex");
      check(w.append(Opcode::SetVSFloat,uid+3,&vs,sizeof(vs)),"VS");
      check(w.append(Opcode::SetPSFloat,uid+4,&ps,sizeof(ps)),"PS");
      check(w.append(Opcode::DrawIndexed,uid+5,&draw,sizeof(draw)),"Draw");
    }
    uint32_t total=0;
    check(w.seal(&total),"seal");
    check(total==80u+224u*batch,"expected byte length");
    check(w.publish([](const auto&,uint32_t count){
      return count>=sizeof(BlockHeader);},total),"publish");
    const auto& c=w.counters();
    if(checkEveryBlock) {
      if(i==0){m.first.assign(span.data(),span.data()+total);m.firstTotal=total;}
      BlockHeader h{};std::memcpy(&h,span.data(),sizeof(h));
      DecodedBatch decoded{};
      check(envelope(span.data(),total,h,4096,SupportedCapabilities),"Host envelope");
      check(decodeOnce(span.data(),total,h,decoded)==Delivery::Accepted &&
            decoded.count==6u*batch,"strict preflight parity");
      m.parityDigest=(m.parityDigest*1099511628211ULL)^fnv1a(span.data(),total);
    }
    // Use counters to prevent optimizing away business work.
    m.writes+=c.committedBytes;m.copied+=c.copiedFromTemporary;
    m.fnv+=c.fnvInputBytes;
    if constexpr(Fused)
      m.hashSource+=c.sourceBytesReadForFnv;
    else m.hashShared+=c.fnvInputBytes;
    observeBlock(span.data(),total);
  }
  m.cpu=threadCpu()-startCpu;
  m.wall=wallNs()-startWall;
  check(m.fnv==m.draws*224 && m.copied==m.draws*128 &&
        m.writes==iterations*80ULL+m.draws*224,"operation counters");
  if constexpr(Fused)
    check(m.hashShared==0 && m.hashSource==m.fnv,"fused accounting");
  else check(m.hashShared==m.fnv && m.hashSource==0,"original accounting");
  return m;
}
static Measurement run(HashPolicy policy,unsigned batch,bool churn,
                       unsigned iterations,bool checkEveryBlock=false) {
  if(policy==HashPolicy::CopyThenSourceHash)
    return runCore<true>(batch,churn,iterations,checkEveryBlock);
  return runCore<false>(batch,churn,iterations,checkEveryBlock);
}
static double perK(const Measurement& m){return 1000.0*double(m.cpu)/double(m.draws);}
static double change(double a,double b) {return (b/a-1.)*100.;}
static double median(std::vector<double> d) {
  std::sort(d.begin(),d.end());
  return (d[d.size()/2]+d[(d.size()-1)/2])*0.5;
}
static void workload(unsigned batch,bool churn,unsigned iterations) {
  // Full physical-atom fidelity: compare A and B for identical per-run inputs.
  const auto a=run(HashPolicy::ReadbackAfterCopy,batch,churn,48,true);
  const auto b=run(HashPolicy::CopyThenSourceHash,batch,churn,48,true);
  check(a.first==b.first && a.firstTotal==b.firstTotal &&
        a.parityDigest==b.parityDigest,
        "B3 static source-hash differs from original bytes");
  // Run once for warm-up, exclude it from all timing/noise figures.
  run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations);
  run(HashPolicy::CopyThenSourceHash,batch,churn,iterations);
  std::vector<double> aa,ab,valuesA,valuesB;
  // Two A/A balanced control trials: guard against time drift.
  for(unsigned trial=0;trial<2;++trial) {
    const double left=perK(run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations));
    const double right=perK(run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations));
    const double right2=perK(run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations));
    const double left2=perK(run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations));
    aa.push_back(change(0.5*(left+left2),0.5*(right+right2)));
  }
  // Six pre-registered ABBA pairs; no optimization chosen from one lucky run.
  for(unsigned trial=0;trial<6;++trial) {
    const auto a1=run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations);
    const auto b1=run(HashPolicy::CopyThenSourceHash,batch,churn,iterations);
    const auto b2=run(HashPolicy::CopyThenSourceHash,batch,churn,iterations);
    const auto a2=run(HashPolicy::ReadbackAfterCopy,batch,churn,iterations);
    const double ca=(perK(a1)+perK(a2))*0.5;
    const double cb=(perK(b1)+perK(b2))*0.5;
    valuesA.push_back(ca);valuesB.push_back(cb);
    ab.push_back(change(ca,cb));
  }
  const double aaNoise=std::max(std::abs(aa[0]),std::abs(aa[1]));
  const double medAB=median(ab);
  unsigned better=0;for(const auto p:ab)if(p<0)++better;
  // Research gate only; no default switch even when this is positive.
  const bool candidate=medAB< -std::max(5.0,2.0*aaNoise) && better>=5;
  std::printf("%u,%s,%u,%s,%.2f,%.2f,%.3f,%.3f,%u,%s,%llu,%llu,%llu,%llu\n",
    batch,churn?"churn":"static",iterations,cpuUnit(),
    median(valuesA),median(valuesB),medAB,aaNoise,better,
    candidate?"research_candidate":"no_proven_gain",
    static_cast<unsigned long long>(80ULL+224ULL*batch),
    static_cast<unsigned long long>(224ULL*batch),
    static_cast<unsigned long long>(224ULL*batch),
    static_cast<unsigned long long>(0));
}
int main(int argc,char** argv) {
  try {
    unsigned iterations=1000;
    if(argc==2)iterations=unsigned(std::stoul(argv[1]));
    check(iterations>=100 && iterations<=50000,"iterations 100..50000");
    std::puts("M101_B3_STATIC_SOURCE_HASH_BENCH_EXPERIMENT_ONLY;"
              " original_game_pscs_lock_wait=NOT_MEASURED;"
              " synthetic_queue_not_equal_live_runtime");
    std::puts("draw_batch,resource,iterations,cpu_unit,"
              "A_cpu_per_1000draw,B_cpu_per_1000draw,"
              "median_B_vs_A_pct,AA_max_noise_pct,AB_wins_of_6,"
              "research_gate,first_block_total_bytes,hash_input_bytes,"
              "A_shared_readback_bytes,B_shared_readback_bytes");
    for(unsigned draws:std::array<unsigned,4>{1,2,4,8}) {
      workload(draws,false,iterations);
      workload(draws,true,iterations);
    }
    std::printf("M101_BENCH_DONE sink=%llu\n",
      static_cast<unsigned long long>(observable));
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"M101_COST_BENCH_FAIL: %s\n",e.what());
    return 1;
  }
}

// SPDX-License-Identifier: MIT
// S2 policy cost study. NO GAME: original PSCS mutex, UploadPool/page-credit
// allocator, cross-process wake, Host, S3/DXVK and game caller lifetime ABSENT.
// Same six typed records/UIDs per Draw, different number of immutable blocks.
// A: ideal already-known MUP1 count; B: one MUP1 record/publication/API;
// C: experimental MUP2 incremental K=8/16/64 at public D3D9 call boundaries.
// This is NOT evidence of actual game CPU, FPS, original lock wait or P99.
#define LDB_M105_EXPERIMENTAL_QUEUE_HOOK 1
#include "m101_incremental_original_lease_v2.h"
#include "m105_pscs_original_uid_receipt.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <Windows.h>
#else
#include <ctime>
#endif
namespace mm=ldb_m100;
namespace mw=ldb_m101;
namespace mc=ldb_m101_callsite;
namespace mi=ldb_m101_incremental;
namespace m1=ldb_m105_provenance;
static volatile uint64_t sink=0;
static void must(bool yes,const char* why){
  if(!yes)throw std::runtime_error(why);
}
#ifdef _WIN32
static uint64_t cpuClock(){
  ULONG64 cycles=0;
  must(QueryThreadCycleTime(GetCurrentThread(),&cycles)!=0,"CPU cycles");
  return static_cast<uint64_t>(cycles);
}
static const char* cpuUnit="thread_cycles";
#else
static uint64_t cpuClock(){
  timespec t{};
  must(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0,"CPU clock");
  return uint64_t(t.tv_sec)*1000000000ULL+uint64_t(t.tv_nsec);
}
static const char* cpuUnit="thread_cpu_nanoseconds";
#endif
static uint64_t wallClock(){
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());
}
struct Source {
  uint32_t churn=0;
  static bool resolve(void* ctx,const mc::TrustedIdentity& id,
                      uint32_t resourceId,mm::Kind kind,
                      mm::ResourceToken* out){
    const auto& s=*static_cast<Source*>(ctx);
    if(!out || !id.negotiatedFullV1 || id.sessionNonce!=0xabcabbcc1234ULL ||
       id.sourceDeviceIdentity!=3 || id.streamId!=1 || id.deviceEpoch!=2)
      return false;
    uint32_t slot=0,gen=0;
    if(resourceId==101 && kind==mm::Kind::VertexBuffer){slot=7;gen=3;}
    if(resourceId==102 && kind==mm::Kind::IndexBuffer){slot=8;gen=2;}
    if(resourceId==103 && kind==mm::Kind::Texture2D){slot=9;gen=5;}
    if(!slot)return false;
    *out=mm::ResourceToken{slot,gen+s.churn,2,uint16_t(kind),0};
    return true;
  }
};
struct Dataset {
  std::array<float,4> vs{{1,2,3,4}},ps{{0.5f,0.25f,0,1}};
  std::array<mc::Call,48> calls{};
  explicit Dataset(unsigned draws){
    for(unsigned draw=0;draw<draws;++draw){
      auto* r=calls.data()+draw*6;
      r[0].kind=mc::CallKind::SetStreamSource;
      r[0].originalResourceId=101;r[0].strideBytes=32;
      r[1].kind=mc::CallKind::SetIndices;r[1].originalResourceId=102;
      r[2].kind=mc::CallKind::SetTexture;r[2].originalResourceId=103;
      r[3].kind=mc::CallKind::SetVSFloat;r[3].startRegister=3;
      r[3].registerCount=1;r[3].vectors=vs.data();
      r[4].kind=mc::CallKind::SetPSFloat;r[4].startRegister=5;
      r[4].registerCount=1;r[4].vectors=ps.data();
      r[5].kind=mc::CallKind::DrawIndexed;
      r[5].indexed=mm::DrawIndexed{4,0,0,3,0,1};
    }
  }
};
enum class Policy:uint8_t{KnownV1=0,PerCallV1=1,Incremental8=2,
                          Incremental16=3,Incremental64=4,
                          SinglePass8=5,SinglePass16=6,SinglePass64=7};
static const char* policyName(Policy p){
  switch(p){
  case Policy::KnownV1:return "MUP1_known_count_ideal";
  case Policy::PerCallV1:return "MUP1_per_call";
  case Policy::Incremental8:return "MUP2_K8";
  case Policy::Incremental16:return "MUP2_K16";
  case Policy::Incremental64:return "MUP2_K64";
  case Policy::SinglePass8:return "MUP2_K8_single_lookup";
  case Policy::SinglePass16:return "MUP2_K16_single_lookup";
  case Policy::SinglePass64:return "MUP2_K64_single_lookup";
  }
  return "invalid";
}
// Synthetic original StreamWriter frontier, absolutely NOT the real
// producer-owned PSCS queue. Only for modeled per-call CPU in this fixture.
struct ProxyQueue {
  uint64_t publications=0,lease=0;
  bool owner=true;
  mi::OriginalQueueGate callbacks() noexcept {
    return mi::OriginalQueueGate{
      this,
      [](void* p)noexcept -> uint64_t{
        return static_cast<ProxyQueue*>(p)->publications;
      },
      [](void* p,uint64_t leaseId)noexcept -> bool{
        const auto* q=static_cast<ProxyQueue*>(p);
        return q->owner && q->lease==leaseId;
      }
    };
  }
};
// Distinct original UID and logical ordinal policy cursor. This is
// SYNTHETIC source data behind the benchmark's simulated writer lock;
/// NOT proof of actual Native+C53 s_cmdCounter activity.
struct ProxyOriginalCursor {
  uint64_t nextOrdinal=0;
  uint32_t nextUid=0;
  static bool peek(void* ctx,uint64_t* out)noexcept {
    auto& x=*static_cast<ProxyOriginalCursor*>(ctx);
    if(!out)return false;
    *out=x.nextOrdinal;return true;
  }
  static bool issue(void* ctx,uint32_t* uid,uint64_t* ordinal)noexcept {
    auto& x=*static_cast<ProxyOriginalCursor*>(ctx);
    if(!uid||!ordinal)return false;
    *uid=x.nextUid;*ordinal=x.nextOrdinal;
    ++x.nextOrdinal;x.nextUid+=2;return true;
  }
  mi::OriginalSourceCursor callbacks()noexcept {
    return mi::OriginalSourceCursor{this,&peek,&issue};
  }
};
static mi::Mup2Negotiation simulatedNegotiation(
            const mc::TrustedIdentity& id,uint32_t cap) {
  mi::Mup2Negotiation w{};
  w.sessionNonce=id.sessionNonce;w.originalHostDeviceId=42;
  w.streamId=id.streamId;w.deviceEpoch=id.deviceEpoch;
  w.uidCapacity=cap;w.metadataVersion=mi::Version;
  w.originalClientAndHostConfirmed=true; // CPU fixture only
  return w;
}
struct Measurement {
  uint64_t cycles=0,wall=0,waitNs=0,blocks=0,mutexLocks=0,records=0;
  uint64_t committed=0,reserved=0,nominalCreditPages4096=0;
  uint64_t payloadCopies=0,hashRead=0;
  uint64_t draws=0;
};
// This is an *uncontended synthetic std::mutex* and measured stopwatch
// overhead, NOT the original PSCS m_mutex or actual queue contention.
template<class Fn>
static void originalLockProxy(std::mutex& m,Measurement& stats,Fn&& fn){
  const auto enter=wallClock();
  std::lock_guard<std::mutex> guard(m);
  stats.waitNs+=wallClock()-enter;
  ++stats.mutexLocks;
  fn();
}
static mw::Grant originalGrant(uint8_t* p,uint64_t seq,
                              uint64_t ordinal,uint64_t lease) {
  mw::Grant g{};g.mappedBytes=p;g.capacity=4096;
  g.sessionNonce=0xabcabbcc1234ULL;g.streamId=1;g.deviceEpoch=2;
  g.leaseId=lease;g.blockSequence=seq;g.firstSequence=ordinal;
  g.capabilities=mm::SupportedCapabilities;return g;
}
static void charge(Measurement& m,uint32_t prefix,uint32_t body,
                   uint32_t granted, uint64_t copies,uint64_t hash){
  ++m.blocks;m.committed+=prefix+body;m.reserved+=prefix+granted;
  // Hypothetical 4096B pages; MUST NOT be represented as original pool
  // actual page usage until the original PSCS allocator is measured.
  m.nominalCreditPages4096+=(prefix+granted+4095u)/4096u;
  m.payloadCopies+=copies;m.hashRead+=hash;
}
static Measurement sample(Policy mode,unsigned draws,bool churn,
                          unsigned iterations){
  const uint32_t count=draws*6u;
  must(draws>=1 && draws<=8 && count<=mm::MaxRecords,"draw range");
  Source source{};
  mc::ResourceAuthority auth{&source,&Source::resolve};
  const mc::TrustedIdentity identity{0xabcabbcc1234ULL,3,1,2,true};
  Dataset data(draws);
  std::mutex simulatedOriginalMutex{};
  ProxyQueue originalQueueProxy{};
  std::array<uint8_t,10000> region{};
  std::array<uint32_t,mm::MaxRecords> uids{};
  Measurement m{};m.draws=uint64_t(draws)*iterations;
  const uint64_t beforeCPU=cpuClock(),beforeWall=wallClock();
  for(unsigned iter=0;iter<iterations;++iter){
    source.churn=churn?iter%23:0;
    for(uint32_t i=0;i<count;++i)uids[i]=1000u+iter*128u+i*2u;
    const uint64_t baseSeq=100u+uint64_t(iter)*128u;
    const uint64_t ordinal=uint64_t(iter)*128u;
    if(mode==Policy::KnownV1){
      originalLockProxy(simulatedOriginalMutex,m,[&]{
        must(mc::preflightBatch(data.calls.data(),count,identity,auth)==
            mc::Result::FastEligible,"known upfront preflight");
        const uint32_t pre=m1::prefixBytes(count);
        mw::Grant g=originalGrant(region.data()+pre,baseSeq,ordinal,
                                 baseSeq+1u);
        mw::Writer w{};
        must(w.begin(g),"known Begin");
        must(mc::appendBatchAuthorized(w,data.calls.data(),count,
                        identity,auth,uids.data()),"known append");
        uint32_t bytes=0;
        must(w.seal(&bytes),"known Seal");
        m1::Envelope e{};
        e.sessionNonce=g.sessionNonce;e.streamId=g.streamId;
        e.deviceEpoch=g.deviceEpoch;e.blockSequence=g.blockSequence;
        e.leaseId=g.leaseId;e.firstSequence=g.firstSequence;
        e.uidCount=count;e.blockBytes=bytes;
        must(m1::writePrefix(region.data(),uint32_t(region.size()),
                             e,uids.data()),"known prefix");
        must(w.publish([&](const mw::Grant&,uint32_t n){
          return n==bytes;},bytes),"known publish");
        charge(m,pre,bytes,g.capacity,w.counters().copiedFromTemporary,
               w.counters().fnvInputBytes);
        sink+=region[pre+bytes-1];
      });
    }else if(mode==Policy::PerCallV1){
      for(uint32_t i=0;i<count;++i){
        originalLockProxy(simulatedOriginalMutex,m,[&]{
          const uint32_t pre=m1::prefixBytes(1);
          mw::Grant g=originalGrant(region.data()+pre,baseSeq+i,
                                   ordinal+i,baseSeq+i+1);
          mw::Writer w{};
          must(w.begin(g),"scalar Begin");
          mc::Prepared item{};
          must(mc::prepare(data.calls[i],identity,auth,item)==
               mc::Result::FastEligible,"scalar source");
          must(mc::appendOriginalUid(w,uids[i],item),"scalar append");
          uint32_t bytes=0;must(w.seal(&bytes),"scalar seal");
          m1::Envelope e{};
          e.sessionNonce=g.sessionNonce;e.streamId=g.streamId;
          e.deviceEpoch=g.deviceEpoch;e.blockSequence=g.blockSequence;
          e.leaseId=g.leaseId;e.firstSequence=g.firstSequence;
          e.uidCount=1;e.blockBytes=bytes;
          must(m1::writePrefix(region.data(),uint32_t(region.size()),
                    e,&uids[i]),"scalar prefix");
          must(w.publish([&](const mw::Grant&,uint32_t n){
            return n==bytes;},bytes),"scalar publish");
          charge(m,pre,bytes,g.capacity,w.counters().copiedFromTemporary,
                 w.counters().fnvInputBytes);
          sink+=region[pre+bytes-1];
        });
      }
    }else{
      const bool singlePass=mode==Policy::SinglePass8 ||
                            mode==Policy::SinglePass16 ||
                            mode==Policy::SinglePass64;
      const uint32_t k=(mode==Policy::Incremental8 ||
                        mode==Policy::SinglePass8)?8u:
                       (mode==Policy::Incremental16 ||
                        mode==Policy::SinglePass16)?16u:64u;
      uint32_t first=0,block=0;
      while(first<count) {
        mi::Batch b{};
        ProxyOriginalCursor originalCursor{};
        originalCursor.nextOrdinal=ordinal+first;
        originalCursor.nextUid=uids[first];
        originalLockProxy(simulatedOriginalMutex,m,[&]{
          auto g=originalGrant(nullptr,baseSeq+block,ordinal+first,
                               baseSeq+block+1);
          originalQueueProxy.publications=g.blockSequence;
          originalQueueProxy.lease=g.leaseId;
          originalQueueProxy.owner=true;
          must(b.begin(region.data(),uint32_t(region.size()),
                       g,k,identity,true,originalQueueProxy.callbacks(),
                       simulatedNegotiation(identity,k)),
               "MUP2 begin with exclusive original FIFO frontier");
        });
        while(first<count){
          bool flush=false;
          originalLockProxy(simulatedOriginalMutex,m,[&]{
            if(singlePass){
              uint32_t originalUid=UINT32_MAX;
              const auto result=b.appendSourceCallAttested(
                data.calls[first],auth,identity,true,
                originalCursor.callbacks(),originalUid);
              if(result==mi::AppendResult::FlushBeforeNextUid){
                flush=true;return;
              }
              must(result==mi::AppendResult::Appended &&
                   originalUid==uids[first],
                   "single-pass source issuer/encode inside same old mutex");
            }else{
              const auto eligibility=b.eligible(data.calls[first],
                                                 auth,identity,true);
              if(eligibility==mi::AppendResult::FlushBeforeNextUid) {
                flush=true;return;
              }
              must(eligibility==mi::AppendResult::Appended,
                   "MUP2 original double source pre-UID check");
              must(b.append(data.calls[first],uids[first],auth,
                            identity,true)==mi::AppendResult::Appended,
                   "MUP2 original source value append");
            }
            ++first;
          });
          if(flush)break;
        }
        originalLockProxy(simulatedOriginalMutex,m,[&]{
          must(b.finalize([&](uint32_t, const mi::Envelope&){
             return true;},true),"MUP2 one original lease published");
          const auto& c=b.counters();
          charge(m,mi::prefixBytes(k),c.committedM100,
                 c.authorizedM100Capacity,c.sourceValueCopies,
                 c.hashInputBytes);
          sink+=region[mi::prefixBytes(k)+c.committedM100-1];
        });
        ++block;
      }
    }
    m.records+=count;
  }
  m.cycles=cpuClock()-beforeCPU;
  m.wall=wallClock()-beforeWall;
  must(m.records==m.draws*6 &&
       m.payloadCopies==m.draws*128 &&
       m.hashRead==m.draws*224,
       "exact original body bytes, FNV reads and records");
  return m;
}
static double perK(const Measurement& m){
  return 1000.*double(m.cycles)/double(m.draws);
}
static double median(std::vector<double> v){
  must(!v.empty(),"median");
  std::sort(v.begin(),v.end());
  const size_t n=v.size();
  return (v[(n-1)/2]+v[n/2])*0.5;
}
static void audit(unsigned draws,bool churn,unsigned iterations){
  // One original logical UID/typed record stream across all modes.
  // Ideal one-shot MUP1 assumes calls were already available, so it does
  // not include staging the game caller's expiring shader pointers.
  const Policy options[]={Policy::PerCallV1,Policy::Incremental8,
                           Policy::Incremental16,Policy::Incremental64,
                           Policy::SinglePass8,Policy::SinglePass16,
                           Policy::SinglePass64};
  std::vector<double> aa;
  for(int j=0;j<2;++j){
    const double a=perK(sample(Policy::KnownV1,draws,churn,iterations));
    const double b=perK(sample(Policy::KnownV1,draws,churn,iterations));
    aa.push_back((b/a-1.)*100.);
  }
  const double drift=std::max(std::fabs(aa[0]),std::fabs(aa[1]));
  for(const Policy option:options){
    sample(Policy::KnownV1,draws,churn,100); // independent warmup
    sample(option,draws,churn,100);
    std::vector<double> impacts,aTimes,bTimes;
    unsigned wins=0;
    Measurement structure{};
    for(int trial=0;trial<6;++trial){
      const auto a1=sample(Policy::KnownV1,draws,churn,iterations);
      const auto b1=sample(option,draws,churn,iterations);
      const auto b2=sample(option,draws,churn,iterations);
      const auto a2=sample(Policy::KnownV1,draws,churn,iterations);
      const double a=(perK(a1)+perK(a2))*.5;
      const double b=(perK(b1)+perK(b2))*.5;
      aTimes.push_back(a);bTimes.push_back(b);
      const double diff=(b/a-1.)*100.;
      impacts.push_back(diff);
      if(diff<0)++wins;
      structure=b1;
    }
    const double improvement=median(impacts);
    const bool candidate=wins>=5 &&
           improvement < -std::max(5.0,drift*2.0);
    const double bytesPerDraw=double(structure.committed)/structure.draws;
    const double reservedPerDraw=double(structure.reserved)/structure.draws;
    const double locksPerDraw=double(structure.mutexLocks)/structure.draws;
    const double pagesPerDraw=double(structure.nominalCreditPages4096)/
                              structure.draws;
    const double proxyWaitPerDraw=double(structure.waitNs)/
                                  structure.draws;
    std::printf("%u,%s,%s,%s,%.2f,%.2f,%+.3f,%.3f,%u,%s,"
      "%.2f,%.2f,%.3f,%.3f,%.2f\n",
      draws,churn?"churn":"static",policyName(option),cpuUnit,
      median(aTimes),median(bTimes),improvement,drift,wins,
      candidate?"candidate_only":"not_proven",
      bytesPerDraw,reservedPerDraw,locksPerDraw,pagesPerDraw,
      proxyWaitPerDraw);
  }
}
// Source-only genuine ABBA comparisons vs realistic per-call MUP1 and
// previous MUP2 three-lookups; the ideal pre-collected batch is separate.
static void directPaired(unsigned draws,bool churn,unsigned iterations){
  const std::array<Policy,3> next{{Policy::SinglePass8,
      Policy::SinglePass16,Policy::SinglePass64}};
  const std::array<Policy,3> previous{{Policy::Incremental8,
      Policy::Incremental16,Policy::Incremental64}};
  for(size_t k=0;k<next.size();++k){
    for(const Policy base:{Policy::PerCallV1,previous[k]}){
      const Policy candidate=next[k];
      sample(base,draws,churn,100);
      sample(candidate,draws,churn,100);
      std::vector<double> controls,effects;
      unsigned wins=0;
      for(int round=0;round<2;++round){
        const double a=perK(sample(base,draws,churn,iterations));
        const double b=perK(sample(base,draws,churn,iterations));
        controls.push_back((b/a-1.)*100.);
      }
      const double noise=std::max(std::fabs(controls[0]),
                                  std::fabs(controls[1]));
      for(int round=0;round<6;++round){
        const auto a1=sample(base,draws,churn,iterations);
        const auto b1=sample(candidate,draws,churn,iterations);
        const auto b2=sample(candidate,draws,churn,iterations);
        const auto a2=sample(base,draws,churn,iterations);
        const double a=(perK(a1)+perK(a2))*0.5;
        const double b=(perK(b1)+perK(b2))*0.5;
        const double delta=(b/a-1.)*100.;
        effects.push_back(delta);
        if(delta<0)++wins;
      }
      const double effect=median(effects);
      const bool gate=wins>=5 &&
        effect < -std::max(5.0,noise*2.0);
      std::printf("%u,%s,%s,%s,%+.3f,%.3f,%u,%s\n",
        draws,churn?"churn":"static",policyName(base),
        policyName(candidate),effect,noise,wins,
        gate?"isolated_candidate":"not_proven");
    }
  }
}
int main(int argc,char** argv){
  try {
    unsigned iterations=600;
    if(argc==2)iterations=unsigned(std::stoul(argv[1]));
    must(iterations>=100 && iterations<=3000,"iterations 100..3000");
    std::puts("M101_SOURCE_ONLY_POLICY_COST "
              "original_PSCS_mutex=NOT_MEASURED queue=MOCK "
              "game_CPU=UNKNOWN FPS=UNKNOWN");
    std::puts("draws,resource,mode,cpu_unit,ideal_known_v1_cpu_1k,"
              "mode_cpu_1k,mode_vs_ideal_pct,AA_max_noise_pct,"
              "wins_of_6,noise_gate,committed_bytes_per_draw,"
              "reserved_bytes_per_draw,synthetic_mutex_locks_per_draw,"
              "hypothetical_4096B_credit_pages_per_draw,"
              "uncontended_proxy_lock_acquire_wall_ns_per_draw");
    for(unsigned n:{1u,2u,4u,8u})for(bool churn:{false,true})
      audit(n,churn,iterations);
    std::puts("M101_PAIRWISE_ABBA_NOT_ORIGINAL_GAME");
    std::puts("draws,resource,baseline,onepass_candidate,"
              "median_candidate_vs_baseline_pct,AA_noise_pct,"
              "candidate_wins_of_6,isolated_source_gate");
    for(unsigned n:{1u,2u,4u,8u})for(bool churn:{false,true})
      directPaired(n,churn,iterations);
    std::printf("M101_POLICY_COST_DONE sink=%llu\n",
                static_cast<unsigned long long>(sink));
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M101_POLICY_COST_FAIL %s\n",e.what());return 1;
  }
}

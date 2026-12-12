// SPDX-License-Identifier: MIT
// S2 FR1: actual C++17 test of bounded no-allocation event transport and
// ordered, UID-preserving read-only observation. No x86 IPC/API changes.
#include "s2_client_capture_ring.h"
#include <atomic>
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <stdexcept>
#include <thread>
#include <vector>
#include <chrono>

static std::atomic<uint64_t> allocations{0};
// Count actual heap allocations. C49's consumer is deliberately excluded from
// the producer-only no-allocation proof (it may allocate off the game thread).
void* operator new(std::size_t n) {
  void* p=std::malloc(n?n:1);
  if(!p)throw std::bad_alloc();
  allocations.fetch_add(1,std::memory_order_relaxed);
  return p;
}
void* operator new[](std::size_t n) {
  void* p=std::malloc(n?n:1);
  if(!p)throw std::bad_alloc();
  allocations.fetch_add(1,std::memory_order_relaxed);
  return p;
}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete[](void* p) noexcept {std::free(p);}
void operator delete(void* p,std::size_t) noexcept {std::free(p);}
void operator delete[](void* p,std::size_t) noexcept {std::free(p);}

using namespace ldb_s2;
// Keep the default diagnostic allocation bounded for x86 virtual address
// space. This is a compile-time object, never an allocation per message.
static_assert(sizeof(CaptureRing<2048>)<=1024*1024,
              "S2 flight recorder consumes too much x86 VA");
static void check(bool good,const char* reason) {
  if(!good)throw std::runtime_error(reason);
}
static Record make(Op op,uint32_t uid,uint32_t first=0,uint32_t count=0,
                   uint32_t payload=0,uint32_t texture=0) {
  Record r{};
  r.op=op;r.uid=uid;r.device=42;r.start=first;r.count=count;
  r.payloadBytes=payload;r.resourceId=texture;r.resourceEpoch=9;
  r.wireMeasured=true;r.wireBytes=payload+16;
  r.hresultMeasured=true;r.observedHresult=0;
  return r;
}
static void exactReadbackAndNoProducerHeap() {
  CaptureRing<32> ring;
  PublicationAudit offline;
  ring.context(0xA1B2C3D4ull,111,4);
  const auto first=make(Op::VSFloat,UINT32_MAX-1,0,2,32);
  const auto second=make(Op::VSFloat,UINT32_MAX,0,2,32);
  auto third=make(Op::Texture,0,256,1,0,91);
  third.observedHresult=static_cast<int32_t>(0x8876086cu);
  third.hresultMeasured=true;
  const uint64_t before=allocations.load(std::memory_order_relaxed);
  check(ring.record(first),"S2 FR1 first push failed");
  check(ring.record(second),"S2 FR1 second push failed");
  check(ring.record(third),"S2 FR1 third push failed");
  check(ring.publishedBlock(148),"S2 FR1 original PSCS bytes lost");
  check(ring.sample(Cost::ClientSubmitCPU,320),"S2 FR1 timing lost");
  check(ring.force(ForceReason::Draw),"S2 FR1 forced cause lost");
  check(ring.barrier(Fence::StateBlock),"S2 FR1 local barrier lost");
  check(ring.failed(),"S2 FR1 original Client failed call lost");
  const uint64_t after=allocations.load(std::memory_order_relaxed);
  check(before==after,"S2 FR1 HOT PRODUCER ALLOCATED HEAP MEMORY");
  check(ring.concurrentStats().dropped==0,"S2 FR1 unexpected overflow");
  unsigned n=0,records=0;uint64_t seenSequence=0,seenBytes=0;
  const auto processed=ring.drainWith(offline,[&](const CaptureEvent& ev) {
    check(ev.sequence==seenSequence++,"S2 FR1 produced event ordering changed");
    check(ev.sessionTag==0xA1B2C3D4ull&&ev.frame==111&&ev.resetEpoch==4,
          "S2 FR1 context was truncated or changed");
    if(ev.kind==CaptureKind::Published) {
      if(records==0)check(ev.record.uid==UINT32_MAX-1&&
                          ev.record.payloadBytes==32,
                          "S2 FR1 first original setter changed");
      if(records==1)check(ev.record.uid==UINT32_MAX,
                          "S2 FR1 UID wrap original high record changed");
      if(records==2)check(ev.record.uid==0&&
                          ev.record.start==256&&
                          ev.record.resourceId==91&&
                          ev.record.resourceEpoch==9&&
                          ev.record.observedHresult==
                            static_cast<int32_t>(0x8876086cu)&&
                          ev.record.hresultMeasured,
                          "S2 FR1 optional real HRESULT/texture copy changed");
      ++records;
    }
    if(ev.kind==CaptureKind::PhysicalBlock)seenBytes+=ev.value;
  });
  check(processed==8&&n==0&&records==3&&seenBytes==148,
        "S2 FR1 real ordered delivery lost an event");
  auto snap=offline.snapshot();
  check(snap.actualPublished==3&&snap.uidGaps==0&&snap.failedAttempts==1,
        "S2 FR1 C49 observer saw altered original sequence");
  check(snap.physicalPublishedBlocks==1&&snap.physicalPublishedBytes==148&&
        snap.costs[size_t(Cost::ClientSubmitCPU)].samples==1&&
        snap.costs[size_t(Cost::ClientSubmitCPU)].totalNs==320,
        "S2 FR1 physical/cpu measurements changed in ring");
  auto stats=ring.concurrentStats();
  const auto exact=ring.exactSnapshot();
  check(exact.published==3&&exact.logicalBytes==64&&
        exact.measuredWireBytes==112&&exact.wireMeasured==3&&
        exact.wireUnknown==0&&exact.actualBlocks==1&&
        exact.actualBlockBytes==148&&exact.observedHresults==3&&
        exact.forced[size_t(ForceReason::Draw)]==1&&
        exact.costs[size_t(Cost::ClientSubmitCPU)].totalNs==320,
        "S2 FR1 independent exact hot-path original bytes, calls, wait cost");
  check(stats.accepted==8&&stats.dropped==0&&stats.backlog==0&&
        stats.highWater==8,"S2 FR1 accurate bounded ring counters");
  std::cout<<"S2_FR1_PRODUCER_ZERO_HEAP_UID_HRESULT_CONTEXT_PARITY_PASS\n";
}
static void failClosedOverflow() {
  CaptureRing<4> ring;
  PublicationAudit observer;
  ring.context(17,8,1);
  for(uint32_t i=0;i<4;++i) {
    check(ring.record(make(Op::Texture,i,0,1,0,88)),
          "S2 FR1 expected within-capacity publication rejected");
  }
  // The Client would still publish both of these original messages.
  // Only telemetry drops; producer never waits for its consumer.
  check(!ring.record(make(Op::Draw,4)) &&
        !ring.record(make(Op::Reset,5)),
        "S2 FR1 overflowing diagnostic must fail open for actual game");
  auto first=ring.concurrentStats();
  check(first.dropped==2&&first.accepted==4&&first.highWater==4,
        "S2 FR1 lost count or high-water accounting wrong");
  check(ring.drain(observer)==4,"S2 FR1 accepted records not drained");
  check(observer.snapshot().fences[size_t(Fence::Capacity)]>=1,
        "S2 FR1 lost Draw/Reset must conservatively fence candidates");
  check(ring.record(make(Op::Texture,6,0,1,0,99)),
        "S2 FR1 after overflow capacity not recovered");
  check(ring.drain(observer)==1,"S2 FR1 gap-following record not replayed");
  check(observer.snapshot().fences[size_t(Fence::Capacity)]>=2,
        "S2 FR1 resumed records after loss need a new fence");
  check(observer.snapshot().verifiedSafeToSuppress==0,
        "S2 FR1 lost records must never be considered safe to suppress");
  const auto now=ring.concurrentStats();
  const auto exact=ring.exactSnapshot();
  check(exact.published==7&&exact.op[size_t(Op::Texture)]==5&&
        exact.op[size_t(Op::Draw)]==1&&
        exact.op[size_t(Op::Reset)]==1&&
        exact.measuredWireBytes==112&&exact.wireMeasured==7,
        "S2 FR1 overflow must NOT erase exact Client counters or IPC bytes");
  check(now.dropped==2&&now.accepted==5&&now.backlog==0,
        "S2 FR1 drop count accidentally included original game commands");
  std::cout<<"S2_FR1_BOUNDED_OVERFLOW_NO_BLOCK_AND_FAIL_CLOSED_PASS\n";
}
static void exactOnlySourceCounters() {
  // Initial live Client measurement can avoid emitting ANY detailed event.
  // This also uses only two unused ring slots, so x86 VA remains tiny.
  static_assert(sizeof(CaptureRing<2,false>)<4096,
                "S2 source-only counters must remain compact");
  CaptureRing<2,false> ring;
  ring.context(812,87,3);
  constexpr uint32_t N=100000;
  const uint64_t allocationsBefore=allocations.load(std::memory_order_relaxed);
  uint64_t knownWireCount=0;
  for(uint32_t i=0;i<N;++i) {
    auto r=make(Op::Texture,i,0,1,0,17);
    r.wireMeasured=(i%7)!=0;
    if(r.wireMeasured)++knownWireCount;
    ring.originalApi(Op::Texture);
    // Model ten thousand *already eliminated* calls, distinct from the
    // 100,000 actual PSCS records that still require processing.
    if(i%10==0) {
      ring.originalApi(Op::Texture);
      ring.existingSkip(Op::Texture);
    }
    check(ring.record(r),"S2 exact-only must accept every original record");
    if(i%8==0)check(ring.sample(Cost::ClientSubmitCPU,40),
                    "S2 exact-only clock sample rejected");
    if(i%100==0)check(ring.publishedBlock(23),
                      "S2 exact-only physical IPC byte accounting rejected");
  }
  const uint64_t allocationsAfter=allocations.load(std::memory_order_relaxed);
  const auto exact=ring.exactSnapshot();
  const auto stats=ring.concurrentStats();
  PublicationAudit consumer;
  check(ring.drain(consumer)==0,"S2 exact-only must never process C49");
  check(exact.published==N && exact.op[size_t(Op::Texture)]==N &&
        exact.originalApiCalls==110000&&
        exact.existingClientSkipped==10000&&
        exact.originalByOp[size_t(Op::Texture)]==110000&&
        exact.existingSkippedByOp[size_t(Op::Texture)]==10000&&
        exact.originalByOp[size_t(Op::PSFloat)]==0 &&
        exact.measuredWireBytes==knownWireCount*16 &&
        exact.wireMeasured==knownWireCount &&
        exact.wireUnknown==N-knownWireCount &&
        exact.actualBlocks==1000&&exact.actualBlockBytes==23000 &&
        exact.costs[size_t(Cost::ClientSubmitCPU)].samples==12500 &&
        exact.costs[size_t(Cost::ClientSubmitCPU)].totalNs==500000,
        "S2 exact-only source totals not preserved without event capture");
  check(stats.accepted==0&&stats.dropped==0&&stats.backlog==0&&
        !stats.detailEnabled,
        "S2 exact-only must have no event queue or fictitious drops");
  check(allocationsBefore==allocationsAfter,
        "S2 exact-only 100k hot-path events allocated");
  check(consumer.snapshot().actualPublished==0,
        "S2 exact-only must not invent observed shader/texture overlaps");
  std::cout<<"S2_FR1_100000_EXACT_ONLY_NO_EVENT_NO_HEAP_PASS\\n";
}
static void originalApiMultipleThreads() {
  CaptureRing<2,false> ring;
  constexpr uint32_t N=30000;
  std::array<std::thread,4> apiThreads;
  for(uint32_t i=0;i<4;++i){
    apiThreads[i]=std::thread([&ring,i,N](){
      for(uint32_t n=0;n<N;++n){
        const Op kind=i&1?Op::Texture:Op::PSFloat;
        ring.originalApi(kind);
        if(n%6==0)ring.existingSkip(kind);
      }
    });
  }
  for(auto& worker:apiThreads)worker.join();
  const auto exact=ring.exactSnapshot();
  check(exact.originalApiCalls==4*N&&
        exact.existingClientSkipped==4*(N/6)&&
        exact.originalByOp[size_t(Op::Texture)]==2*N&&
        exact.originalByOp[size_t(Op::PSFloat)]==2*N&&
        exact.existingSkippedByOp[size_t(Op::Texture)]==2*(N/6)&&
        exact.existingSkippedByOp[size_t(Op::PSFloat)]==2*(N/6)&&
        exact.published==0&&
        ring.concurrentStats().accepted==0,
        "S2 FR2 concurrent raw-vs-local-dedup by API family counts incorrect");
  std::cout<<"S2_FR2_120000_MULTITHREAD_RAW_AND_DEDUP_ATOMIC_PASS\\n";
}
static void consumerExceptionAndShutdown() {
  CaptureRing<4> ring;
  PublicationAudit model;
  check(ring.record(make(Op::VSFloat,1,0,1,16)),
        "S2 FR1 first event absent");
  check(ring.record(make(Op::VSFloat,2,0,1,16)),
        "S2 FR1 second event absent");
  // The callback deliberately throws, as an OOM-heavy C49 consumer might.
  // The game-side producer must not crash or have to replay its UID.
  const auto processed=ring.drainWith(model,[&](const CaptureEvent& e){
    if(e.sequence==1)throw std::runtime_error("synthetic C49 allocation failure");
  });
  auto state=ring.concurrentStats();
  check(processed==2&&state.consumerFailures==1&&
        state.backlog==0&&
        model.snapshot().fences[size_t(Fence::Failed)]>=1,
        "S2 FR1 consumer exception must not unwind onto game Client");
  ring.close();
  check(ring.closed()&&ring.concurrentStats().closed,
        "S2 FR1 bounded telemetry shutdown not announced");
  check(!ring.record(make(Op::Draw,3)),
        "S2 FR1 closed diagnostic should reject later event");
  check(ring.concurrentStats().dropped==1,
        "S2 FR1 closed diagnostic refusal must be counted");
  check(ring.drain(model)==0&&
        model.snapshot().fences[size_t(Fence::Capacity)]>=1,
        "S2 FR1 closed last dropped event must invalidate candidates");
  std::cout<<"S2_FR1_CONSUMER_EXCEPTION_SAFE_CLOSE_AND_JOIN_CONTRACT_PASS\\n";
}
static void concurrentSingleWriterReader() {
  CaptureRing<256> ring;
  PublicationAudit analysis;
  constexpr unsigned N=80000;
  std::atomic<bool> producerFinished{false};
  uint64_t consumed=0,last=0,hash=14695981039346656037ull;
  bool have=false;
  std::thread reader([&] {
    for(;;) {
      const auto drained=ring.drainWith(analysis,[&](const CaptureEvent& e) {
        check(!have||e.sequence>last,
              "S2 FR1 concurrency reordered/doubled an event");
        check(e.kind==CaptureKind::Published &&
              e.record.uid==static_cast<uint32_t>(e.sequence) &&
              e.record.device==42 &&
              e.record.resourceEpoch==9,
              "S2 FR1 SPSC event tore or mutated original x86 fields");
        have=true;last=e.sequence;
        hash=(hash^e.record.uid)*1099511628211ull;
        ++consumed;
      },64);
      if(producerFinished.load(std::memory_order_acquire) &&
         ring.concurrentStats().backlog==0) {
        ring.drain(analysis);
        break;
      }
      if(!drained)std::this_thread::yield();
    }
  });
  const uint64_t before=allocations.load(std::memory_order_relaxed);
  for(uint32_t i=0;i<N;++i) {
    const auto r=make(Op::Texture,i,0,1,0,7);
    (void)ring.record(r); // failed *telemetry* only, original UID untouched
  }
  const uint64_t after=allocations.load(std::memory_order_relaxed);
  producerFinished.store(true,std::memory_order_release);
  reader.join();
  // Another thread may allocate inside C49, so global new measurements here
  // cannot prove zero Client allocations. The deterministic single-threaded
  // test above is the producer-only allocation proof.
  (void)before;(void)after;(void)hash;
  const auto s=ring.concurrentStats();
  const auto exact=ring.exactSnapshot();
  check(exact.published==N&&
        exact.op[size_t(Op::Texture)]==N&&
        exact.wireMeasured==N&&exact.wireUnknown==0,
        "S2 FR1 original successful publication counts must survive ring loss");
  check(s.accepted+s.dropped==N &&
        consumed==s.accepted&&
        s.backlog==0&&s.highWater<=s.capacity,
        "S2 FR1 80k producer/consumer acceptance+loss accounting broken");
  check(s.dropped==0 || analysis.snapshot().fences[size_t(Fence::Capacity)]>0,
        "S2 FR1 concurrent telemetry loss lacked fail-closed marker");
  check(analysis.snapshot().verifiedSafeToSuppress==0,
        "S2 FR1 must not infer safe command deletion from samples");
  std::cout<<"S2_FR1_80000_SPSC_CORRECT_ORDER_ACCEPTED_"
           <<s.accepted<<"_DROPPED_"<<s.dropped<<"_PASS\n";
}
int main(){
  try{
    exactReadbackAndNoProducerHeap();
    failClosedOverflow();
    exactOnlySourceCounters();
    originalApiMultipleThreads();
    consumerExceptionAndShutdown();
    concurrentSingleWriterReader();
    std::cout<<"S2_FR1_CLIENT_FIXED_CAPACITY_FLIGHT_RECORDER_PASS\n";
  }catch(const std::exception& e){
    std::cerr<<"S2_FR1_FAILURE "<<e.what()<<"\n";return 1;
  }
}

// SPDX-License-Identifier: MIT
// Real x64 native M102 registry integration/adversarial fixture.
#include "m102_registry.h"
#include "m102_verified_device.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <vector>
using namespace ldb_m102;
using ldb_m100::Opcode;
using ldb_m100::DecodedBatch;
using ldb_m100::Delivery;
using ldb_m100::BlockHeader;
struct FakeCom {std::atomic<int> refs{1};int tag;};
static void add(void* p) noexcept {++static_cast<FakeCom*>(p)->refs;}
static void drop(void* p) noexcept {--static_cast<FakeCom*>(p)->refs;}
static Refs refs{add,drop};
static Token tok(uint32_t slot,uint32_t gen,uint32_t epoch,Kind k){
 Token t{}; t.slot=slot;t.generation=gen;t.deviceEpoch=epoch;
 t.kind=uint16_t(k);return t;
}
static void eqImpl(Status a,Status b,int line){if(a!=b){std::printf("M102_STATUS_FAIL line=%d actual=%u expected=%u\n",line,unsigned(a),unsigned(b));std::abort();}}
#define eq(a,b) eqImpl((a),(b),__LINE__)
static std::vector<uint8_t> readHex(const std::string& path){
 std::ifstream in(path); assert(in.good());
 std::string s((std::istreambuf_iterator<char>(in)),{});
 std::vector<uint8_t> v;int hi=-1;
 for(char c:s){int digit=-1;
  if(c>='0'&&c<='9')digit=c-'0';
  else if(c>='a'&&c<='f')digit=c-'a'+10;
  else if(c>='A'&&c<='F')digit=c-'A'+10;
  else continue;
  if(hi<0)hi=digit;else{v.push_back(uint8_t(hi*16+digit));hi=-1;}
 }
 assert(hi<0);return v;
}
static void golden(const std::string& path){
 auto bytes=readHex(path);assert(bytes.size()==304);
 BlockHeader h{};std::memcpy(&h,bytes.data(),sizeof(h));
 assert(h.magic==ldb_m100::Magic && h.deviceEpoch==2 && h.recordCount==6);
 DecodedBatch d{};
 eq(Status::Ok,Status::Ok);
 assert(ldb_m100::decodeOnce(bytes.data(),bytes.size(),h,d)==Delivery::Accepted);
 assert(d.count==6);
 FakeCom vb{{1},7},ib{{1},8},tex{{1},9};
 {
  Registry reg(2,refs);
  const Token handles[]={
   tok(7,3,2,Kind::VertexBuffer),tok(8,2,2,Kind::IndexBuffer),
   tok(9,5,2,Kind::Texture2D)};
  assert(reg.registerExact(handles[0],&vb)==Status::Ok);
  assert(reg.registerExact(handles[1],&ib)==Status::Ok);
  assert(reg.registerExact(handles[2],&tex)==Status::Ok);
  assert(vb.refs==2 && ib.refs==2 && tex.refs==2);
  std::vector<Pin> pins;
  for(unsigned i=0;i<3;++i){
   assert(d.records[i].opcode==Opcode(i+1));
   Token token{};std::memcpy(&token,d.records[i].payload,sizeof(token));
   Pin pin;eq(reg.acquire(token,pin),Status::Ok);
   assert(pin.get()!=nullptr);
   pins.push_back(std::move(pin));
  }
  // Host resource death while DXVK still borrows the decoded batch:
  // acquired objects must survive; new lookups must fail.
  eq(reg.unregisterExact(handles[0]),Status::Ok);
  Pin refused;
  eq(reg.acquire(handles[0],refused),Status::NotFound);
  assert(pins[0].get()==&vb && vb.refs==2);
  eq(reg.reset(3),Status::Busy);assert(reg.epoch()==2);
  pins.clear(); assert(vb.refs==1);
  eq(reg.reset(3),Status::Ok); assert(ib.refs==1 && tex.refs==1);
  eq(reg.acquire(handles[1],refused),Status::WrongEpoch);
 }
 assert(vb.refs==1 && ib.refs==1 && tex.refs==1);
}
static void lifetime(){
 FakeCom vb{{1},1},newvb{{1},2},ib{{1},3};
 Registry reg(2,refs,10);
 auto a=tok(7,3,2,Kind::VertexBuffer);
 auto b=tok(7,4,2,Kind::VertexBuffer);
 auto wrong=tok(7,3,2,Kind::IndexBuffer);
 eq(reg.registerExact(a,&vb),Status::Ok);
 Pin held;eq(reg.acquire(a,held),Status::Ok);
 eq(reg.acquire(wrong,held),Status::WrongKind); // releases first pin
 eq(reg.acquire(a,held),Status::Ok);
 eq(reg.registerExact(b,&newvb),Status::Ok);
 assert(vb.refs==2 && newvb.refs==2);
 Pin old;eq(reg.acquire(a,old),Status::StaleGeneration);
 assert(held.get()==&vb);
 eq(reg.acquire(b,old),Status::Ok);
 eq(reg.unregisterExact(a),Status::StaleGeneration);
 eq(reg.unregisterExact(b),Status::Ok);
 assert(old.get()==&newvb && newvb.refs==2);
 eq(reg.reset(3),Status::Busy);
 held.release();assert(vb.refs==1);
 old.release();assert(newvb.refs==1);
 eq(reg.reset(3),Status::Ok);
 eq(reg.registerExact(a,&vb),Status::WrongEpoch);
 auto c=tok(7,1,3,Kind::VertexBuffer);
 eq(reg.registerExact(c,&vb),Status::Ok);
 eq(reg.acquire(c,held),Status::Ok);
 reg.deviceLost();
 assert(vb.refs==2 && held.get()==&vb);
 eq(reg.acquire(c,old),Status::DeviceLost);
 eq(reg.reset(4),Status::Busy);
 held.release();assert(vb.refs==1);
 eq(reg.reset(4),Status::Ok);
 assert(reg.epoch()==4);
 auto maxGen=tok(8,UINT32_MAX,4,Kind::IndexBuffer);
 eq(reg.registerExact(maxGen,&ib),Status::Ok);
 auto wrapped=tok(8,1,4,Kind::IndexBuffer);
 eq(reg.registerExact(wrapped,&ib),Status::EpochExhausted);
 eq(reg.unregisterExact(maxGen),Status::Ok);
 eq(reg.registerExact(wrapped,&ib),Status::EpochExhausted);
 auto s=reg.counters();
 assert(s.outstandingPins==0 && s.releases==4 && s.resetBusy==2);
 reg.shutdown();
 eq(reg.registerExact(tok(10,1,4,Kind::VertexBuffer),&vb),Status::Closed);
 assert(ib.refs==1 && vb.refs==1 && newvb.refs==1);
}
static void tearDownPinAfterRegistry(){
 FakeCom obj{{1},8};
 Pin pin;
 {
  Registry reg(2,refs);
  auto t=tok(7,1,2,Kind::VertexBuffer);
  eq(reg.registerExact(t,&obj),Status::Ok);
  eq(reg.acquire(t,pin),Status::Ok);
 }
 assert(pin.get()==&obj && obj.refs==2);
 pin.release();assert(obj.refs==1);
}
static void loadCost(){
 FakeCom obj{{1},1};
 Registry reg(2,refs);
 constexpr uint32_t N=20000;
 uint64_t regNs=0,lookupNs=0,releaseNs=0,destroyNs=0;
 const auto time=[]{return std::chrono::steady_clock::now();};
 const auto ns=[](auto a,auto b){
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count());
 };
 for(uint32_t i=1;i<=N;++i){
  auto t=tok(1,i,2,Kind::VertexBuffer);
  const auto a=time();
  eq(reg.registerExact(t,&obj),Status::Ok);
  const auto b=time();
  Pin p;eq(reg.acquire(t,p),Status::Ok);
  assert(p.get()==&obj);
  const auto c=time();
  p.release();
  const auto d=time();
  eq(reg.unregisterExact(t),Status::Ok);
  const auto e=time();
  regNs+=ns(a,b);lookupNs+=ns(b,c);
  releaseNs+=ns(c,d);destroyNs+=ns(d,e);
 }
 assert(reg.counters().outstandingPins==0 && obj.refs==1);
 std::printf("M102_OFFLINE_CHURN sample_loops=%u register_ns=%.2f acquire_ns=%.2f pin_release_ns=%.2f unregister_ns=%.2f [clock overhead included; NOT game]\n",
             N,double(regNs)/N,double(lookupNs)/N,
             double(releaseNs)/N,double(destroyNs)/N);
}
static void concurrentBinding(){
 FakeCom vbA{{1},1},vbB{{1},2};
 Registry reg(2,refs);
 constexpr uint32_t N=2000;
 std::atomic<uint32_t> published{0};
 std::thread reader([&]{
  for(uint32_t i=0;i<N*3;++i){
   uint32_t gen=published.load(std::memory_order_acquire);
   if(!gen)continue;
   Pin p;Status st=reg.acquire(tok(13,gen,2,Kind::VertexBuffer),p);
   if(st==Status::Ok){
     assert(p.get()==&vbA || p.get()==&vbB);
   }else assert(st==Status::StaleGeneration || st==Status::NotFound);
  }
 });
 for(uint32_t i=1;i<=N;++i){
  eq(reg.registerExact(tok(13,i,2,Kind::VertexBuffer),
      i&1 ? static_cast<void*>(&vbA):static_cast<void*>(&vbB)),Status::Ok);
  published.store(i,std::memory_order_release);
 }
 reader.join();
 eq(reg.unregisterExact(tok(13,N,2,Kind::VertexBuffer)),Status::Ok);
 assert(reg.counters().outstandingPins==0);
 assert(vbA.refs==1 && vbB.refs==1);
}

static bool staticIdentity(void* ctx,const Token& t,void* raw,
                           const HostDeviceIdentity& key) noexcept {
  ++*static_cast<unsigned*>(ctx);
  const auto* com=static_cast<const FakeCom*>(raw);
  return key.hostDeviceId==0x44ULL && key.streamId==3 &&
         com->tag==int(t.kind);
}
static bool dynamicIdentity(void* ctx,const HostDeviceIdentity&) noexcept {
  return *static_cast<bool*>(ctx);
}
static void verifiedIdentity(){
  HostDeviceIdentity dev{0xabcULL,3,2,0x44ULL};
  HostDeviceIdentity other{0xabcULL,4,2,0x55ULL};
  VerifiedDeviceRegistry reg(dev,refs);
  FakeCom vb{{1},1},wrongType{{1},3},vb2{{1},1};
  const Token base=tok(7,3,2,Kind::VertexBuffer);
  const Token replacement=tok(7,4,2,Kind::VertexBuffer);
  unsigned staticQueries=0;
  eq(reg.registerVerified(other,base,&vb,staticIdentity,&staticQueries),Status::Refusal);
  assert(staticQueries==0);
  eq(reg.registerVerified(dev,base,&wrongType,staticIdentity,&staticQueries),Status::WrongKind);
  assert(wrongType.refs==1 && staticQueries==1);
  // Unverified/unchecked registration is impossible through this wrapper.
  eq(reg.registerVerified(dev,base,&vb,nullptr,&staticQueries),Status::Refusal);
  eq(reg.registerVerified(dev,base,&vb,staticIdentity,&staticQueries),Status::Ok);
  assert(vb.refs==2 && staticQueries==2);
  bool ready=true;
  Pin pin;
  for(unsigned i=0;i<20;++i){
    eq(reg.acquire(dev,base,pin,dynamicIdentity,&ready),Status::Ok);
    assert(pin.get()==&vb);
    pin.release();
  }
  // Static QI/GetDevice/class is once at Create, NOT once per Draw.
  assert(staticQueries==2);
  assert(reg.counters().registrationChecks==2);
  assert(reg.counters().dynamicChecks==20);
  eq(reg.acquire(other,base,pin,dynamicIdentity,&ready),Status::Refusal);
  ready=false;
  eq(reg.acquire(dev,base,pin,dynamicIdentity,&ready),Status::DeviceLost);
  ready=true;
  eq(reg.acquire(dev,base,pin,dynamicIdentity,&ready),Status::Ok);
  eq(reg.registerVerified(dev,replacement,&vb2,staticIdentity,&staticQueries),Status::Ok);
  assert(staticQueries==3);
  assert(pin.get()==&vb && vb.refs==2);
  Pin stale;
  eq(reg.acquire(dev,base,stale,dynamicIdentity,&ready),Status::StaleGeneration);
  eq(reg.acquire(dev,replacement,stale,dynamicIdentity,&ready),Status::Ok);
  HostDeviceIdentity nextBad{0xabcULL,3,3,0x55ULL};
  eq(reg.reset(dev,nextBad),Status::Refusal);
  HostDeviceIdentity next{0xabcULL,3,3,0x44ULL};
  eq(reg.reset(dev,next),Status::Busy);
  pin.release();stale.release();
  eq(reg.reset(dev,next),Status::Ok);
  assert(vb.refs==1 && vb2.refs==1);
  eq(reg.acquire(dev,base,pin,dynamicIdentity,&ready),Status::Refusal);
  reg.deviceLost();
  eq(reg.acquire(next,tok(7,1,3,Kind::VertexBuffer),pin),
     Status::DeviceLost);
  reg.shutdown();
  auto c=reg.registryCounters();
  assert(c.outstandingPins==0);
  assert(c.pins==22);
  assert(c.releases==22);
}

static void verifiedCost() {
  constexpr uint32_t Reads=15000, Churn=3000;
  using Clock=std::chrono::steady_clock;
  auto ns=[](Clock::time_point a,Clock::time_point b){
    return std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count();
  };
  HostDeviceIdentity dev{0xabcULL,3,2,0x44ULL};
  FakeCom obj{{1},1};
  unsigned verifierCalls=0;
  Registry control(2,refs);
  VerifiedDeviceRegistry verified(dev,refs);
  eq(control.registerExact(tok(11,1,2,Kind::VertexBuffer),&obj),Status::Ok);
  eq(verified.registerVerified(dev,tok(11,1,2,Kind::VertexBuffer),
     &obj,staticIdentity,&verifierCalls),Status::Ok);
  auto a=Clock::now();
  for(uint32_t i=0;i<Reads;++i){
    Pin pin;eq(control.acquire(tok(11,1,2,Kind::VertexBuffer),pin),Status::Ok);
    pin.release();
  }
  auto b=Clock::now();
  for(uint32_t i=0;i<Reads;++i){
    Pin pin;eq(verified.acquire(dev,tok(11,1,2,Kind::VertexBuffer),pin),Status::Ok);
    pin.release();
  }
  auto c=Clock::now();
  assert(verifierCalls==1);
  for(uint32_t i=2;i<Churn+2;++i){
    auto token=tok(11,i,2,Kind::VertexBuffer);
    eq(control.registerExact(token,&obj),Status::Ok);
    Pin pin;eq(control.acquire(token,pin),Status::Ok);pin.release();
  }
  auto d=Clock::now();
  for(uint32_t i=2;i<Churn+2;++i){
    auto token=tok(11,i,2,Kind::VertexBuffer);
    eq(verified.registerVerified(dev,token,&obj,staticIdentity,&verifierCalls),Status::Ok);
    Pin pin;eq(verified.acquire(dev,token,pin),Status::Ok);pin.release();
  }
  auto e=Clock::now();
  assert(verifierCalls==Churn+1);
  eq(control.unregisterExact(tok(11,Churn+1,2,Kind::VertexBuffer)),Status::Ok);
  eq(verified.retire(dev,tok(11,Churn+1,2,Kind::VertexBuffer)),Status::Ok);
  assert(obj.refs==1);
  std::printf("M102_VERIFIED_CPU_ONLY control_stable_ns=%.2f verified_stable_ns=%.2f control_churn_ns=%.2f verified_churn_ns=%.2f static_checks=%u stable_resolves=%u churn_replacements=%u (unpaired fixture wall; no game inference)\\n",
         double(ns(a,b))/Reads,double(ns(b,c))/Reads,
         double(ns(c,d))/Churn,double(ns(d,e))/Churn,
         verifierCalls,Reads,Churn);
}


// A callback can execute real driver COM destruction and take an arbitrarily
// long time. Reset must stay Busy until that Release has ACTUALLY returned,
// not merely until the Pin's counter was decremented.
struct BlockingCom {
 std::atomic<int> refs{1};
 std::mutex mutex;
 std::condition_variable cv;
 bool armed=false,entered=false,resume=false;
 void arm() {
   std::lock_guard<std::mutex> lock(mutex);
   armed=true;entered=false;resume=false;
 }
 void awaitRelease() {
   std::unique_lock<std::mutex> lock(mutex);
   assert(cv.wait_for(lock,std::chrono::seconds(10),[&]{return entered;}));
 }
 void unblock() {
   std::lock_guard<std::mutex> lock(mutex);
   resume=true;cv.notify_all();
 }
};
static void blockingAdd(void* p) noexcept {
 static_cast<BlockingCom*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
static void blockingDrop(void* p) noexcept {
 auto* o=static_cast<BlockingCom*>(p);
 const int prior=o->refs.fetch_sub(1,std::memory_order_acq_rel);
 assert(prior>=2);
 std::unique_lock<std::mutex> lock(o->mutex);
 if(o->armed){
   o->entered=true;o->cv.notify_all();
   o->cv.wait(lock,[&]{return o->resume;});
 }
}
static void nativeReleaseBarrier() {
 Refs callbacks{blockingAdd,blockingDrop};
 const auto first=tok(17,1,2,Kind::VertexBuffer);
 const auto newer=tok(17,2,2,Kind::VertexBuffer);
 std::puts("M102_RELEASE_BARRIER_BEGIN unregister");
 // 1: Unregister's own Host-held COM reference is releasing.
 {
   BlockingCom o;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&o),Status::Ok);
   o.arm();
   std::thread worker([&]{eq(reg.unregisterExact(first),Status::Ok);});
   o.awaitRelease();
   eq(reg.reset(3),Status::Busy);assert(reg.epoch()==2);
   o.unblock();worker.join();
   eq(reg.reset(3),Status::Ok);assert(o.refs==1);
 }
 std::puts("M102_RELEASE_BARRIER_BEGIN pin");
 // 2: A CPU Pin is dropping the actual last COM owner while Host already
 // unregistered the slot. The outstanding Pin stays counted until callback
 // completion, not merely until Pin::release begins.
 {
   BlockingCom o;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&o),Status::Ok);
   Pin held;eq(reg.acquire(first,held),Status::Ok);
   eq(reg.unregisterExact(first),Status::Ok);
   o.arm();
   std::thread worker([&]{held.release();});
   o.awaitRelease();
   eq(reg.reset(3),Status::Busy);assert(reg.counters().outstandingPins==1);
   o.unblock();worker.join();
   eq(reg.reset(3),Status::Ok);
   assert(reg.counters().pins==reg.counters().releases && o.refs==1);
 }
 std::puts("M102_RELEASE_BARRIER_BEGIN replacement");
 // 3: A generation replacement cannot be followed by Reset until the
 // retired generation's native COM Release has returned.
 {
   BlockingCom old;
   BlockingCom fresh;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&old),Status::Ok);
   old.arm();
   std::thread worker([&]{eq(reg.registerExact(newer,&fresh),Status::Ok);});
   old.awaitRelease();
   eq(reg.reset(3),Status::Busy);assert(reg.epoch()==2);
   old.unblock();worker.join();
   eq(reg.reset(3),Status::Ok);
   assert(old.refs==1 && fresh.refs==1);
 }
 std::puts("M102_RELEASE_BARRIER_BEGIN device_lost");
 // 4: Device-lost retirement can release COM outside State mutex while
 // concurrent Reset attempts to recover; recovery must wait for completion.
 {
   BlockingCom o;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&o),Status::Ok);
   o.arm();
   std::thread worker([&]{reg.deviceLost();});
   o.awaitRelease();
   eq(reg.reset(3),Status::Busy);
   o.unblock();worker.join();
   eq(reg.reset(3),Status::Ok);assert(o.refs==1);
 }
 std::puts("M102_RELEASE_BARRIER_BEGIN reset");
 // 5: A Reset itself cannot permit new-epoch registration or another Reset
 // until previous epoch's native COM destructor callback has completed.
 {
   BlockingCom old;
   BlockingCom fresh;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&old),Status::Ok);
   old.arm();
   std::thread worker([&]{eq(reg.reset(3),Status::Ok);});
   old.awaitRelease();
   eq(reg.reset(4),Status::Busy);
   eq(reg.registerExact(tok(19,1,3,Kind::VertexBuffer),&fresh),Status::Busy);
   Pin no;
   eq(reg.acquire(first,no),Status::Busy);
   old.unblock();worker.join();
   assert(reg.epoch()==3);
   eq(reg.registerExact(tok(19,1,3,Kind::VertexBuffer),&fresh),Status::Ok);
   eq(reg.unregisterExact(tok(19,1,3,Kind::VertexBuffer)),Status::Ok);
   assert(old.refs==1 && fresh.refs==1);
 }
 // 6: Even when a Reset has already begun, a NEW device-loss event must
 // win. The reset cannot silently clear a loss observed mid-COM-destructor.
 std::puts("M102_RELEASE_BARRIER_BEGIN concurrent_new_loss");
 {
   BlockingCom old;
   Registry reg(2,callbacks);
   eq(reg.registerExact(first,&old),Status::Ok);
   old.arm();
   std::atomic<Status> result{Status::Refusal};
   std::thread worker([&]{result.store(reg.reset(3),std::memory_order_release);});
   old.awaitRelease();
   reg.deviceLost(); // second thread: a NEW loss during Reset
   old.unblock();worker.join();
   eq(result.load(std::memory_order_acquire),Status::DeviceLost);
   assert(reg.epoch()==2 && old.refs==1);
   eq(reg.reset(3),Status::Ok); // subsequent explicit recovery is allowed
 }
 std::puts("M102_NATIVE_RELEASE_RESET_BARRIER_PASS unregister=1 pin=1 replacement=1 lost=1 reset_transition=1 concurrent_new_loss=1 com_callbacks_outside_mutex=1");
}

int main(int argc,char** argv){
 std::setvbuf(stdout,nullptr,_IONBF,0);
 if(argc!=2)return 2;
 std::puts("M102_PHASE golden");golden(argv[1]);
 std::puts("M102_PHASE lifetime");lifetime();
 std::puts("M102_PHASE after_registry");tearDownPinAfterRegistry();
 std::puts("M102_PHASE cost");loadCost();
 std::puts("M102_PHASE concurrent");concurrentBinding();
 std::puts("M102_PHASE verified_identity");verifiedIdentity();
 std::puts("M102_PHASE verified_cost");verifiedCost();
 std::puts("M102_PHASE release_barrier");nativeReleaseBarrier();
 std::puts("M102_GOLDEN_REAL_BINDING_AND_LIFETIME_PASS");
 return 0;
}

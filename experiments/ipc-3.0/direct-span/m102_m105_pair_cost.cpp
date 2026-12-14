// SPDX-License-Identifier: MIT
// S3 resource identity+Pin cost A/B under exact original M105 Host ResourceApi.
// Completely synthetic x64-native CPU fixture. No DXVK, original game CPU or GPU.
#include "m105_m102_registry_adapter.h" // pinned M-owned original control
#include "m102_m105_verified_adapter.h"   // S3 opt-in checked alternative
#include <atomic>
#include <array>
#include <chrono>
#include <cstdio>
#include <stdexcept>
#include <thread>
#include <vector>
using namespace ldb_m102;
using namespace ldb_m105;
using Clock=std::chrono::steady_clock;
using Ns=std::chrono::nanoseconds;
struct Dummy {
  std::atomic<int> refs{1};
  uint16_t kind=uint16_t(Kind::VertexBuffer);
};
static void add(void* p) noexcept {++static_cast<Dummy*>(p)->refs;}
static void drop(void* p) noexcept {--static_cast<Dummy*>(p)->refs;}
static bool check(void* ctx,const Token& t,void* object,
                  const HostDeviceIdentity& d) noexcept {
  ++*static_cast<std::atomic<uint64_t>*>(ctx);
  return object&&static_cast<Dummy*>(object)->kind==t.kind &&
     d.hostDeviceId==999 && d.deviceEpoch==2 && d.streamId==3;
}
static bool dynamic(void* ctx,const HostDeviceIdentity&) noexcept {
  return static_cast<std::atomic<bool>*>(ctx)->load(std::memory_order_acquire);
}
static void ok(bool v){if(!v)throw std::runtime_error("M102 A/B callback refusal");}
static Token tok(uint32_t generation) {
  return {7,generation,2,uint16_t(Kind::VertexBuffer),0};
}
static uint64_t elapsed(Clock::time_point a,Clock::time_point b) {
  return uint64_t(std::chrono::duration_cast<Ns>(b-a).count());
}
struct Ops {
  uint64_t registerNs=0,lookupNs=0,releaseNs=0,retireNs=0;
};
struct Group {
  ResourceApi api{};
  DeviceKey key{};
  Dummy* resource=nullptr;
  uint32_t generation=2;
  bool checked=false;
  void registerStable(){
    ok(api.onRegister(api.context,key,tok(1),resource));
  }
  void retireStable() {
    ok(api.onRetire(api.context,key,tok(1)));
  }
  uint64_t stable(uint32_t samples) {
    const auto start=Clock::now();
    for(uint32_t i=0;i<samples;++i){
      PinnedResource pin{};
      ok(api.resolveAndPin(api.context,key,tok(1),&pin));
      ok(pin.hostLocalObject==resource && pin.referenceCookie!=0);
      api.releasePin(api.context,key,&pin);
      ok(pin.referenceCookie==0);
    }
    return elapsed(start,Clock::now());
  }
  Ops churn(uint32_t samples) {
    Ops out;
    for(uint32_t i=0;i<samples;++i){
      auto token=tok(generation++);
      auto a=Clock::now();
      ok(api.onRegister(api.context,key,token,resource));
      auto b=Clock::now();
      PinnedResource pin{};
      ok(api.resolveAndPin(api.context,key,token,&pin));
      auto c=Clock::now();
      api.releasePin(api.context,key,&pin);
      auto d=Clock::now();
      ok(api.onRetire(api.context,key,token));
      auto e=Clock::now();
      out.registerNs+=elapsed(a,b);out.lookupNs+=elapsed(b,c);
      out.releaseNs+=elapsed(c,d);out.retireNs+=elapsed(d,e);
    }
    return out;
  }
};
int main() {
  try{
    constexpr uint32_t STABLE=10000;
    constexpr uint32_t CHURN=1500;
    const DeviceKey device{1234,3,2,999};
    Dummy object{};
    Registry control(2,{add,drop});
    M102DeviceBinding original{};
    original.identity=device;original.original=&control;
    VerifiedDeviceRegistry verified(fromM105(device),{add,drop});
    std::atomic<uint64_t> attests{0};
    std::atomic<bool> ready{true};
    M105VerifiedBinding checked{};
    checked.identity=device;checked.verified=&verified;
    checked.staticVerifier=&check;checked.staticContext=&attests;
    checked.dynamicVerifier=&dynamic;checked.dynamicContext=&ready;
    Group A{m102ResourceApi(&original),device,&object,2,false};
    Group B{m105VerifiedResourceApi(&checked),device,&object,2,true};
    A.registerStable();B.registerStable();
    ok(object.refs==3 && attests==1);
    // Same source and matching device, one external fake COM owner.
    const Group* order[4]={};
    uint32_t measuredPairs=0;
    for(int pair=0;pair<6;++pair){
      const bool flip=pair%2!=0;
      order[0]=flip?&B:&A;order[1]=flip?&A:&B;
      order[2]=order[1];order[3]=order[0];
      uint64_t a[2]={},bb[2]={};
      int na=0,nb=0;
      for(int pos=0;pos<4;++pos){
        // Our groups are intentionally stable for the repeated queries.
        Group& g=order[pos]==&A?A:B;
        const uint64_t ns=g.stable(STABLE);
        if(g.checked)bb[nb++]=ns;else a[na++]=ns;
      }
      ok(na==2&&nb==2);
      std::printf("M102_M105_STABLE_ABBA pair=%d order=%s "
                  "A_original_ns_op=%.3f,%.3f B_verified_ns_op=%.3f,%.3f "
                  "samples_each=%u qpc_wall_only=1\n",
                  pair,flip?"BAAB":"ABBA",
                  double(a[0])/STABLE,double(a[1])/STABLE,
                  double(bb[0])/STABLE,double(bb[1])/STABLE,STABLE);
      ++measuredPairs;
    }
    A.retireStable();B.retireStable();
    // Do not hide alloc+COM static checking when resources churn.
    for(int pair=0;pair<6;++pair){
      const bool flip=pair%2!=0;
      order[0]=flip?&B:&A;order[1]=flip?&A:&B;
      order[2]=order[1];order[3]=order[0];
      for(int pos=0;pos<4;++pos){
        Group& g=order[pos]==&A?A:B;
        Ops o=g.churn(CHURN);
        std::printf("M102_M105_CHURN_ABBA pair=%d order=%s arm=%s "
                    "register_ns=%.3f acquire_ns=%.3f pin_release_ns=%.3f "
                    "retire_ns=%.3f source_events=%u qpc_wall_only=1\n",
                    pair,flip?"BAAB":"ABBA",g.checked?"B_checked":"A_original",
                    double(o.registerNs)/CHURN,double(o.lookupNs)/CHURN,
                    double(o.releaseNs)/CHURN,double(o.retireNs)/CHURN,CHURN);
      }
    }
    ok(attests==1+6*2*CHURN);
    ok(verified.registryCounters().outstandingPins==0);
    ok(control.counters().outstandingPins==0);
    ok(object.refs==1);

    // Stress checked Host-local cookie lifetime; no duplicate, lost pin or
    // data race when multiple consumers independently acquire same live slot.
    const Token current=tok(B.generation);
    ok(B.api.onRegister(B.api.context,device,current,&object));
    std::atomic<uint32_t> failures{0};
    std::vector<std::thread> threads;
    for(int t=0;t<4;++t)threads.emplace_back([&]{
      for(int i=0;i<2000;++i){
        PinnedResource pin{};
        if(!B.api.resolveAndPin(B.api.context,device,current,&pin) ||
           pin.hostLocalObject!=&object) {++failures;continue;}
        B.api.releasePin(B.api.context,device,&pin);
        if(pin.referenceCookie!=0)++failures;
      }
    });
    for(auto& t:threads)t.join();
    ok(failures==0 && checked.quiescent());
    ok(verified.registryCounters().outstandingPins==0);
    ok(B.api.onRetire(B.api.context,device,current));
    ok(object.refs==1);
    std::printf("M102_M105_ORIGINAL_VS_CHECKED_NATIVE_COST_AND_CONCURRENCY_PASS "
                "pairs=%u stable_ops=%u churn_ops_per_arm=%u parallel=4x2000 "
                "actual_game_cpu=unknown dxvk_pixels=unknown\n",
                measuredPairs,STABLE,6*2*CHURN);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M102_M105_NATIVE_ABBA_COST_FAIL %s\n",e.what());
    return 1;
  }
}

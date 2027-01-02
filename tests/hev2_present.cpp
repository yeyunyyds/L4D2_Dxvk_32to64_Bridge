// SPDX-License-Identifier: MIT
#include "hev2_route.h"
#include <cassert>
static unsigned mode;
static uint64_t last;
static void plugin(const LDBPresentCallV2* c) {
  assert(c->presentId > last && c->deviceId == 1 && c->commandUid == 42);
  last = c->presentId;
  if (mode == 0) return;
  if (mode == 1) throw 1;
  assert(c->presentOnce(c->context) == -5);
  if (mode == 2) throw 2;
  assert(c->presentOnce(c->context) == -5);
}
static int32_t batch(uint32_t n, void* ctx, int32_t (*present)(void*)) {
  assert(n==3);
  return present(ctx);
}
static void request(const LDBPresentCallV2* c) {
  assert(c->repeatFrame);
  assert(c->repeatFrame(c->context,5)==-2147024809);
  assert(c->repeatFrame(c->context,3)==17);
  assert(c->presentOnce(c->context)==17);
  assert(c->repeatFrame(c->context,2)==17);
}
static unsigned outputs=0;
static void* source(void*,void* device,uint64_t id,uint32_t ordinal) {
  assert(id && ordinal==outputs+1);
  return device;
}
static void schedule(const LDBPresentCallV2* c) {
  assert(c->scheduleIdle && !c->scheduleIdle(c->scheduleContext,0,source,nullptr));
  assert(c->scheduleIdle(c->scheduleContext,4,source,nullptr));
}
static bool primaryResult=false;
static unsigned primaryChecks=0;
static void* primaryDevice=nullptr;
static void* primaryChain=nullptr;
static bool checkPrimary(void* device,void* chain) {
  ++primaryChecks;
  primaryDevice=device;
  primaryChain=chain;
  return primaryResult;
}
static bool explicitIdle=false,explicitWorker=false,explicitUpdate=false;
static void* explicitSwapchain=nullptr;
static void explicitSchedule(const LDBPresentCallV2* c) {
  explicitSwapchain=c->swapchain;
  explicitIdle=c->scheduleIdle!=nullptr;
  explicitWorker=c->scheduleWorker!=nullptr;
  explicitUpdate=c->updateWorker!=nullptr;
}
int main() {
  for (mode=0; mode!=6; ++mode) {
    unsigned calls=0, faults=0;
    auto hr=ldb_host::routePresent(mode==4?nullptr:plugin,mode==5?0:1,42,&calls,
      mode%2?&calls:nullptr,0,[&]{++calls; return -5;},[&]{++faults;});
    assert(hr == -5 && calls == 1 && faults == (mode==1 || mode==2));
  }
  assert(last==4);
  unsigned count=0;
  assert(ldb_host::routePresent(request,1,42,&count,nullptr,0,
    [&]{++count;return 17;},[]{assert(false);},batch)==17);
  assert(count==1);
  using namespace ldb_host;
  outputSurface=[](void* device,void* surface)->int32_t {
    assert(device==surface); ++outputs; return 0;
  };
  assert(routePresent(schedule,1,0,&count,nullptr,0,[]{return -1;},[]{assert(false);})==-1);
  assert(!idle.callback);
  assert(routePresent(schedule,1,0,&count,nullptr,0,[]{return 0;},[]{assert(false);})==0);
  uint64_t ms=0;
  auto peek=[&](uint32_t wait){ms+=wait; return ms;};
  assert(idlePeek(20,peek,[&]{return ms;},[&]{return ms<12;})==12);
  assert(outputs==2 && !idle.callback);
  assert(routePresent(schedule,1,0,&count,nullptr,0,[]{return 0;},[]{assert(false);})==0);
  assert(idlePeek(3,peek,[&]{return ms;},[]{return true;})==15);
  assert(outputs==2);
  idle={};
  int chainToken=0;
  primarySwapchain=checkPrimary;
  primaryResult=true;
  primaryChecks=0;
  explicitIdle=explicitWorker=explicitUpdate=false;
  assert(routePresent(explicitSchedule,1,0,&count,nullptr,0,[]{return 0;},[]{assert(false);})==0);
  assert(primaryChecks==0 && explicitSwapchain==nullptr && explicitIdle &&
         !explicitWorker && !explicitUpdate);
  primaryResult=false;
  primaryChecks=0;
  explicitIdle=true;
  assert(routePresent(explicitSchedule,1,0,&count,&chainToken,0,[]{return 0;},[]{assert(false);})==0);
  assert(primaryChecks==1 && primaryDevice==&count && primaryChain==&chainToken);
  assert(explicitSwapchain==&chainToken && !explicitIdle && !explicitWorker && !explicitUpdate);
  primaryResult=true;
  primaryChecks=0;
  idle={};
  outputs=0;
  assert(routePresent(schedule,1,0,&count,&chainToken,0,[]{return 0;},[]{assert(false);})==0);
  assert(primaryChecks==1 && primaryDevice==&count && primaryChain==&chainToken);
  uint64_t chainMs=0;
  auto chainPeek=[&](uint32_t wait){chainMs+=wait; return chainMs;};
  assert(idlePeek(20,chainPeek,[&]{return chainMs;},[&]{return chainMs<12;})==12);
  assert(outputs==2 && !idle.callback);
  primarySwapchain=[](void*,void*)->bool { throw 1; };
  explicitIdle=true;
  assert(routePresent(explicitSchedule,1,0,&count,&chainToken,0,[]{return 0;},[]{assert(false);})==0);
  assert(!explicitIdle);
  primarySwapchain=nullptr;
  explicitIdle=true;
  assert(routePresent(explicitSchedule,1,0,&count,&chainToken,0,[]{return 0;},[]{assert(false);})==0);
  assert(!explicitIdle);
  static std::atomic<unsigned> frames{0},pins{0};
  static bool fail=false;
  pinOutput=[](void* d,void* v)->int32_t { if (d!=v) return 0; ++pins; return 1; };
  dropOutput=[](void*){--pins;};
  outputSurface=[](void* d,void* v)->int32_t {
    assert(d==v && pins==1);
    ++frames;
    return fail ? -1 : 0;
  };
  auto arm=[](const LDBPresentCallV2* c) {
    void* list[]={c->device,nullptr};
    assert(!c->scheduleWorker(c->scheduleContext,1,list,2) && !pins);
    assert(c->scheduleWorker(c->scheduleContext,1,list,1) && pins==1);
    assert(!c->scheduleIdle(c->scheduleContext,1,source,nullptr));
  };
  auto ok=[]{return 0;};
  auto fault=[]{assert(false);};
  assert(routePresent(arm,1,0,&count,nullptr,0,[]{return -1;},fault)==-1 && !pins);
  auto waitFor=[](unsigned n) {
    auto end=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while (frames<n && std::chrono::steady_clock::now()<end) std::this_thread::yield();
    assert(frames>=n);
  };
  assert(!routePresent(arm,1,0,&count,nullptr,0,ok,fault));
  waitFor(3);
  assert(!routePresent(nullptr,1,0,&count,nullptr,0,ok,fault) && !pins);
  const auto before=frames.load();
  fail=true;
  assert(!routePresent(arm,1,0,&count,nullptr,0,ok,fault));
  waitFor(before+1);
  std::this_thread::sleep_for(std::chrono::milliseconds(15));
  disarmOutput();
  assert(!pins && frames==before+1);
  for (unsigned i=0;i<200;++i) {
    assert(!routePresent(arm,1,0,&count,nullptr,0,ok,fault));
    disarmOutput();
    assert(!pins);
  }
  primarySwapchain=checkPrimary;
  primaryResult=true;
  primaryChecks=0;
  fail=false;
  assert(!routePresent(arm,1,0,&count,&chainToken,0,ok,fault));
  assert(primaryChecks==1 && primaryDevice==&count && primaryChain==&chainToken);
  assert(workerArmed && pins==1);
  auto explicitFrames=frames.load();
  waitFor(explicitFrames+3);
  primaryResult=false;
  explicitIdle=true;
  assert(!routePresent(explicitSchedule,1,0,&count,&chainToken,0,ok,fault));
  assert(!explicitIdle && !workerArmed && !pins);
  primarySwapchain=nullptr;
}

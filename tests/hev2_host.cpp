// SPDX-License-Identifier: MIT
// Portable unit test for the actual Host manager, without DLL loading or GPU.
#define LDB_HOST_TEST
#include "m129_host.h"
#include <cassert>
using namespace ldb_host;
static std::string calls;
static uint64_t frame,draw,generation;
static void WINAPI eventA(const Event* e) {
  calls+='A';
  if (e->kind==DeviceCreated) {
    frame=e->renderFrameId; generation=e->deviceGeneration;
    assert(frame && generation);
  }
  if (e->kind==BeforeDraw) draw=e->drawId;
  if (e->kind==AfterDraw) assert(draw && e->drawId==draw);
  if (e->kind==BeforePresent || e->kind==AfterPresent) assert(e->renderFrameId==frame);
}
static void WINAPI eventB(const Event*) { calls+='B'; }
static void WINAPI first(const Message* m) { calls+='1'; if (m->channel==4) throw 1; }
static void WINAPI second(const Message*) { calls+='2'; }
static void WINAPI last(const Message*) { calls+='3'; }
static bool schedule=false;
static std::atomic<unsigned> emitted{}, held{};
static void present(const LDBPresentCallV2* call) {
  if (!schedule) return;
  void* surfaces[]={call->device};
  assert(call->scheduleWorker && call->scheduleWorker(call->scheduleContext,1,surfaces,1));
}
static const LDBTelemetryV2* stats=nullptr;
static BOOL WINAPI startTiming(const LDBHostV2* host) {
  assert(host->granted & LDB_CAP_TELEMETRY);
  assert(!host->queryInterface(LDB_TELEMETRY_V2,2));
  assert(!host->queryInterface(LDB_EXCHANGE_V2,1));
  stats=static_cast<const LDBTelemetryV2*>(host->queryInterface(LDB_TELEMETRY_V2,1));
  return stats && stats->version==1 && stats->size==sizeof(*stats);
}
#ifdef MOCK_SWAPCHAIN
static bool explicitSeen=false;
static void* explicitSwapchain=nullptr;
static void explicitPresent(const LDBPresentCallV2* call) {
  explicitSwapchain=call->swapchain;
  explicitSeen=call->scheduleIdle && call->scheduleWorker && call->updateWorker;
}
#endif
static void nested(const LDBPresentCallV2* c) {
  assert(c->presentOnce(c->context)==-37);
  assert(c->presentOnce(c->context)==-37);
  throw 1;
}
static Api descriptor;
static BOOL WINAPI query(uint32_t v,Api* out) {
  assert(v==2 && out->size==sizeof(Api)); *out=descriptor; return TRUE;
}
static bool install(const char* line) {
  Entry entry;
  return parse(line,entry) && ldb_host::bind(entry,nullptr,query);
}
int main() {
#ifdef MOCK_EXCHANGE
  IDirect3DDevice9 local,foreign;
  IDirect3DResource9 a{&local},b{&foreign};
  assert(!Exchange::api.publish(3,&a));
  {
    Exchange x(&local);
    x.enter(1);
    assert(!Exchange::api.publish(1,&b));
    assert(Exchange::api.publish(3,&a) && a.refs==2);
    assert(!Exchange::api.publish(3,&a));
    x.leave(true);
    x.enter(2);
    assert(Exchange::api.read(1,3)==&a);
    assert(Exchange::api.publish(3,&a) && a.refs==3);
    x.leave(false);
    x.enter(3);
    assert(!Exchange::api.read(2,3) && a.refs==2);
    x.leave(true);
  }
  assert(!Exchange::api.read(1,3) && a.refs==1);
#endif
  descriptor={sizeof(Api),2,1,LDB_CAP_ORDERED,0,255,nullptr,eventA,first,nullptr};
  for (auto bad:{"../bad.dll","A.dll 0","A.dll +","A.dll 4294967296","A.dll 4 +4",
                 "A.dll * 4","A.dll @present","A.dll","A.dll 12x"}) assert(!install(bad));
  assert(install("A.dll +3 4 # comment"));
  assert(!reportTiming && !timingReaders && !plugins.front().services.queryInterface);
  assert(!install("B.dll 5")); // duplicate ID
  descriptor={sizeof(Api),2,2,LDB_CAP_PRESENT_ONCE,LDB_CAP_TELEMETRY,255,startTiming,eventB,second,present};
  assert(!install("a.DLL +3 @present"));
  assert(!install("B.dll 3 @present"));
  assert(!install("B.dll +4 @present"));
  assert(!install("B.dll +3"));
  assert(install("B.dll +3 @present"));
  assert(stats && timingReaders==1 && reportTiming);
  assert(presentHandler()==present);
  descriptor={sizeof(Api),2,3,LDB_CAP_PROVIDER,0,0,nullptr,nullptr,last,nullptr};
  assert(!install("C.dll *")); // never advertise an unavailable service
  descriptor.requiredCaps=0;
  assert(!install("C.dll * @present"));
  assert(install("C.dll *"));
  assert(!install("D.dll *"));
  assert(live==3 && receivers==3 && drawsActive());
  auto device=reinterpret_cast<IDirect3DDevice9*>(uintptr_t(1));
  auto send=[&](uint32_t ch){dispatchMessage(7,device,1,ch,1,"X",1);};
  LDBFrameTimingV2 t{};
  assert(!stats->latest(7,&t));
  for (Kind k:{DeviceCreated,BeforeDraw,AfterDraw,BeforePresent})
    dispatch(k,7,device,1);
  unsigned presented=0, faults=0;
  auto native=[&]{++presented;return -37;};
  auto fault=[&]{++faults;};
  assert(routePresent(nested,7,1,device,nullptr,0,native,fault)==-37);
  assert(presented==1 && faults==1 && !stats->latest(7,&t));
  dispatch(AfterPresent,7,device,1,-37);
  assert(!stats->latest(7,nullptr) && !stats->latest(8,&t));
  assert(stats->latest(7,&t) && t.size==sizeof(t) && t.deviceId==7 && t.commandUid==1);
  assert(t.renderFrameId==frame && t.deviceGeneration==generation && t.result==-37);
  assert(t.callbackCount==11 && t.presentBeginNs && t.presentEndNs>=t.presentBeginNs);
  assert(calls=="ABABBAABBA" && frames.at(7).render!=frame);
  frame=frames.at(7).render;
  send(3);
  dispatch(BeforePresent,7,device,2);
  assert(routePresent(nullptr,7,2,device,nullptr,0,native,fault)==-37);
  assert(stats->latest(7,&t) && t.commandUid==1);
  dispatch(AfterPresent,7,device,2,-37);
  assert(stats->latest(7,&t) && t.commandUid==2 && t.renderFrameId==frame);
  assert(t.callbackCount==6 && t.presentBeginNs && t.presentEndNs>=t.presentBeginNs);
  assert(presented==2 && faults==1);
  // Continuous ordered messages through the actual Host manager, with no
  // timeout/idle invocation. BeforeReset must drain and drop before reuse.
  pinOutput=[](void*,void*)->int32_t { ++held; return 1; };
  dropOutput=[](void*){ --held; };
  outputSurface=[](void* d,void* s)->int32_t {
    assert(d==s && held==1);
    ++emitted;
    return 0;
  };
  schedule=true;
  assert(routePresent(presentHandler(7),7,3,device,nullptr,0,[]{return 0;},fault)==0);
  assert(workerArmed && held==1);
  auto until=std::chrono::steady_clock::now()+std::chrono::seconds(5);
  unsigned messages=0;
  do {
    calls.clear();
    send(3);
    assert(calls=="12");
    ++messages;
  } while (emitted<5 && std::chrono::steady_clock::now()<until);
  assert(messages && emitted>=5);
  dispatch(BeforeReset,7,device,1);
  assert(!workerArmed && !held);
  dispatch(AfterReset,7,device,1,E_FAIL);
  assert(frames.at(7).generation==generation);
  assert(stats->latest(7,&t));
  dispatch(BeforeReset,7,device,1);
  dispatch(AfterReset,7,device,1);
  assert(frames.at(7).generation!=generation);
  assert(!stats->latest(7,&t));
  calls.clear();
  send(3); send(8); send(4); send(4); send(3); send(0);
  assert(calls=="12312" && receivers==2);
  assert(presentHandler(7)==present && !presentHandler(8));
  assert(routePresent(presentHandler(7),7,4,device,nullptr,0,[]{return 0;},fault)==0);
  assert(workerArmed && held==1);
  frames.at(7).quarantined=true;
  send(3);
  dispatch(AfterReset,7,device,1);
  dispatch(BeforePresent,7,device,1);
  assert(calls=="12312" && !presentHandler(7));
  assert(!workerArmed && !held);
  disablePresent();
  assert(!reportTiming && !timingReaders);
  assert(!presentHandler() && live==1);
  dispatch(DeviceDestroy,7,device,2);
  assert(frames.empty());
  send(8);
  assert(calls=="12312");
#ifdef MOCK_SWAPCHAIN
  // Only the device's actual primary swapchain may receive scheduling hooks.
  IDirect3DDevice9 real;
  IDirect3DSwapChain9 primary,extra;
  assert(!isPrimarySwapchain(nullptr,&primary));
  assert(!isPrimarySwapchain(&real,nullptr));
  assert(!isPrimarySwapchain(&real,&primary));
  assert(real.getSwapChainCalls==1 && primary.refs==1);
  real.primary=&primary;
  real.getSwapChainFail=1;
  assert(!isPrimarySwapchain(&real,&primary) && primary.refs==1);
  real.getSwapChainFail=0;
  assert(isPrimarySwapchain(&real,&primary) && primary.refs==1);
  assert(!isPrimarySwapchain(&real,&extra) && primary.refs==1 && extra.refs==1);
  primarySwapchain=isPrimarySwapchain;
  explicitSeen=true;
  assert(routePresent(explicitPresent,9,1,&real,&extra,0,[]{return 0;},fault)==0);
  assert(!explicitSeen && explicitSwapchain==&extra);
  assert(primary.refs==1 && extra.refs==1);
  explicitSeen=false;
  assert(routePresent(explicitPresent,9,2,&real,&primary,0,[]{return 0;},fault)==0);
  assert(explicitSeen && explicitSwapchain==&primary);
  assert(primary.refs==1);
  primarySwapchain=nullptr;
  explicitSeen=true;
  assert(routePresent(explicitPresent,9,3,&real,&primary,0,[]{return 0;},fault)==0);
  assert(!explicitSeen && explicitSwapchain==&primary);
#endif
}

// SPDX-License-Identifier: MIT
#include "hev2_route.h"
#include <cassert>

using namespace ldb_host;
struct Surface { std::atomic<int> refs{0}; } a,b,c;
static std::atomic<int> stage{0};
static uint64_t token=0;
static void arm(const LDBPresentCallV2* call) {
  token=call->presentId;
  void* rt[]={&a};
  assert(call->updateWorker && call->scheduleWorker(call->scheduleContext,1,rt,1));
}
static void awaitStage(int n) {
  auto end=std::chrono::steady_clock::now()+std::chrono::seconds(4);
  while (stage<n && std::chrono::steady_clock::now()<end) std::this_thread::yield();
  assert(stage>=n);
}
int main(){
  pinOutput=[](void*,void* s)->int32_t {
    ++static_cast<Surface*>(s)->refs;
    if (stage==5) {stage=6; awaitStage(7);}
    return 1;
  };
  dropOutput=[](void* s){assert(--static_cast<Surface*>(s)->refs>=0);};
  outputSurface=[](void*,void* s)->int32_t {
    if (stage==0) {
      assert(s==&a); stage=1; awaitStage(2); assert(a.refs==1);
    } else if (stage==2) {
      assert(s==&c && c.refs==1); stage=3;
    }
    return 0;
  };
  auto start=[] {assert(routePresent(arm,1,1,&a,nullptr,0,[]{return 0;},[]{assert(false);})==0);};
  start();
  awaitStage(1);
  void* first[]={&b,nullptr};
  void* last[]={&c};
  assert(!updateWorker(token,1,first,2) && b.refs==0);
  assert(updateWorker(token,1,first,1) && b.refs==1);
  assert(updateWorker(token,2,last,1) && b.refs==0 && c.refs==1);
  assert(!updateWorker(token,1,first,1) && a.refs==1);
  stage=2; awaitStage(3);
  auto old=token;
  disarmOutput();
  assert(!a.refs && !b.refs && !c.refs);
  start();
  assert(!updateWorker(old,99,first,1));
  stage=5;
  std::thread publisher([&]{updateWorker(token,1,first,1);});
  awaitStage(6);
  assert(!updateWorker(token,2,last,1));
  std::thread drain([]{disarmOutput();});
  stage=7;
  publisher.join(); drain.join();
  assert(!a.refs && !b.refs && !c.refs && !updateWorker(token,4,last,1));
}

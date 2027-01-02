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
static thread_local uint64_t mode,revision,sourceId;
static bool primaryChecked=false;
int main(){
  resolveOrigin=[](OutputOrigin& o){o.generation=23;o.render=89;};
  primarySwapchain=[](void* device,void* chain){
    assert(device==&a && chain==&b);
    primaryChecked=true;
    return true;
  };
  setOrigin=[](const uint64_t* f) {
    if (f) {
      assert(!mode && f[0]==1 && f[1]==1 && f[2]==23 && f[3]==89);
      mode=f[6]; revision=f[5]; sourceId=f[4];
    } else mode=0;
  };
  pinOutput=[](void*,void* s)->int32_t {
    ++static_cast<Surface*>(s)->refs;
    if (stage==5) {stage=6; awaitStage(7);}
    return 1;
  };
  dropOutput=[](void* s){assert(--static_cast<Surface*>(s)->refs>=0);};
  outputSurface=[](void*,void* s)->int32_t {
    assert(mode==3 && sourceId==token);
    if (stage==0) {
      assert(s==&a && !revision); stage=1; awaitStage(2); assert(a.refs==1);
    } else if (stage==2) {
      assert(s==&c && c.refs==1 && revision==2); stage=3;
    }
    return 0;
  };
  bool explicitPrimary=false;
  auto start=[&] {
    assert(routePresent(arm,1,1,&a,explicitPrimary ? &b : nullptr,0,
      []{assert(mode==1 && sourceId==token);return 0;},[]{assert(false);})==0);
  };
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
  explicitPrimary=true;
  start();
  assert(primaryChecked);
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

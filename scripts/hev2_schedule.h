// SPDX-License-Identifier: MIT
#pragma once
#include "hev2_present.h"

namespace ldb_host {
// Host device FIFO thread only. The next consumed command disarms the request
// before it can alter or destroy any of the current D3D9 objects.
struct IdleRequest {
  LDBIdleFrameV2 callback=nullptr;
  void* state=nullptr;
  void* device=nullptr;
  uint64_t source=0;
  uint32_t interval=0;
  uint32_t ordinal=0;
  static int32_t arm(void* opaque,uint32_t ms,LDBIdleFrameV2 frame,void* state) {
    if (!opaque || !frame || ms<1 || ms>1000) return 0;
    auto& req=*static_cast<IdleRequest*>(opaque);
    req.callback=frame;
    req.state=state;
    req.interval=ms;
    return 1;
  }
};
inline thread_local IdleRequest idle{};
inline LDBOutputSurfaceV2 outputSurface=nullptr;
inline void (*idleFault)()=nullptr;
inline void tickIdle() noexcept {
  if (!idle.callback || !outputSurface) return;
  try {
    auto* surface=idle.callback(idle.state,idle.device,idle.source,++idle.ordinal);
    if (!surface || outputSurface(idle.device,surface)!=0) idle={};
  } catch (...) {
    idle={};
    if (idleFault) idleFault();
  }
}
// Preserve the original timeout budget. Check the FIFO before every output.
// The callback runs outside the queue lock and cannot reenter the bridge.
template<class Peek,class Clock,class Continue>
auto idlePeek(uint32_t timeout,Peek peek,Clock now,Continue running) {
  const auto start=now();
  const uint32_t budget=timeout ? timeout : 2000;
  uint32_t left=budget;
  for (;;) {
    const uint32_t slice=idle.callback && idle.interval<left ? idle.interval : left;
    auto value=peek(slice);
    if (!running()) { idle={}; return value; }
    if (idle.callback && slice==idle.interval) tickIdle();
    const auto elapsed=now()-start;
    if (elapsed>=budget || slice==left) return value;
    left=budget-static_cast<uint32_t>(elapsed);
  }
}
}

#include <condition_variable>
#include <mutex>
#include <thread>
#include <chrono>

namespace ldb_host {
// The FIFO owns all transitions. The worker never dispatches plugin code
// directly, touches FIFO state, or releases the last COM reference.
using PinOutput=int32_t (*)(void*,void*);
using DropOutput=void (*)(void*);
inline PinOutput pinOutput=nullptr;
inline DropOutput dropOutput=nullptr;
struct OutputPlan {
  void* device=nullptr;
  void* surfaces[4]{};
  uint32_t count=0,ms=0;
  LDBOutputSurfaceV2 output=nullptr;
  DropOutput drop=nullptr;
  void clear() noexcept {
    while (count) drop(surfaces[--count]);
  }
};
class OutputWorker {
  std::mutex gate;
  std::condition_variable wake;
  OutputPlan plan{};
  bool running=false, inside=false, quit=false;
  std::thread thread;
  void loop() noexcept {
    using namespace std::chrono;
    std::unique_lock<std::mutex> lock(gate);
    for (;;) {
      wake.wait(lock,[&]{return quit || running;});
      if (quit) return;
      const milliseconds interval(plan.ms);
      auto deadline=steady_clock::now()+interval;
      unsigned index=0;
      while (running) {
        const auto ticket=generation;
        if (wake.wait_until(lock,deadline,[&]{return !running || generation!=ticket;})) break;
        inside=true;
        auto surface=plan.surfaces[index];
        lock.unlock();
        bool ok=false;
        try { ok=plan.output(plan.device,surface)==0; } catch (...) {}
        lock.lock();
        inside=false;
        wake.notify_all();
        if (!ok) running=false;
        index=(index+1)%plan.count;
        deadline+=interval;
        auto now=steady_clock::now();
        if (deadline<=now) deadline=now+interval;
      }
    }
  }
  uint64_t generation=0;
public:
  void start(OutputPlan& source) {
    std::lock_guard<std::mutex> lock(gate);
    if (!thread.joinable()) thread=std::thread([this]{loop();});
    plan=source;
    source.count=0;
    running=true;
    ++generation;
    wake.notify_all();
  }
  void stop() noexcept {
    std::unique_lock<std::mutex> lock(gate);
    running=false;
    wake.notify_all();
    wake.wait(lock,[&]{return !inside;});
    auto old=plan;
    plan={};
    lock.unlock();
    old.clear();
  }
  ~OutputWorker() {
    stop();
    { std::lock_guard<std::mutex> lock(gate); quit=true; wake.notify_all(); }
    if (thread.joinable()) thread.join();
  }
};
inline OutputWorker& worker() { static OutputWorker service; return service; }
inline bool workerArmed=false; // FIFO only
inline void disarmOutput() noexcept {
  if (workerArmed) { worker().stop(); workerArmed=false; }
}
struct ScheduleRequest {
  IdleRequest idlePlan{};
  OutputPlan plan{};
  ~ScheduleRequest() { plan.clear(); }
  static int32_t armIdle(void* ctx,uint32_t ms,LDBIdleFrameV2 cb,void* state) {
    auto* r=static_cast<ScheduleRequest*>(ctx);
    return r && !r->plan.count && IdleRequest::arm(&r->idlePlan,ms,cb,state);
  }
  static int32_t armWorker(void* ctx,uint32_t ms,void* const* surfaces,uint32_t count) {
    auto* r=static_cast<ScheduleRequest*>(ctx);
    if (!r || r->idlePlan.callback || r->plan.count || !ms || ms>1000 ||
        !surfaces || !count || count>4 || !pinOutput || !dropOutput || !outputSurface) return 0;
    auto& p=r->plan;
    p.ms=ms; p.drop=dropOutput; p.output=outputSurface;
    for (unsigned i=0;i<count;++i) {
      if (!surfaces[i] || !pinOutput(p.device,surfaces[i])) { p.clear(); return 0; }
      p.surfaces[p.count++]=surfaces[i];
    }
    return 1;
  }
};
}

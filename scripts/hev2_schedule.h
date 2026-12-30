// SPDX-License-Identifier: MIT
#pragma once
#include "hev2_present.h"

namespace ldb_host {
// Host device FIFO thread only. The next consumed command disarms the request
// before it can alter or destroy any of the current D3D9 objects.
using SetOrigin = void (*)(const uint64_t*);
inline SetOrigin setOrigin=nullptr;
struct OutputOrigin {
  uint64_t device=0,uid=0,generation=0,render=0,present=0,revision=0;
};
inline void (*resolveOrigin)(OutputOrigin&)=nullptr;
struct OriginScope {
  SetOrigin set;
  OriginScope(const OutputOrigin& o,uint64_t mode):set(setOrigin) {
    if (set) {
      const uint64_t fields[]={o.device,o.uid,o.generation,o.render,o.present,o.revision,mode};
      set(fields);
    }
  }
  ~OriginScope(){ if (set) set(nullptr); }
};
struct IdleRequest {
  OutputOrigin origin{};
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
    OriginScope scope(idle.origin,2);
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
// The FIFO owns startup and cancellation. The worker never dispatches plugin code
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
  OutputOrigin origin{};
  DropOutput drop=nullptr;
  void clear() noexcept {
    while (count) drop(surfaces[--count]);
  }
};
class OutputWorker {
  std::mutex gate;
  std::condition_variable wake;
  OutputPlan plan{},pending{},retired{};
  uint64_t owner=0,revision=0;
  bool updating=false;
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
        if (pending.count) {
          // No consumer from the previous tick can still be inside output.
          // The publisher drains retired before queuing another replacement.
          retired=plan;
          plan=pending;
          pending={};
          index=0;
        }
        inside=true;
        auto surface=plan.surfaces[index];
        lock.unlock();
        bool ok=false;
        try { OriginScope scope(plan.origin,3); ok=plan.output(plan.device,surface)==0; } catch (...) {}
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
  int32_t update(uint64_t id,uint64_t seq,void* const* surfaces,uint32_t n) noexcept {
    if (!id || !seq || !surfaces || !n || n>4) return 0;
    std::unique_lock<std::mutex> lock(gate);
    if (!running || updating || owner!=id || seq<=revision) return 0;
    updating=true;
    OutputPlan next{};
    next.origin=plan.origin;
    next.origin.revision=seq;
    next.device=plan.device;
    next.ms=plan.ms;
    next.drop=plan.drop;
    next.output=plan.output;
    lock.unlock();
    // Pinning may take the DXVK device lock. Never nest it under gate.
    try {
      for (uint32_t i=0;i<n;++i) {
        if (!surfaces[i] || !pinOutput(next.device,surfaces[i])) break;
        next.surfaces[next.count++]=surfaces[i];
      }
    } catch (...) {}
    lock.lock();
    const bool accept=running && owner==id && next.count==n;
    OutputPlan displaced{};
    if (accept) {
      displaced=pending;
      pending=next;
      next={};
      revision=seq;
    }
    auto old=retired;
    retired={};
    lock.unlock();
    old.clear();
    displaced.clear();
    next.clear();
    lock.lock();
    updating=false;
    wake.notify_all();
    return accept ? 1 : 0;
  }
  void start(OutputPlan& source,uint64_t id) {
    std::lock_guard<std::mutex> lock(gate);
    if (!thread.joinable()) thread=std::thread([this]{loop();});
    owner=id;
    revision=0;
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
    owner=0;
    wake.wait(lock,[&]{return !inside && !updating;});
    auto queued=pending,previous=retired;
    pending={};
    retired={};
    auto old=plan;
    plan={};
    lock.unlock();
    queued.clear();
    previous.clear();
    old.clear();
  }
  ~OutputWorker() {
    stop();
    { std::lock_guard<std::mutex> lock(gate); quit=true; wake.notify_all(); }
    if (thread.joinable()) thread.join();
  }
};
inline OutputWorker& worker() { static OutputWorker service; return service; }
inline int32_t updateWorker(uint64_t id,uint64_t seq,void* const* surfaces,uint32_t n) {
  return worker().update(id,seq,surfaces,n);
}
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

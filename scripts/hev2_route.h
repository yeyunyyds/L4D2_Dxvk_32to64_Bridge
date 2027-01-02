// SPDX-License-Identifier: MIT
#pragma once
#include "hev2_schedule.h"
#include <atomic>
#include <chrono>

namespace ldb_host {
// Registered only while a Host telemetry consumer is live.
struct PresentTiming {
  uint64_t begin=0, end=0, handlerNs=0;
};
inline void (*reportTiming)(uint32_t,const PresentTiming&,bool) noexcept = nullptr;
inline uint64_t hostNs() noexcept {
  using namespace std::chrono;
  return static_cast<uint64_t>(duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count());
}
inline LDBPresentBatchV2 outputBatch=nullptr;
// Confirms that an explicit IDirect3DSwapChain9 is the device's primary chain.
// A null pointer rejects explicit swapchains; device Present has no chain.
using PrimarySwapchainCheck=bool (*)(void*,void*);
inline PrimarySwapchainCheck primarySwapchain=nullptr;
inline bool primaryOutputTarget(void* device,void* chain) noexcept {
  if (!chain) return true;
  if (!primarySwapchain) return false;
  try { return primarySwapchain(device,chain); } catch (...) { return false; }
}
// Shared by device and explicit swapchain paths, independent of wrapping IPC UID.
inline std::atomic<uint64_t> nextPresentId{1};

template<class Native, class Fault>
int32_t routePresent(LDBPresentHandlerV2 handler, uint32_t deviceId, uint32_t uid,
                     void* device, void* chain, uint32_t flags, Native native, Fault fault, LDBPresentBatchV2 batch=nullptr) {
  disarmOutput();
  idle={};
  auto report = reportTiming;
  if (!deviceId || !device || (!handler && !report && !(setOrigin && resolveOrigin))) return native();
  OutputOrigin origin{deviceId,uid};
  if (resolveOrigin) resolveOrigin(origin);
  if (!handler && !report && !origin.generation) return native();
  origin.present=nextPresentId.fetch_add(1,std::memory_order_relaxed);
  PresentTiming timing;
  struct Once {
    Native& native;
    LDBPresentBatchV2 batch;
    PresentTiming* timing;
    OutputOrigin origin;
    bool called = false;
    int32_t result = -2147467259; // E_FAIL during re-entry
    static int32_t run(void* ctx) {
      auto& self = *static_cast<Once*>(ctx);
      if (!self.called) {
        self.called = true;
        if (self.timing) self.timing->begin=hostNs();
        OriginScope scope(self.origin,1);
        self.result = self.native();
        if (self.timing) self.timing->end=hostNs();
      }
      return self.result;
    }
    static int32_t repeat(void* ctx, uint32_t count) {
      auto& self = *static_cast<Once*>(ctx);
      if (!count || count > 4) return -2147024809; // E_INVALIDARG
      if (self.called) return self.result;
      return self.batch(count, ctx, run);
    }
  } once{native,batch,report ? &timing : nullptr,origin};
  if (!handler) {
    auto result=Once::run(&once);
    if (report) report(deviceId,timing,false);
    return result;
  }
  ScheduleRequest pending{};
  pending.plan.device=device;
  pending.plan.origin=pending.idlePlan.origin=origin;
  const bool outputReady=outputSurface && primaryOutputTarget(device,chain);
  const LDBPresentCallV2 call{sizeof(LDBPresentCallV2), deviceId, uid, flags,
    origin.present, device, chain, &once, Once::run,
    batch ? Once::repeat : nullptr,&pending,
    outputReady ? ScheduleRequest::armIdle : nullptr,
    outputReady && pinOutput && dropOutput ? ScheduleRequest::armWorker : nullptr,
    outputReady && pinOutput && dropOutput ? updateWorker : nullptr};
  const auto start=report ? hostNs() : 0;
  bool failed=false;
  try { handler(&call); } catch (...) { failed=true; }
  if (report) {
    auto elapsed=hostNs()-start;
    if (timing.end>=timing.begin) elapsed-=timing.end-timing.begin;
    timing.handlerNs=elapsed;
  }
  if (failed) fault();
  auto result=Once::run(&once);
  if (!failed && result==0 && pending.idlePlan.callback) {
    pending.idlePlan.device=device;
    pending.idlePlan.source=call.presentId;
    idle=pending.idlePlan;
  } else if (!failed && result==0 && pending.plan.count) {
    try { worker().start(pending.plan,call.presentId); workerArmed=true; }
    catch (...) { /* Native Present already ran. Never retry it. */ }
  }
  if (report) report(deviceId,timing,true);
  return result;
}
}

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

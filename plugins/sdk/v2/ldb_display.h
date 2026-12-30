// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_wsi.h"
#include <mutex>

namespace ldb {
// Provider-local IDs. Zero denotes unknown. Supply source only when the
// producer has an explicit association. Never infer it from FIFO order.
// A present ID names an attempt, not GPU completion or scan-out.
struct DisplaySource {
  uint64_t deviceGeneration=0, renderFrameId=0, outputFrameId=0;
};
struct DisplayIdentity {
  uint64_t swapchainGeneration=0, acquireId=0, presentId=0;
  uint32_t imageIndex=0;
  DisplaySource source{};
};
class DisplayTracker {
  struct Chain {
    VkSwapchainKHR handle{};
    uint64_t generation=0, pending[32]{};
  } chains[16]{};
  uint64_t serial=0;
  std::mutex lock;
  Chain* find(VkSwapchainKHR h) {
    for (auto& c:chains) if (c.handle==h) return &c;
    return nullptr;
  }
public:
  // Track successful creations. Unsupported capacity returns zero, never
  // block or override native WSI based on missing telemetry.
  uint64_t created(VkSwapchainKHR h) {
    std::lock_guard<std::mutex> guard(lock);
    if (!h || serial==UINT64_MAX || find(h)) return 0;
    auto* c=find(VK_NULL_HANDLE);
    if (!c) return 0;
    c->handle=h;
    return c->generation=++serial;
  }
  void retiring(VkSwapchainKHR h) {
    std::lock_guard<std::mutex> guard(lock);
    if (auto* c=find(h)) *c=Chain{};
  }
  // After SUCCESS/SUBOPTIMAL only. Replace any unmatched earlier acquisition.
  DisplayIdentity acquired(VkSwapchainKHR h,uint32_t index) {
    std::lock_guard<std::mutex> guard(lock);
    auto* c=find(h);
    if (!h || !c || index>=32 || serial==UINT64_MAX) return {};
    c->pending[index]=++serial;
    return {c->generation,serial,0,index,{}};
  }
  // Consume before forwarding, even when Present subsequently fails. This
  // prevents an overlapping re-acquire from being attributed to the old call.
  DisplayIdentity presenting(VkSwapchainKHR h,uint32_t index,DisplaySource source={}) {
    std::lock_guard<std::mutex> guard(lock);
    auto* c=find(h);
    if (!h || !c || index>=32 || !c->pending[index] || serial==UINT64_MAX) return {};
    auto id=c->pending[index];
    c->pending[index]=0;
    return {c->generation,id,++serial,index,source};
  }
};
}

// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_wsi.h"
#include "ldb_pass.h"
#include <mutex>
#include <cstring>

namespace ldb {
// Provider-local IDs. Zero denotes unknown. Supply source only when the
// producer has an explicit association. Never infer it from FIFO order.
// A present ID names an attempt, not GPU completion or scan-out.
struct DisplaySource {
  uint64_t deviceGeneration=0, renderFrameId=0, outputFrameId=0, clientFrameId=0;
};
struct DisplayIdentity {
  uint64_t swapchainGeneration=0, acquireId=0, presentId=0;
  uint32_t imageIndex=0;
  DisplaySource source{};
  LdbOutputOrigin origin{};
};
class DisplayTracker {
  struct Chain {
    VkSwapchainKHR handle{};
    VkDevice device{};
    VkImage images[32]{};
    LdbOutputOrigin origins[32]{};
    uint64_t outputs[32]{},clients[32]{};
    uint64_t generation=0, pending[32]{};
  } chains[16]{};
  struct Marker {
    uint64_t device=0,generation=0,render=0,client=0;
    bool matches(uint64_t d,uint64_t g,uint64_t r) const {
      return device==d && generation==g && render==r;
    }
  } markers[64]{};
  unsigned cursor=0;
  uint64_t serial=0;
  std::mutex lock;
  Chain* find(VkSwapchainKHR h) {
    for (auto& c:chains) if (c.handle==h) return &c;
    return nullptr;
  }
public:
  // Consume an LDBMessageV2 from a dedicated ordered channel/type.
  // One producer per tracker. Copy the ID, never the payload pointer.
  // Conflicting markers make this Host frame unknown. No UID inference.
  template<class Message>
  bool clientMessage(const Message& m,uint32_t channel,uint32_t type) {
    if (!channel || !type || m.channel!=channel || m.type!=type ||
        !m.deviceId || !m.deviceGeneration || !m.renderFrameId ||
        !m.data || m.bytes!=sizeof(uint64_t)) return false;
    uint64_t client=0;
    std::memcpy(&client,m.data,sizeof(client));
    if (!client) return false;
    std::lock_guard<std::mutex> guard(lock);
    for (auto& v:markers) if (v.matches(m.deviceId,m.deviceGeneration,m.renderFrameId)) {
      if (v.client==client) return true;
      v.client=0;
      return false;
    }
    markers[cursor]={m.deviceId,m.deviceGeneration,m.renderFrameId,client};
    cursor=(cursor+1)%64;
    return true;
  }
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
  // Call on successful GetImages with a complete array.
  bool images(VkDevice d,VkSwapchainKHR h,uint32_t n,const VkImage* values) {
    std::lock_guard<std::mutex> guard(lock);
    auto* c=find(h);
    if (!h || !d || !c || !n || n>32 || !values) return false;
    if (c->device && c->device!=d) return false;
    for (unsigned i=0;i<n;++i)
      if (!values[i] || (c->images[i] && c->images[i]!=values[i])) return false;
    c->device=d;
    for (unsigned i=0;i<n;++i) c->images[i]=values[i];
    return true;
  }
  // Synchronous only, before Present. Never guess on ambiguous aliases.
  bool link(const LdbLinkedFrameV2& f) {
    const auto& frame=f.output.pass;
    if (!f.target || !frame.base.device || !frame.base.frameId || frame.stage!=LDB_PASS_FINAL) return false;
    std::lock_guard<std::mutex> guard(lock);
    Chain* match=nullptr;
    unsigned index=0;
    for (auto& c:chains) if (c.device==frame.base.device)
      for (unsigned i=0;i<32;++i) if (c.pending[i] && c.images[i]==f.target) {
        if (match) return false;
        match=&c; index=i;
      }
    if (!match || match->outputs[index]) return false;
    const auto& o=f.output.origin;
    match->origins[index]=o;
    if (o.deviceId && o.deviceGeneration && o.renderFrameId)
      for (const auto& m:markers) if (m.matches(o.deviceId,o.deviceGeneration,o.renderFrameId)) {
        match->clients[index]=m.client;
        break;
      }
    match->outputs[index]=frame.base.frameId;
    return true;
  }
  // After SUCCESS/SUBOPTIMAL only. Replace any unmatched earlier acquisition.
  DisplayIdentity acquired(VkSwapchainKHR h,uint32_t index) {
    std::lock_guard<std::mutex> guard(lock);
    auto* c=find(h);
    if (!h || !c || index>=32 || serial==UINT64_MAX) return {};
    c->origins[index]={};
    c->outputs[index]=0;
    c->clients[index]=0;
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
    if (c->outputs[index]) {
      const auto& o=c->origins[index];
      return {c->generation,id,++serial,index,{o.deviceGeneration,o.renderFrameId,c->outputs[index],c->clients[index]},o};
    }
    return {c->generation,id,++serial,index,source};
  }
};
}
